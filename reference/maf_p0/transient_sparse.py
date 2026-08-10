"""Exact bounded TSE1 sparse transient-event reference syntax."""

from __future__ import annotations

from dataclasses import dataclass
import struct
import zlib

import numpy as np


HEADER = struct.Struct("<4sBBHIIHHIIIII")
RECORD = struct.Struct("<BBBBIHHHHHH")
MAGIC = b"TSE1"
VERSION = 1
MAX_CHANNELS = 8
MAX_EVENTS = 4096
MAX_COEFFICIENTS = 131_072
MAX_SUPPORT_SAMPLES = 2_097_152
MAX_PAYLOAD_BYTES = 2_097_152
MAX_SUPPORT = 512
MAX_EVENT_COEFFICIENTS = 128
MAX_VALUE = 8_388_607


@dataclass(frozen=True)
class SparseTransientEvent:
    """One canonical half-open, channel-local sparse lifting event."""

    channel: int
    onset: int
    support: int
    step: int
    positions: tuple[int, ...]
    values: tuple[int, ...]


@dataclass(frozen=True)
class SparseTransientDecode:
    """Fully validated TSE1 payload and its expanded canonical supports."""

    total_frames: int
    sample_rate: int
    channels: int
    events: tuple[SparseTransientEvent, ...]
    expanded: tuple[np.ndarray, ...]
    coefficient_count: int
    support_sample_count: int
    resource_score: int


def _event_key(event: SparseTransientEvent) -> tuple:
    return (
        event.channel,
        event.onset,
        event.support,
        event.step,
        event.positions,
        event.values,
    )


def _validate_event(event: SparseTransientEvent, frames: int, channels: int) -> None:
    if not isinstance(event, SparseTransientEvent):
        raise TypeError("TSE1 event has an invalid type")
    if not 0 <= event.channel < channels:
        raise ValueError("TSE1 channel is outside the stream")
    if event.support not in {32, 64, 128, 256, 512}:
        raise ValueError("TSE1 support is not canonical")
    if event.step not in {1, 2, 4, 8, 16, 32, 64, 128, 256}:
        raise ValueError("TSE1 step is not canonical")
    if event.onset < 0 or event.onset + event.support > frames:
        raise ValueError("TSE1 event is outside the stream")
    count = len(event.positions)
    if (
        count == 0
        or count != len(event.values)
        or count > min(event.support, MAX_EVENT_COEFFICIENTS)
    ):
        raise ValueError("TSE1 sparse coefficient count is invalid")
    if tuple(sorted(set(event.positions))) != event.positions:
        raise ValueError("TSE1 positions are not strictly increasing")
    if event.positions[0] < 0 or event.positions[-1] >= event.support:
        raise ValueError("TSE1 coefficient position is outside support")
    if any(value == 0 or abs(value) > MAX_VALUE for value in event.values):
        raise ValueError("TSE1 coefficient value is invalid")


def _encode_uleb(value: int) -> bytes:
    encoded = 2 * value if value >= 0 else -2 * value - 1
    output = bytearray()
    while True:
        octet = encoded & 0x7F
        encoded >>= 7
        output.append(octet | (0x80 if encoded else 0))
        if encoded == 0:
            return bytes(output)


def _decode_uleb(payload: bytes, cursor: int, end: int) -> tuple[int, int]:
    encoded = 0
    shift = 0
    groups = 0
    final_payload = 0
    while True:
        if cursor >= end:
            raise ValueError("truncated TSE1 ULEB128")
        if groups == 4 or shift >= 32:
            raise ValueError("over-bound TSE1 ULEB128")
        octet = payload[cursor]
        cursor += 1
        item = octet & 0x7F
        if item > (0x00FF_FFFF >> shift):
            raise ValueError("overflowing TSE1 ULEB128")
        encoded |= item << shift
        groups += 1
        final_payload = item
        if not octet & 0x80:
            break
        shift += 7
    if groups > 1 and final_payload == 0:
        raise ValueError("non-minimal TSE1 ULEB128")
    magnitude = (encoded >> 1) + (encoded & 1)
    if magnitude == 0 or magnitude > MAX_VALUE:
        raise ValueError("invalid TSE1 ZigZag value")
    value = magnitude if encoded & 1 == 0 else -magnitude
    return value, cursor


def _pack_positions(positions: tuple[int, ...], width: int) -> bytes:
    bit_count = len(positions) * width
    output = bytearray((bit_count + 7) // 8)
    for item, position in enumerate(positions):
        bit = item * width
        packed = position << (bit & 7)
        for index in range(3):
            destination = bit // 8 + index
            if destination >= len(output):
                break
            output[destination] |= (packed >> (8 * index)) & 0xFF
    return bytes(output)


def _unpack_positions(payload: bytes, count: int, width: int) -> tuple[int, ...]:
    bit_count = count * width
    byte_count = (bit_count + 7) // 8
    if len(payload) != byte_count:
        raise ValueError("TSE1 position field length is invalid")
    positions = []
    for item in range(count):
        bit = item * width
        packed = 0
        for index in range(3):
            source = bit // 8 + index
            if source >= byte_count:
                break
            packed |= payload[source] << (8 * index)
        positions.append((packed >> (bit & 7)) & ((1 << width) - 1))
    if bit_count & 7 and payload[-1] & ~((1 << (bit_count & 7)) - 1):
        raise ValueError("non-zero TSE1 position padding")
    return tuple(positions)


def expand_event(event: SparseTransientEvent) -> np.ndarray:
    """Expand one event with exact checked inverse integer Haar lifting."""

    coefficients = np.zeros(event.support, dtype=np.int64)
    for position, value in zip(event.positions, event.values, strict=True):
        coefficients[position] = value * event.step
    output = coefficients.copy()
    scratch = np.empty_like(output)
    active = 1
    while active < event.support:
        low = output[:active]
        difference = output[active : 2 * active]
        even = low - np.floor_divide(difference, 2)
        odd = difference + even
        if np.any(np.abs(even) > (1 << 47)) or np.any(np.abs(odd) > (1 << 47)):
            raise ValueError("TSE1 inverse lifting exceeded its arithmetic bound")
        scratch[: 2 * active : 2] = even
        scratch[1 : 2 * active : 2] = odd
        output[: 2 * active] = scratch[: 2 * active]
        active *= 2
    if np.any(output < -32768) or np.any(output > 32767):
        raise ValueError("TSE1 expanded event is outside PCM16")
    return output.astype(np.int16)


def pack_tse1(
    total_frames: int,
    sample_rate: int,
    channels: int,
    events: list[SparseTransientEvent] | tuple[SparseTransientEvent, ...],
) -> bytes:
    """Pack one canonical non-empty TSE1 payload."""

    if not 0 < total_frames <= 0xFFFF_FFFF:
        raise ValueError("TSE1 total frames are invalid")
    if not 8000 <= sample_rate <= 48000 or not 1 <= channels <= MAX_CHANNELS:
        raise ValueError("TSE1 stream configuration is invalid")
    ordered = tuple(sorted(events, key=_event_key))
    if not 1 <= len(ordered) <= MAX_EVENTS:
        raise ValueError("TSE1 event count is outside the profile")
    previous_end = [0] * channels
    records = bytearray()
    coefficient_count = support_count = 0
    for event in ordered:
        _validate_event(event, total_frames, channels)
        if event.onset < previous_end[event.channel]:
            raise ValueError("TSE1 events overlap")
        previous_end[event.channel] = event.onset + event.support
        expand_event(event)
        width = event.support.bit_length() - 1
        positions = _pack_positions(event.positions, width)
        values = b"".join(_encode_uleb(value) for value in event.values)
        bit_count = len(event.positions) * width
        record_bytes = RECORD.size + len(positions) + len(values)
        records += RECORD.pack(
            event.channel,
            width,
            event.step.bit_length() - 1,
            width,
            event.onset,
            len(event.positions),
            bit_count,
            len(positions),
            len(values),
            record_bytes,
            0,
        )
        records += positions + values
        coefficient_count += len(event.positions)
        support_count += event.support
    if coefficient_count > MAX_COEFFICIENTS or support_count > MAX_SUPPORT_SAMPLES:
        raise ValueError("TSE1 aggregate exceeds the profile")
    payload_bytes = HEADER.size + len(records)
    if payload_bytes > MAX_PAYLOAD_BYTES:
        raise ValueError("TSE1 payload exceeds the profile")
    return HEADER.pack(
        MAGIC,
        VERSION,
        0,
        HEADER.size,
        total_frames,
        sample_rate,
        channels,
        0,
        len(ordered),
        coefficient_count,
        support_count,
        payload_bytes,
        zlib.crc32(records) & 0xFFFF_FFFF,
    ) + records


def unpack_tse1(payload: bytes) -> SparseTransientDecode:
    """Parse, validate, expand, and canonically reproduce one TSE1 payload."""

    source = bytes(payload)
    if len(source) < HEADER.size:
        raise ValueError("truncated TSE1 header")
    (
        magic,
        version,
        flags,
        header_bytes,
        total_frames,
        sample_rate,
        channels,
        reserved,
        event_count,
        declared_coefficients,
        declared_supports,
        payload_bytes,
        body_crc,
    ) = HEADER.unpack_from(source)
    if magic != MAGIC or version != VERSION:
        raise ValueError("unsupported TSE1 envelope")
    if flags or header_bytes != HEADER.size or reserved:
        raise ValueError("non-canonical TSE1 header")
    if payload_bytes != len(source) or len(source) > MAX_PAYLOAD_BYTES:
        raise ValueError("TSE1 payload length is invalid")
    if zlib.crc32(source[HEADER.size:]) & 0xFFFF_FFFF != body_crc:
        raise ValueError("TSE1 body checksum mismatch")
    if not 0 < total_frames <= 0xFFFF_FFFF:
        raise ValueError("TSE1 total frames are invalid")
    if not 8000 <= sample_rate <= 48000 or not 1 <= channels <= MAX_CHANNELS:
        raise ValueError("TSE1 stream configuration is invalid")
    if not 1 <= event_count <= MAX_EVENTS:
        raise ValueError("TSE1 event count exceeds the profile")

    cursor = HEADER.size
    events = []
    expanded = []
    coefficient_count = support_count = resource_score = 0
    previous_key = None
    previous_end = [0] * channels
    for _ in range(event_count):
        if len(source) - cursor < RECORD.size:
            raise ValueError("truncated TSE1 record")
        (
            channel,
            support_log2,
            step_log2,
            position_width,
            onset,
            count,
            position_bits,
            position_bytes,
            value_bytes,
            record_bytes,
            record_reserved,
        ) = RECORD.unpack_from(source, cursor)
        if (
            not 5 <= support_log2 <= 9
            or step_log2 > 8
            or position_width != support_log2
            or record_reserved
        ):
            raise ValueError("non-canonical TSE1 record header")
        support = 1 << support_log2
        if (
            count == 0
            or count > min(support, MAX_EVENT_COEFFICIENTS)
            or position_bits != count * position_width
            or position_bytes != (position_bits + 7) // 8
            or record_bytes != RECORD.size + position_bytes + value_bytes
            or cursor + record_bytes > len(source)
        ):
            raise ValueError("invalid TSE1 record lengths")
        position_start = cursor + RECORD.size
        positions = _unpack_positions(
            source[position_start : position_start + position_bytes],
            count,
            position_width,
        )
        value_cursor = position_start + position_bytes
        value_end = value_cursor + value_bytes
        values = []
        for _ in range(count):
            value, value_cursor = _decode_uleb(source, value_cursor, value_end)
            values.append(value)
        if value_cursor != value_end:
            raise ValueError("trailing TSE1 value bytes")
        event = SparseTransientEvent(
            channel, onset, support, 1 << step_log2, positions, tuple(values)
        )
        _validate_event(event, total_frames, channels)
        key = _event_key(event)
        if previous_key is not None and key < previous_key:
            raise ValueError("TSE1 records are not canonical")
        if event.onset < previous_end[event.channel]:
            raise ValueError("TSE1 events overlap")
        previous_key = key
        previous_end[event.channel] = event.onset + event.support
        events.append(event)
        expanded.append(expand_event(event))
        coefficient_count += count
        support_count += support
        resource_score += count + 12 * support
        cursor += record_bytes
    if (
        cursor != len(source)
        or coefficient_count != declared_coefficients
        or support_count != declared_supports
        or coefficient_count > MAX_COEFFICIENTS
        or support_count > MAX_SUPPORT_SAMPLES
    ):
        raise ValueError("TSE1 aggregate mismatch")
    result = SparseTransientDecode(
        total_frames,
        sample_rate,
        channels,
        tuple(events),
        tuple(expanded),
        coefficient_count,
        support_count,
        resource_score,
    )
    if pack_tse1(total_frames, sample_rate, channels, result.events) != source:
        raise ValueError("TSE1 parse-and-pack is not canonical")
    return result


def render_prediction(decoded: SparseTransientDecode) -> np.ndarray:
    """Render the validated non-overlapping event bank to frame-major PCM16."""

    prediction = np.zeros(
        (decoded.total_frames, decoded.channels), dtype=np.int16
    )
    for event, samples in zip(decoded.events, decoded.expanded, strict=True):
        prediction[event.onset : event.onset + event.support, event.channel] = samples
    return prediction
