from __future__ import annotations

import ctypes
import os
from pathlib import Path
import struct
import zlib

import numpy as np
import pytest

from experiments import r277_s19_sparse_transient_gate as s19_gate
from reference.maf_p0.lapped_oracle import encode_lapped_stream
from reference.maf_p0.native_core import NativeCoreError, NativeMain0Decoder
from reference.maf_p0.transient import haar_lift_forward
from reference.maf_p0.transient_sparse import (
    HEADER,
    RECORD,
    SparseTransientEvent,
    expand_event,
    pack_tse1,
    render_prediction,
    unpack_tse1,
)
from reference.maf_p0.transient_truth_candidate import (
    decode_sparse_transient_truth_candidate,
    detect_transient_peaks,
    encode_sparse_transient_truth_candidate,
)


def _native() -> NativeMain0Decoder | None:
    configured = os.environ.get("RESONITH_NATIVE_CORE")
    if configured and Path(configured).is_file():
        return NativeMain0Decoder(configured)
    return None


def _event_from_pcm(
    samples: np.ndarray,
    *,
    channel: int = 0,
    onset: int = 100,
) -> SparseTransientEvent:
    coefficients = haar_lift_forward(np.asarray(samples, dtype=np.int16))
    positions = tuple(int(item) for item in np.flatnonzero(coefficients))
    values = tuple(int(coefficients[item]) for item in positions)
    return SparseTransientEvent(
        channel, onset, len(samples), 1, positions, values
    )


def _rechecksum(payload: bytearray) -> bytes:
    struct.pack_into("<I", payload, 36, zlib.crc32(payload[HEADER.size:]))
    return bytes(payload)


def test_tse1_capability_gate_preserves_legacy_s12_decode() -> None:
    candidate = NativeMain0Decoder(s19_gate.CANDIDATE_CORE)
    baseline = NativeMain0Decoder(s19_gate.BASELINE_CORE)
    source = np.zeros((2048, 1), dtype=np.int16)
    source[700:704, 0] = (1200, -900, 600, -300)
    payload = encode_lapped_stream(
        source, 48000, coefficients_per_frame=32, half_window=512,
        band_count=24, entropy_backend="bounded", transform_backend="fixed",
        density_backend="adaptive", native_analyzer=candidate,
        native_decoder=candidate,
    ).payload
    assert np.array_equal(
        baseline.decode_lapped(payload).samples,
        candidate.decode_lapped(payload).samples,
    )
    transient = np.zeros(32, dtype=np.int16)
    transient[0] = 1
    with pytest.raises(RuntimeError, match="does not support the TSE1 ABI"):
        baseline.open_sparse_transients(pack_tse1(
            2048, 48000, 1, (_event_from_pcm(transient),)
        ))

    class PartialLibrary:
        resonith_tse1_inspect = object()

    partial = NativeMain0Decoder.__new__(NativeMain0Decoder)
    partial._library = PartialLibrary()
    with pytest.raises(RuntimeError, match="partial TSE1 ABI"):
        partial._configure_sparse_transient_abi(ctypes.POINTER(ctypes.c_uint8))


def test_typed_windows_rss_failure_is_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Function:
        def __init__(self, result: int) -> None:
            self.result = result

        def __call__(self, *_args: object) -> int:
            return self.result

    class Library:
        GetCurrentProcess = Function(-1)
        GetProcessMemoryInfo = Function(0)

    monkeypatch.setattr(ctypes, "WinDLL", lambda *_args, **_kwargs: Library())
    ctypes.set_last_error(5)
    with pytest.raises(s19_gate.SparseTransientProfileBound, match="WinError 5"):
        s19_gate._peak_rss_bytes()
    Library.GetProcessMemoryInfo = Function(1)
    with pytest.raises(s19_gate.SparseTransientProfileBound, match="reported zero"):
        s19_gate._peak_rss_bytes()


def test_tse1_scalar_native_roundtrip_and_callback_partitions() -> None:
    first = np.zeros(32, dtype=np.int16)
    first[7], first[8] = 32767, -32768
    second = np.arange(-16, 16, dtype=np.int16) * 31
    events = (
        _event_from_pcm(first, channel=0, onset=768),
        _event_from_pcm(second, channel=1, onset=1024),
    )
    payload = pack_tse1(2048, 48000, 2, events)
    decoded = unpack_tse1(payload)
    assert pack_tse1(2048, 48000, 2, decoded.events) == payload
    expected = render_prediction(decoded)
    assert np.array_equal(expected[768:800, 0], first)
    assert np.array_equal(expected[1024:1056, 1], second)
    assert decoded.resource_score == sum(
        len(event.positions) + 12 * event.support for event in events
    )

    native = _native()
    if native is None:
        pytest.skip("candidate native Core is not configured")
    native_decoded = native.open_sparse_transients(payload)
    assert np.array_equal(
        native_decoded.bank,
        np.concatenate(decoded.expanded),
    )
    full = np.zeros((2048, 2), dtype=np.int16)
    native.mix_sparse_transient_session(native_decoded, full)
    assert np.array_equal(full, expected)
    partitions = (7, 5, 4, 9, 2023)
    cursor, pieces = 0, []
    for count in partitions:
        piece = np.zeros((count, 2), dtype=np.int16)
        native.mix_sparse_transient_session(
            native_decoded, piece, start_frame=cursor
        )
        pieces.append(piece)
        cursor += count
    assert cursor == 2048
    assert np.array_equal(np.concatenate(pieces), expected)


def test_all_hop_phases_and_signed_full_scale() -> None:
    for phase in range(512):
        for channel, amplitude in ((0, 32767), (1, -32768)):
            local = np.zeros(32, dtype=np.int16)
            local[16] = amplitude
            onset = 768 + phase - 16
            event = _event_from_pcm(local, channel=channel, onset=onset)
            payload = pack_tse1(2048, 48000, 2, [event])
            prediction = render_prediction(unpack_tse1(payload))
            assert prediction[768 + phase, channel] == amplitude
            assert np.count_nonzero(prediction[:, channel]) == 1


def test_detector_edges_and_earliest_maximum() -> None:
    assert detect_transient_peaks(np.zeros((1, 2), dtype=np.int16)) == ()
    samples = np.zeros((64, 1), dtype=np.int16)
    samples[20:22, 0] = (5000, 0)
    peaks = detect_transient_peaks(samples)
    assert peaks
    assert peaks[0][0] == 0
    assert peaks[0][1] == 20


def test_candidate_exact_fallback_and_decoded_candidate() -> None:
    source = np.zeros((2048, 2), dtype=np.int16)
    local = np.zeros(32, dtype=np.int16)
    local[8], local[9] = 12000, -9000
    event = _event_from_pcm(local, channel=0, onset=900)
    source[900:932, 0] = local
    native = _native()
    incumbent = encode_lapped_stream(
        source,
        48000,
        coefficients_per_frame=32,
        half_window=512,
        band_count=24,
        entropy_backend="bounded",
        transform_backend="fixed",
        density_backend="adaptive",
        native_analyzer=native,
        native_decoder=native,
    ).payload
    fallback = encode_sparse_transient_truth_candidate(
        source, 48000, incumbent, [],
        coefficients_per_frame=32, native_decoder=native,
    )
    assert fallback.selected_payload == incumbent
    assert fallback.candidate_payload == incumbent
    candidate = encode_sparse_transient_truth_candidate(
        source, 48000, incumbent, [event],
        coefficients_per_frame=32, native_decoder=native,
    )
    rate, decoded = decode_sparse_transient_truth_candidate(
        candidate.candidate_payload, native_decoder=native
    )
    assert rate == 48000
    assert np.array_equal(decoded, candidate.candidate_reconstruction)


def test_malformed_and_overflow_inputs_fail_closed() -> None:
    local = np.zeros(32, dtype=np.int16)
    local[5] = 1000
    payload = pack_tse1(2048, 48000, 1, [_event_from_pcm(local)])
    native = _native()
    for length in range(len(payload)):
        with pytest.raises(ValueError):
            unpack_tse1(payload[:length])
        if native is not None:
            with pytest.raises((NativeCoreError, ValueError)):
                native.open_sparse_transients(payload[:length])

    mutations = []
    bad = bytearray(payload)
    bad[4] = 2
    mutations.append(_rechecksum(bad))
    bad = bytearray(payload)
    bad[5] = 1
    mutations.append(_rechecksum(bad))
    for offset in (18, HEADER.size + 18):
        bad = bytearray(payload)
        bad[offset] = 1
        mutations.append(_rechecksum(bad))
    for offset, value in ((HEADER.size + 1, 4), (HEADER.size + 1, 10),
                          (HEADER.size + 2, 9)):
        bad = bytearray(payload)
        bad[offset] = value
        mutations.append(_rechecksum(bad))
    for count in (0, 129):
        bad = bytearray(payload)
        struct.pack_into("<H", bad, HEADER.size + 8, count)
        mutations.append(_rechecksum(bad))
    bad = bytearray(payload)
    struct.pack_into("<I", bad, HEADER.size + 4, 0xFFFF_FFFF)
    mutations.append(_rechecksum(bad))
    bad = bytearray(payload)
    struct.pack_into("<I", bad, HEADER.size + 4, 0xFFFF_FFE0)
    mutations.append(_rechecksum(bad))
    bad = bytearray(payload)
    bad[HEADER.size + 18] = 1
    mutations.append(_rechecksum(bad))
    bad = bytearray(payload)
    bad[-1] ^= 1
    mutations.append(bytes(bad))
    for header_offset, value in ((20, 4097), (24, 131073),
                                 (28, 2097153), (32, 2097153)):
        bad = bytearray(payload)
        struct.pack_into("<I", bad, header_offset, value)
        mutations.append(_rechecksum(bad))
    mutations.extend((
        _replace_value_bytes(payload, b"\x00"),
        _replace_value_bytes(payload, b"\x80\x80\x80\x80\x00"),
        _replace_value_bytes(payload, b"\x80" * 5),
        _replace_value_bytes(payload, b"\x80" * 10),
        _replace_value_bytes(payload, b"\x81\x00"),
        _replace_value_bytes(payload, _uleb(16_777_216)),
        _replace_value_bytes(payload, _uleb(16_777_215)),
        _replace_value_bytes(payload, _uleb(16_777_214)),
        _replace_value_bytes(payload, _uleb(16_777_213)),
    ))
    bad = bytearray(payload)
    bad[HEADER.size + RECORD.size] |= 0xE0
    mutations.append(_rechecksum(bad))
    two = pack_tse1(2048, 48000, 1, (
        _event_from_pcm(local, onset=100), _event_from_pcm(local, onset=200)
    ))
    second = _second_record_offset(two)
    bad = bytearray(two)
    struct.pack_into("<I", bad, second + 4, 110)
    mutations.append(_rechecksum(bad))
    bad = bytearray(two)
    struct.pack_into("<I", bad, second + 4, 50)
    mutations.append(_rechecksum(bad))
    packed_two = pack_tse1(
        2048, 48000, 1,
        [SparseTransientEvent(0, 100, 32, 1, (0, 1), (1, 1))],
    )
    bad = bytearray(packed_two)
    position_start = HEADER.size + RECORD.size
    bad[position_start] = 0
    bad[position_start + 1] = 0
    mutations.append(_rechecksum(bad))
    bad = bytearray(packed_two)
    bad[position_start] = 1
    bad[position_start + 1] = 0
    mutations.append(_rechecksum(bad))
    for mutation in mutations:
        with pytest.raises(ValueError):
            unpack_tse1(mutation)

    with pytest.raises(ValueError):
        pack_tse1(2048, 48000, 1, [
            SparseTransientEvent(0, 0, 32, 1, (0,), (8_388_608,))
        ])
    with pytest.raises(ValueError):
        unpack_tse1(
            _replace_value_bytes(payload, b"\x80\x80\x80\x80\x00")
        )

    if native is not None:
        for mutation in mutations:
            with pytest.raises(NativeCoreError):
                native.open_sparse_transients(mutation)


def test_complete_gate_orders_runs_and_requires_retained_identity(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    identity = {"bytes": 7, "stream_sha256": "a" * 64,
                "decoded_pcm16_sha256": "b" * 64}
    ordered = tuple(
        {"id": name, "retained_selected": dict(identity)}
        for name in ("a", "b", "c", "d", "e")
    )
    calls: list[str] = []

    def long_ok(_authority: object, run_id: int, _root: Path) -> dict[str, object]:
        calls.append(f"long-{run_id}")
        return {"verdict": "PASS", "retained_selected": dict(identity)}

    def short_ok(_authority: object, run_id: int, _root: Path) -> dict[str, object]:
        calls.append(f"short-{run_id}")
        return {"verdict": "PASS", "items": ordered}

    monkeypatch.setattr(s19_gate, "run_long", long_ok)
    monkeypatch.setattr(s19_gate, "run_short", short_ok)
    report = s19_gate.complete_gate({}, tmp_path / "pass")
    assert report["verdict"] == "PASS"
    assert calls == ["long-1", "long-2", "short-1", "short-2"]

    calls.clear()
    monkeypatch.setattr(s19_gate, "run_long", lambda *_args: calls.append("long-1") or {"verdict": "FAIL"})
    report = s19_gate.complete_gate({}, tmp_path / "stop")
    assert report["verdict"] == "FAIL"
    assert calls == ["long-1"]

    calls.clear()
    def long_mismatch(_authority: object, run_id: int, _root: Path) -> dict[str, object]:
        calls.append(f"long-{run_id}")
        changed = dict(identity)
        if run_id == 2:
            changed["stream_sha256"] = "c" * 64
        return {"verdict": "PASS", "retained_selected": changed}
    monkeypatch.setattr(s19_gate, "run_long", long_mismatch)
    report = s19_gate.complete_gate({}, tmp_path / "long-mismatch")
    assert report["verdict"] == "FAIL"
    assert calls == ["long-1", "long-2"]

    calls.clear()
    monkeypatch.setattr(s19_gate, "run_long", long_ok)
    monkeypatch.setattr(s19_gate, "run_short", lambda *_args: calls.append("short-1") or {"verdict": "FAIL"})
    report = s19_gate.complete_gate({}, tmp_path / "short-stop")
    assert report["verdict"] == "FAIL"
    assert calls == ["long-1", "long-2", "short-1"]

    calls.clear()
    def short_mismatch(_authority: object, run_id: int, _root: Path) -> dict[str, object]:
        calls.append(f"short-{run_id}")
        return {"verdict": "PASS", "items": ordered if run_id == 1 else tuple(reversed(ordered))}
    monkeypatch.setattr(s19_gate, "run_short", short_mismatch)
    report = s19_gate.complete_gate({}, tmp_path / "short-mismatch")
    assert report["verdict"] == "FAIL"
    assert calls == ["long-1", "long-2", "short-1", "short-2"]


def test_profile_fallback_replaces_provisional_before_verification(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    monkeypatch.setattr(s19_gate.sys, "argv", ["gate", "--phase=complete"])
    assert s19_gate._single_cli_value("--phase") == "complete"
    monkeypatch.setattr(s19_gate.sys, "argv", ["gate", "--phase", "synthetic", "--phase=complete"])
    with pytest.raises(RuntimeError, match="duplicate option"):
        s19_gate._single_cli_value("--phase")
    assert s19_gate._peak_rss_bytes() > 0
    guard = s19_gate.ProfileGuard(1.0, 1.0, 1 << 30, 1 << 20)
    def rss_failure() -> int:
        raise s19_gate.SparseTransientProfileBound("RSS unavailable")
    monkeypatch.setattr(s19_gate, "_peak_rss_bytes", rss_failure)
    with pytest.raises(s19_gate.SparseTransientProfileBound, match="RSS unavailable"):
        guard.check("rss-witness")
    selected = tmp_path / "selected.resonith"
    selected.write_bytes(b"provisional")
    snapshots: list[dict[str, object]] = []
    class Guard:
        peak_memory = 0

        def resources(self) -> dict[str, object]:
            snapshot = {"candidate": True}
            snapshots.append(snapshot)
            return snapshot
    def retain(path: Path, payload: bytes, *_args: object) -> dict[str, object]:
        assert not path.exists()
        path.write_bytes(payload)
        return {"path": str(path), "bytes": len(payload), "stream_sha256": "a" * 64,
                "decoded_pcm16_sha256": "b" * 64}
    monkeypatch.setattr(s19_gate, "_retain_and_verify", retain)
    retained, candidate_resources, recovery = s19_gate._recover_incumbent(
        selected, b"incumbent", object(), 48000, np.zeros((1, 1), dtype=np.int16), Guard())
    assert selected.read_bytes() == b"incumbent"
    assert candidate_resources is snapshots[0]
    assert retained["bytes"] == recovery["retained_bytes"] == 9
    assert recovery["rss_measurement_available"] is False


def _replace_value_bytes(payload: bytes, replacement: bytes) -> bytes:
    source = bytearray(payload)
    fields = list(RECORD.unpack_from(source, HEADER.size))
    position_bytes = fields[7]
    value_start = HEADER.size + RECORD.size + position_bytes
    old_value_bytes = fields[8]
    source[value_start : value_start + old_value_bytes] = replacement
    fields[8] = len(replacement)
    fields[9] = RECORD.size + position_bytes + len(replacement)
    RECORD.pack_into(source, HEADER.size, *fields)
    struct.pack_into("<I", source, 32, len(source))
    return _rechecksum(source)


def _uleb(value: int) -> bytes:
    output = bytearray()
    while True:
        octet = value & 0x7F
        value >>= 7
        output.append(octet | (0x80 if value else 0))
        if not value:
            return bytes(output)


def _second_record_offset(payload: bytes) -> int:
    return HEADER.size + RECORD.unpack_from(payload, HEADER.size)[9]
