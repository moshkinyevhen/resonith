"""Complete-byte S19 sparse-transient plus accepted-S12 Truth candidate."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .lapped_oracle import decode_lapped_stream, encode_lapped_stream
from .rsc1 import RSC1Section, pack_rsc1, parse_rsc1
from .transient import haar_lift_forward
from .transient_sparse import (
    HEADER,
    MAX_VALUE,
    SparseTransientEvent,
    expand_event,
    pack_tse1,
    render_prediction,
    unpack_tse1,
)


@dataclass(frozen=True)
class SparseTransientTruthResult:
    """Candidate, incumbent, and exact complete-byte selector outcome."""

    candidate_payload: bytes
    candidate_reconstruction: np.ndarray
    incumbent_payload: bytes
    selected_payload: bytes
    selected_reconstruction: np.ndarray
    selected_kind: str
    transient_bytes: int
    truth_bytes: int


class SparseTransientProfileBound(RuntimeError):
    """The frozen encoder profile was exhausted without silent pruning."""


@dataclass(frozen=True)
class SparseTransientProposal:
    event: SparseTransientEvent
    record: bytes
    squared_error: int
    peak_rank: int
    order: tuple[int, int, int, int, int]


def _sections(payload: bytes) -> tuple[object, object, object | None, object]:
    info = parse_rsc1(payload)
    by_type = {bytes(section.type_code): section for section in info.sections}
    expected = {b"CONF", b"LPF1"}
    if set(by_type) not in (expected, expected | {b"TSE1"}):
        raise ValueError("S19 stream has an invalid section set")
    for section in info.sections:
        if (
            section.schema_version != 1
            or section.flags != 1
            or section.instance_id != 0
            or section.start_tick != 0
        ):
            raise ValueError("S19 stream has non-canonical section metadata")
    if info.profile != 0 or info.level != 5:
        raise ValueError("S19 stream has an invalid outer profile")
    return by_type[b"CONF"], by_type[b"LPF1"], by_type.get(b"TSE1"), info


def decode_sparse_transient_truth_candidate(
    payload: bytes,
    *,
    native_decoder=None,
) -> tuple[int, np.ndarray]:
    """Decode a two-section incumbent or three-section S19 candidate."""

    conf, truth, transient, info = _sections(payload)
    if transient is None:
        decoded = (
            decode_lapped_stream(payload)
            if native_decoder is None
            else native_decoder.decode_lapped(payload)
        )
        return decoded.sample_rate, decoded.samples
    event_field = unpack_tse1(transient.payload)
    residual_payload = pack_rsc1(
        [conf, truth],
        profile=0,
        level=5,
        timebase_hz=info.timebase_hz,
    )
    decoded_truth = (
        decode_lapped_stream(residual_payload)
        if native_decoder is None
        else native_decoder.decode_lapped(residual_payload)
    )
    if (
        event_field.sample_rate != decoded_truth.sample_rate
        or event_field.sample_rate != info.timebase_hz
        or event_field.total_frames != decoded_truth.samples.shape[0]
        or event_field.channels != decoded_truth.samples.shape[1]
    ):
        raise ValueError("S19 transient and Truth configurations differ")
    if native_decoder is not None:
        session = native_decoder.open_sparse_transients(transient.payload)
        mixed = np.array(decoded_truth.samples, dtype=np.int16, copy=True, order="C")
        native_decoder.mix_sparse_transient_session(
            session, mixed
        )
    else:
        prediction = render_prediction(event_field)
        mixed = np.clip(
            decoded_truth.samples.astype(np.int64)
            + prediction.astype(np.int64),
            -32768,
            32767,
        ).astype(np.int16)
    return decoded_truth.sample_rate, mixed


def encode_sparse_transient_truth_candidate(
    samples: np.ndarray,
    sample_rate: int,
    incumbent_payload: bytes,
    events: list[SparseTransientEvent] | tuple[SparseTransientEvent, ...],
    *,
    coefficients_per_frame: int,
    half_window: int = 512,
    band_count: int = 24,
    native_decoder=None,
) -> SparseTransientTruthResult:
    """Build and complete-byte-select exactly one S19 candidate."""

    source = np.asarray(samples)
    if source.dtype != np.int16 or source.ndim != 2 or source.shape[0] == 0:
        raise TypeError("S19 input must be non-empty frame-major PCM16")
    incumbent = bytes(incumbent_payload)
    incumbent_rate, incumbent_reconstruction = (
        decode_sparse_transient_truth_candidate(
            incumbent, native_decoder=native_decoder
        )
    )
    if (
        incumbent_rate != sample_rate
        or incumbent_reconstruction.shape != source.shape
    ):
        raise ValueError("S19 incumbent configuration differs from source")
    if not events:
        return SparseTransientTruthResult(
            incumbent,
            incumbent_reconstruction,
            incumbent,
            incumbent,
            incumbent_reconstruction,
            "truth-fallback",
            0,
            len(incumbent),
        )

    tse1 = pack_tse1(source.shape[0], sample_rate, source.shape[1], events)
    prediction = render_prediction(unpack_tse1(tse1))
    residual64 = source.astype(np.int64) - prediction.astype(np.int64)
    if np.any(residual64 < -32768) or np.any(residual64 > 32767):
        raise ValueError("S19 residual is outside accepted-S12 PCM16")
    residual = residual64.astype(np.int16)
    truth_result = encode_lapped_stream(
        residual,
        sample_rate,
        coefficients_per_frame=coefficients_per_frame,
        half_window=half_window,
        band_count=band_count,
        entropy_backend="bounded",
        transform_backend="fixed",
        density_backend="adaptive",
        native_analyzer=native_decoder,
        native_decoder=native_decoder,
    )
    incumbent_conf, _, _, incumbent_info = _sections(incumbent)
    truth_conf, truth_section, _, truth_info = _sections(truth_result.payload)
    if (
        incumbent_info.timebase_hz != sample_rate
        or truth_info.timebase_hz != sample_rate
        or incumbent_conf.payload != truth_conf.payload
    ):
        raise ValueError("S19 candidate changed the incumbent configuration")
    candidate = pack_rsc1(
        [
            incumbent_conf,
            truth_section,
            RSC1Section("TSE1", tse1),
        ],
        profile=0,
        level=5,
        timebase_hz=sample_rate,
    )
    candidate_rate, reconstruction = decode_sparse_transient_truth_candidate(
        candidate, native_decoder=native_decoder
    )
    if candidate_rate != sample_rate or reconstruction.shape != source.shape:
        raise RuntimeError("S19 candidate decode configuration differs")
    if len(candidate) < len(incumbent):
        selected_payload = candidate
        selected_reconstruction = reconstruction
        selected_kind = "sparse-transient+truth"
    else:
        selected_payload = incumbent
        selected_reconstruction = incumbent_reconstruction
        selected_kind = "truth-fallback"
    return SparseTransientTruthResult(
        candidate,
        reconstruction,
        incumbent,
        selected_payload,
        selected_reconstruction,
        selected_kind,
        len(tse1),
        len(truth_section.payload),
    )


def detect_transient_peaks(samples: np.ndarray) -> tuple[tuple[int, int, int], ...]:
    """Return `(channel, sample, difference)` under the frozen S19 detector."""

    source = np.asarray(samples)
    if source.dtype != np.int16 or source.ndim != 2 or source.shape[0] == 0:
        raise TypeError("S19 detector requires non-empty frame-major PCM16")
    if source.shape[0] < 2:
        return ()
    found = []
    for channel in range(source.shape[1]):
        difference = np.abs(np.diff(source[:, channel].astype(np.int64)))
        middle = (difference.size - 1) // 2
        median = int(np.partition(difference, middle)[middle])
        deviations = np.abs(difference - median)
        mad = int(np.partition(deviations, middle)[middle])
        threshold = max(2048, median + 10 * max(mad, 1))
        for raw_index in np.flatnonzero(difference >= threshold):
            index = int(raw_index)
            left, right = max(0, index - 8), min(difference.size, index + 9)
            if index == left + int(np.argmax(difference[left:right])):
                found.append((channel, index + 1, int(difference[index])))
    found.sort(key=lambda item: (-item[2], item[0], item[1]))
    return tuple(found[:4096])


def _quantize_signed(values: np.ndarray, step: int) -> np.ndarray:
    magnitude = np.abs(values.astype(np.int64, copy=False))
    quantized = (magnitude + step // 2) // step
    return np.where(values < 0, -quantized, quantized).astype(np.int64)


def enumerate_transient_frontiers(
    samples: np.ndarray,
    sample_rate: int,
    *,
    profile_check=None,
) -> tuple[tuple[SparseTransientProposal, ...], dict[str, int]]:
    """Exhaust the frozen tuple lattice and retain exact Pareto frontiers."""

    source, peaks = np.asarray(samples), detect_transient_peaks(samples)
    supports, offsets = (32, 64, 128, 256, 512), (-8, -4, -2, -1, 0, 1, 2, 4, 8)
    steps, counts = (1, 2, 4, 8, 16, 32, 64, 128, 256), (1, 2, 4, 8, 16, 32, 64, 128)
    raw_trials = valid_windows = deduplicated = 0
    all_frontiers = []
    for peak_rank, (channel, peak, _) in enumerate(peaks):
        if profile_check is not None:
            profile_check(f"frontier-peak-{peak_rank}")
        for support_index, support in enumerate(supports):
            group = {}
            for pre_index, pre_roll in enumerate((0, support // 16, support // 8, support // 4)):
                for offset_index, offset in enumerate(offsets):
                    onset = peak - pre_roll + offset
                    raw_trials += len(steps) * len(counts)
                    if onset < 0 or onset + support > source.shape[0]:
                        continue
                    valid_windows += 1
                    window = source[onset : onset + support, channel]
                    coefficients = haar_lift_forward(window)
                    for step_index, step in enumerate(steps):
                        quantized = _quantize_signed(coefficients, step)
                        ranked = sorted(
                            (int(item) for item in np.flatnonzero(quantized)),
                            key=lambda item: (-abs(int(quantized[item])), item),
                        )
                        for count_index, requested in enumerate(counts):
                            chosen = ranked[: min(requested, len(ranked))]
                            if not chosen:
                                continue
                            positions = tuple(sorted(chosen))
                            values = tuple(int(quantized[item]) for item in positions)
                            if any(abs(value) > MAX_VALUE for value in values):
                                continue
                            event = SparseTransientEvent(
                                channel, onset, support, step, positions, values
                            )
                            try:
                                restored = expand_event(event)
                            except ValueError:
                                continue
                            difference = window.astype(np.int64) - restored.astype(np.int64)
                            error = int(np.sum(difference * difference, dtype=np.uint64))
                            record = pack_tse1(
                                source.shape[0], sample_rate, source.shape[1], [event]
                            )[HEADER.size:]
                            order = (support_index, pre_index, offset_index, step_index, count_index)
                            current = SparseTransientProposal(event, record, error, peak_rank, order)
                            previous = group.get(record)
                            if previous is None or order < previous.order:
                                group[record] = current
            deduplicated += len(group)
            candidates = sorted(group.values(), key=lambda item: (
                len(item.record), item.squared_error,
                len(item.event.positions) + 12 * item.event.support,
                item.order, item.record))
            best_error = None
            for candidate in candidates:
                if best_error is None or candidate.squared_error < best_error:
                    all_frontiers.append(candidate)
                    best_error = candidate.squared_error
    global_unique = {}
    for candidate in all_frontiers:
        previous = global_unique.get(candidate.record)
        if previous is None or (candidate.peak_rank, candidate.order) < (
            previous.peak_rank, previous.order
        ):
            global_unique[candidate.record] = candidate
    proposals = tuple(sorted(global_unique.values(), key=lambda item: (
        item.peak_rank, item.order, item.record)))
    if len(proposals) > 131_072:
        raise SparseTransientProfileBound("S19 Pareto proposal bound exceeded")
    return proposals, {
        "peak_count": len(peaks), "raw_tuple_trials": raw_trials,
        "valid_windows": valid_windows,
        "group_deduplicated_records": deduplicated,
        "frontier_records": len(all_frontiers), "global_proposals": len(proposals),
    }
