#!/usr/bin/env python3
"""Execute the frozen R-279 sparse-transient S19 evidence gate."""
from __future__ import annotations
import argparse
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import zlib
ROOT = Path(__file__).resolve().parents[1]
EXECUTION_MANIFEST = ROOT / "experiments/fixtures/r279_s19_execution_manifest_v1.json"
THREAD_VARIABLES = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")
for _thread_variable in THREAD_VARIABLES:
    os.environ[_thread_variable] = "16"
def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()
def _single_cli_value(name: str) -> str | None:
    values = []
    for index, argument in enumerate(sys.argv):
        if argument == name:
            if index + 1 >= len(sys.argv) or sys.argv[index + 1].startswith("--"):
                raise RuntimeError(f"R279 missing value for {name}")
            values.append(sys.argv[index + 1])
        elif argument.startswith(name + "="):
            values.append(argument.split("=", 1)[1])
    if len(values) > 1:
        raise RuntimeError(f"R279 duplicate option: {name}")
    return values[0] if values else None
def _bootstrap_execution_manifest() -> dict[str, object] | None:
    """Close real-audio code/tool identities before scientific imports."""
    if _single_cli_value("--phase") != "complete":
        return None
    expected = _single_cli_value("--execution-manifest-sha256")
    if expected is None:
        raise RuntimeError("complete phase requires an approved execution manifest SHA-256")
    if sha256_path(EXECUTION_MANIFEST) != expected:
        raise RuntimeError("R279 execution manifest identity differs")
    manifest = json.loads(EXECUTION_MANIFEST.read_text(encoding="utf-8"))
    authority_descriptor = manifest["authority"]
    authority_path = ROOT / authority_descriptor["path"]
    if sha256_path(authority_path) != authority_descriptor["sha256"]:
        raise RuntimeError("R279 authority identity differs")
    authority = json.loads(authority_path.read_text(encoding="utf-8"))
    for item in authority["baseline_source_authorities"]:
        relative = item["path"]
        if relative == "reference/maf_p0/native_core.py":
            blob = subprocess.check_output(["git", "-C", str(ROOT), "show",
                f"{authority['baseline_revision']}:{relative}"])
            actual = hashlib.sha256(blob).hexdigest()
        else:
            actual = sha256_path(ROOT / relative)
        if actual != item["sha256"]:
            raise RuntimeError(f"R279 baseline source identity differs: {relative}")
    baseline, measured_total = manifest["source_revision_before_implementation"], 0
    for item in manifest["allowlisted_implementation"]:
        relative, path = item["path"], ROOT / item["path"]
        if not path.is_file() or sha256_path(path) != item["sha256"]:
            raise RuntimeError(f"R279 implementation identity differs: {relative}")
        tracked = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{baseline}:{relative}"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
        if tracked:
            fields = subprocess.check_output(["git", "-C", str(ROOT), "diff", "--numstat", baseline, "--", relative], text=True).split()
            measured, declared = sum(map(int, fields[:2])), item["changed_lines"]
        else:
            measured, declared = len(path.read_text(encoding="utf-8").splitlines()), item["added_lines"]
        if measured != declared or measured > item["maximum_added_or_changed_lines"]:
            raise RuntimeError(f"R279 line authority differs: {relative}")
        measured_total += measured
    if measured_total != manifest["total_added_or_changed_lines"] or measured_total > manifest["maximum_total_added_or_changed_lines"]:
        raise RuntimeError("R279 cumulative line authority differs")
    for section in ("binaries", "toolchain"):
        for descriptor in manifest[section].values():
            if not isinstance(descriptor, dict) or "path" not in descriptor:
                continue
            path = Path(descriptor["path"])
            if not path.is_file() or sha256_path(path) != descriptor["sha256"] or ("bytes" in descriptor and path.stat().st_size != descriptor["bytes"]):
                raise RuntimeError(f"R279 {section} identity differs: {path}")
    receipt = manifest["focused_execution"]["synthetic_receipt"]
    receipt_path = Path(receipt["path"])
    if sha256_path(receipt_path) != receipt["sha256"]:
        raise RuntimeError("R279 synthetic receipt identity differs")
    focused = json.loads(receipt_path.read_text(encoding="utf-8"))
    if focused.get("verdict") != "PASS" or focused.get("failures") != 0:
        raise RuntimeError("R279 synthetic receipt is not PASS")
    return manifest
BOOTSTRAP_MANIFEST = _bootstrap_execution_manifest()
import numpy as np
if BOOTSTRAP_MANIFEST is not None:
    for _package in ("numpy", "scipy", "pystoi"):
        if importlib.metadata.version(_package) != BOOTSTRAP_MANIFEST["toolchain"][_package]:
            raise RuntimeError(f"R279 scientific package version differs: {_package}")
REFERENCE = ROOT / "reference"
for item in (ROOT, REFERENCE):
    if str(item) not in sys.path:
        sys.path.insert(0, str(item))
from maf_p0.lapped_oracle import encode_lapped_stream  # noqa: E402
from maf_p0.native_core import NativeMain0Decoder  # noqa: E402
from experiments.r216_s12_metrics import compute_metrics, quality_axes  # noqa: E402
from maf_p0.transient_sparse import (  # noqa: E402
    SparseTransientEvent,
    expand_event,
)
from maf_p0.transient_truth_candidate import (  # noqa: E402
    SparseTransientProfileBound,
    SparseTransientProposal,
    decode_sparse_transient_truth_candidate,
    detect_transient_peaks,
    encode_sparse_transient_truth_candidate,
    enumerate_transient_frontiers,
)
from maf_p0.wav_io import read_pcm16_channels  # noqa: E402
AUTHORITY = ROOT / "experiments/fixtures/r277_s19_authority_v1.json"
AUTHORITY_SHA256 = "873c2e1d8f11288816ab3f1f7af39b8ed81ac903c5296a0238d8bf01e3f2b862"
SYNTHETIC = ROOT / "experiments/fixtures/r277_s19_synthetic_vectors_v1.json"
BASELINE_CORE = ROOT / "artifacts/r277-s19-authority/s12-baseline-core.dll"
CANDIDATE_CORE = ROOT / "build/r277-s19-cpp23-clang22-ninja/libresonith_core_shared.dll"
OUTPUT = ROOT / "artifacts/r277-s19-sparse-transient"
HALF_WINDOW = 512
def pcm16_sha256(samples: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(samples, dtype="<i2").tobytes()).hexdigest()
def _peak_rss_bytes() -> int:
    """Return process peak resident working set on Windows without a dependency."""
    if os.name != "nt":
        return 0
    import ctypes
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
            ("PrivateUsage", ctypes.c_size_t)]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32.GetCurrentProcess.argtypes = []
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    process = kernel32.GetCurrentProcess()
    ok = psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb)
    if not ok:
        raise SparseTransientProfileBound(
            f"S19 RSS measurement unavailable: WinError {ctypes.get_last_error()}")
    if counters.PeakWorkingSetSize <= 0:
        raise SparseTransientProfileBound("S19 RSS measurement reported zero")
    return int(counters.PeakWorkingSetSize)
class ProfileGuard:
    """Bound one in-process phase and the command-lifetime process RSS."""
    def __init__(self, wall_seconds: float, cpu_seconds: float,
                 memory_bytes: int, storage_bytes: int) -> None:
        self.started, self.cpu_started = time.perf_counter(), time.process_time()
        self.wall_seconds, self.cpu_seconds = wall_seconds, cpu_seconds
        self.memory_bytes, self.storage_bytes = memory_bytes, storage_bytes
        self.peak_memory, self.peak_storage = 0, 0
        if any(os.environ.get(name) != "16" for name in THREAD_VARIABLES):
            raise SparseTransientProfileBound("S19 configured thread limit differs")
    def check(self, stage: str, retained_bytes: int = 0) -> None:
        self.peak_memory = max(self.peak_memory, _peak_rss_bytes())
        self.peak_storage = max(self.peak_storage, retained_bytes)
        elapsed, cpu = time.perf_counter() - self.started, time.process_time() - self.cpu_started
        if elapsed > self.wall_seconds:
            raise SparseTransientProfileBound(f"S19 wall profile exceeded at {stage}: {elapsed:.3f}s")
        if cpu > self.cpu_seconds:
            raise SparseTransientProfileBound(f"S19 CPU profile exceeded at {stage}: {cpu:.3f}s")
        if self.peak_memory > self.memory_bytes:
            raise SparseTransientProfileBound(f"S19 RSS profile exceeded at {stage}: {self.peak_memory}B")
        if retained_bytes > self.storage_bytes:
            raise SparseTransientProfileBound(f"S19 storage profile exceeded at {stage}: {retained_bytes}B")
    def resources(self) -> dict[str, object]:
        return {"wall_seconds": time.perf_counter() - self.started,
            "process_cpu_seconds": time.process_time() - self.cpu_started,
            "command_peak_rss_bytes": self.peak_memory,
            "retained_storage_high_water_bytes": self.peak_storage,
            "configured_cpu_threads": 16, "configured_backend": "cpu-only"}
@dataclass(frozen=True)
class PricedProposal:
    proposal: SparseTransientProposal; heuristic_price: int; reconstruction_cost: int
    local_original_bytes: int; local_residual_bytes: int
def _event_local_prediction(
    proposal: SparseTransientProposal,
    start: int,
    end: int,
    channels: int,
) -> np.ndarray:
    output = np.zeros((end - start, channels), dtype=np.int16)
    event = proposal.event
    output[
        event.onset - start : event.onset - start + event.support,
        event.channel,
    ] = expand_event(event)
    return output
def _encode_s12(
    samples: np.ndarray,
    sample_rate: int,
    coefficients_per_frame: int,
    native: NativeMain0Decoder,
) -> bytes:
    return encode_lapped_stream(
        samples,
        sample_rate,
        coefficients_per_frame=coefficients_per_frame,
        half_window=HALF_WINDOW,
        band_count=24,
        entropy_backend="bounded",
        transform_backend="fixed",
        density_backend="adaptive",
        native_analyzer=native,
        native_decoder=native,
    ).payload
def price_proposals(
    source: np.ndarray,
    sample_rate: int,
    coefficients_per_frame: int,
    proposals: tuple[SparseTransientProposal, ...],
    native: NativeMain0Decoder,
    guard: ProfileGuard,
) -> tuple[tuple[PricedProposal, ...], dict[str, int]]:
    """Apply the exact frozen local-S12 heuristic without additive claims."""
    original_cache: dict[tuple[int, int], int] = {}
    priced: list[PricedProposal] = []
    rejected_residual = local_encodes = 0
    for ordinal, proposal in enumerate(proposals):
        event = proposal.event
        halo_begin = max(0, event.onset - HALF_WINDOW)
        start = (halo_begin // HALF_WINDOW) * HALF_WINDOW
        halo_end = event.onset + event.support + HALF_WINDOW
        end = min(
            source.shape[0],
            ((halo_end + HALF_WINDOW - 1) // HALF_WINDOW) * HALF_WINDOW,
        )
        key = (start, end)
        original_bytes = original_cache.get(key)
        local = source[start:end]
        if original_bytes is None:
            original_bytes = len(_encode_s12(
                local, sample_rate, coefficients_per_frame, native
            ))
            original_cache[key] = original_bytes
            local_encodes += 1
        prediction = _event_local_prediction(
            proposal, start, end, source.shape[1]
        )
        residual64 = local.astype(np.int64) - prediction.astype(np.int64)
        if np.any(residual64 < -32768) or np.any(residual64 > 32767):
            rejected_residual += 1
            continue
        residual_bytes = len(_encode_s12(
            residual64.astype(np.int16),
            sample_rate,
            coefficients_per_frame,
            native,
        ))
        local_encodes += 1
        priced.append(PricedProposal(
            proposal,
            len(proposal.record) + residual_bytes - original_bytes,
            len(event.positions) + 12 * event.support,
            original_bytes,
            residual_bytes,
        ))
        if ordinal & 63 == 63:
            guard.check(f"local-price-{ordinal + 1}")
    return tuple(priced), {
        "local_s12_encode_count": local_encodes,
        "original_local_cache_entries": len(original_cache),
        "residual_overflow_rejections": rejected_residual,
        "priced_proposals": len(priced),
    }
def _state_key(state: tuple[int, int, tuple[bytes, ...], tuple[int, ...]]) -> tuple:
    price, cost, records, _ = state
    return price, cost, len(records), records
def select_intervals(
    priced: tuple[PricedProposal, ...], channels: int
) -> tuple[SparseTransientEvent, ...]:
    """Run one canonical non-overlapping interval DP per channel."""
    selected: list[PricedProposal] = []
    for channel in range(channels):
        lane = sorted(
            (item for item in priced if item.proposal.event.channel == channel),
            key=lambda item: (
                item.proposal.event.onset + item.proposal.event.support,
                item.proposal.event.onset,
                item.proposal.record,
            ),
        )
        ends = [item.proposal.event.onset + item.proposal.event.support for item in lane]
        predecessors = []
        for index, item in enumerate(lane):
            onset = item.proposal.event.onset
            low, high = 0, index
            while low < high:
                middle = (low + high) // 2
                if ends[middle] <= onset:
                    low = middle + 1
                else:
                    high = middle
            predecessors.append(low - 1)
        states = [(0, 0, (), ())]
        for index, item in enumerate(lane):
            base = states[predecessors[index] + 1]
            take = (
                base[0] + item.heuristic_price,
                base[1] + item.reconstruction_cost,
                base[2] + (item.proposal.record,),
                base[3] + (index,),
            )
            skip = states[-1]
            states.append(take if _state_key(take) < _state_key(skip) else skip)
        selected.extend(lane[index] for index in states[-1][3])
    selected.sort(key=lambda item: (
        item.proposal.event.channel,
        item.proposal.event.onset,
        item.proposal.event.support,
        item.proposal.record,
    ))
    return tuple(item.proposal.event for item in selected)
def validate_authority(execution_manifest_sha256: str | None = None) -> dict[str, object]:
    authority = json.loads(AUTHORITY.read_text(encoding="utf-8"))
    failures = []
    if sha256_path(AUTHORITY) != AUTHORITY_SHA256:
        failures.append({"id": "authority-self", "expected": AUTHORITY_SHA256, "actual": sha256_path(AUTHORITY)})
    for name, path, expected in (
        ("authority", AUTHORITY, None),
        ("synthetic", SYNTHETIC, authority["extra_inputs"]["synthetic_vectors"]["sha256"]),
        ("baseline-core", BASELINE_CORE, authority["current_output_identical_baseline"]["core_sha256"]),
    ):
        actual = sha256_path(path) if path.is_file() else None
        if expected is not None and actual != expected:
            failures.append({"id": name, "expected": expected, "actual": actual})
    for item in authority["baseline_source_authorities"]:
        path = ROOT / item["path"]
        if item["path"] == "reference/maf_p0/native_core.py":
            blob = subprocess.check_output(
                ["git", "-C", str(ROOT), "show", f"{authority['baseline_revision']}:{item['path']}"]
            )
            actual = hashlib.sha256(blob).hexdigest()
        else:
            actual = sha256_path(path) if path.is_file() else None
        if actual != item["sha256"]:
            failures.append({"id": item["path"], "expected": item["sha256"], "actual": actual})
    for identifier, descriptor in (
        ("r221-aggregate", authority["r221_baseline"]),
        ("identity-report", authority["current_output_identical_baseline"]),
    ):
        path_key = "aggregate_path" if identifier == "r221-aggregate" else "identity_report_path"
        hash_key = "aggregate_sha256" if identifier == "r221-aggregate" else "identity_report_sha256"
        path = Path(descriptor[path_key])
        actual = sha256_path(path) if path.is_file() else None
        if actual != descriptor[hash_key]:
            failures.append({"id": identifier, "expected": descriptor[hash_key], "actual": actual})
    registered_path = Path(authority["r221_baseline"]["registered_manifest_path"])
    if sha256_path(registered_path) != authority["r221_baseline"]["registered_manifest_sha256"]:
        failures.append({"id": "registered-manifest"})
    aggregate = json.loads(Path(authority["r221_baseline"]["aggregate_path"]).read_text(encoding="utf-8"))
    registered = json.loads(registered_path.read_text(encoding="utf-8"))
    for item in registered["items"]:
        item_id = item["id"]
        receipt_path = ROOT / "artifacts/r221-s12-bounded-rate-direct" / item_id / "receipt.json"
        request_path = receipt_path.parent / "work-request.json"
        request = json.loads(request_path.read_text(encoding="utf-8"))
        source_path = Path(request["source_path"])
        if sha256_path(source_path) != item["source"]["file_sha256"]:
            failures.append({"id": f"source:{item_id}"})
        source_rate, source_pcm = read_pcm16_channels(source_path)
        if source_rate != item["source"]["sample_rate"] or pcm16_sha256(source_pcm) != item["source"]["pcm16_payload_sha256"]:
            failures.append({"id": f"source-pcm:{item_id}"})
        expected_receipt = aggregate["receipt_sha256"][item_id]
        if sha256_path(receipt_path) != expected_receipt:
            failures.append({"id": f"receipt:{item_id}"})
            continue
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        for retained in receipt["retained_files"]:
            retained_path = receipt_path.parent / retained["path"]
            if (not retained_path.is_file() or retained_path.stat().st_size != retained["bytes"]
                    or sha256_path(retained_path) != retained["sha256"]):
                failures.append({"id": f"retained:{item_id}:{retained['path']}"})
    for name in ("python", "opusenc", "opusdec"):
        descriptor = authority["runtime_authorities"][name]
        if sha256_path(Path(descriptor["path"])) != descriptor["sha256"]:
            failures.append({"id": f"runtime:{name}"})
    for item_id in ("long_speech", "patro_de_bateria"):
        descriptor = authority["extra_inputs"][item_id]
        source_path = Path(descriptor["path"])
        if sha256_path(source_path) != descriptor["file_sha256"]:
            failures.append({"id": f"extra-source:{item_id}"})
        incumbent_path = Path(descriptor["incumbent_path"])
        if sha256_path(incumbent_path) != descriptor["incumbent_sha256"]:
            failures.append({"id": f"extra-incumbent:{item_id}"})
        for path_key, hash_key in (("receipt_path", "receipt_sha256"), ("work_request_path", "work_request_sha256")):
            if path_key in descriptor and sha256_path(Path(descriptor[path_key])) != descriptor[hash_key]:
                failures.append({"id": f"extra-{path_key}:{item_id}"})
    if execution_manifest_sha256 is not None:
        actual_manifest = sha256_path(EXECUTION_MANIFEST)
        if actual_manifest != execution_manifest_sha256:
            failures.append({"id": "execution-manifest", "expected": execution_manifest_sha256, "actual": actual_manifest})
        execution = json.loads(EXECUTION_MANIFEST.read_text(encoding="utf-8"))
        for item in execution["allowlisted_implementation"]:
            path = ROOT / item["path"]
            if sha256_path(path) != item["sha256"]:
                failures.append({"id": f"implementation:{item['path']}"})
        for descriptor in execution["binaries"].values():
            path = Path(descriptor["path"])
            if path.stat().st_size != descriptor["bytes"] or sha256_path(path) != descriptor["sha256"]:
                failures.append({"id": f"binary:{descriptor['path']}"})
    if failures:
        raise RuntimeError(f"R277 authority closure failed: {failures}")
    return authority
def _reliable_counts(value: object, prefix: str = "") -> dict[str, int]:
    counts = {}
    if isinstance(value, dict):
        for key, item in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            counts.update(_reliable_counts(item, path))
    elif isinstance(value, int) and "reliable" in prefix and "count" in prefix:
        counts[prefix] = value
    return counts
def _numeric_suffix(value: object, suffix: str, prefix: str = "") -> dict[str, float]:
    found = {}
    if isinstance(value, dict):
        for key, item in value.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            found.update(_numeric_suffix(item, suffix, path))
    elif isinstance(value, (int, float)) and prefix.endswith(suffix):
        found[prefix] = float(value)
    return found
def quality_nonregression(source: np.ndarray, incumbent: np.ndarray,
                          candidate: np.ndarray, sample_rate: int,
                          categories: tuple[str, ...]) -> dict[str, object]:
    """Apply the frozen R-277 tolerances to the complete R-216 axis set."""
    baseline_report = compute_metrics(source, incumbent, sample_rate, categories)
    candidate_report = compute_metrics(source, candidate, sample_rate, categories)
    baseline_axes, candidate_axes = quality_axes(baseline_report), quality_axes(candidate_report)
    failures = []
    if set(baseline_axes) != set(candidate_axes):
        failures.append({"axis": "key-set", "baseline": sorted(baseline_axes),
            "candidate": sorted(candidate_axes)})
    for name in sorted(set(baseline_axes) & set(candidate_axes)):
        direction, baseline_value = baseline_axes[name]
        candidate_direction, candidate_value = candidate_axes[name]
        if direction != candidate_direction:
            failures.append({"axis": name, "reason": "direction-mismatch"}); continue
        if name.endswith(("speech.stoi", "speech.estoi")):
            tolerance = 0.0005
        elif "radian" in name:
            tolerance = 0.001
        elif name.endswith("correlation_error") or "coherence" in name or name.endswith("magnitude_cosine_similarity"):
            tolerance = 0.00001
        elif name.endswith("maximum_absolute_error"):
            tolerance = 1.0
        elif name.endswith("rms_error"):
            tolerance = 0.05
        elif "pre_echo" in name:
            tolerance = 0.25
        else:
            tolerance = 0.005
        regression = baseline_value - candidate_value if direction == "max" else candidate_value - baseline_value
        if regression > tolerance:
            failures.append({"axis": name, "direction": direction, "baseline": baseline_value,
                "candidate": candidate_value, "regression": regression, "tolerance": tolerance})
    baseline_counts, candidate_counts = _reliable_counts(baseline_report), _reliable_counts(candidate_report)
    if baseline_counts != candidate_counts:
        failures.append({"axis": "reliable-counts", "baseline": baseline_counts, "candidate": candidate_counts})
    baseline_coherence = _numeric_suffix(baseline_report, "circular_coherence")
    candidate_coherence = _numeric_suffix(candidate_report, "circular_coherence")
    if set(baseline_coherence) != set(candidate_coherence):
        failures.append({"axis": "coherence-key-set"})
    for name in sorted(set(baseline_coherence) & set(candidate_coherence)):
        regression = baseline_coherence[name] - candidate_coherence[name]
        if regression > 0.00001:
            failures.append({"axis": name, "baseline": baseline_coherence[name],
                "candidate": candidate_coherence[name], "regression": regression, "tolerance": 0.00001})
    return {"pass": not failures, "failures": failures,
        "baseline": baseline_report, "candidate": candidate_report}
def synthetic_gate(candidate: NativeMain0Decoder) -> dict[str, object]:
    """Repeat the focused signed/phase/callback checks without real audio."""
    from maf_p0.transient import haar_lift_forward
    from maf_p0.transient_sparse import HEADER, RECORD, pack_tse1, render_prediction, unpack_tse1
    def event(local: np.ndarray, channel: int, onset: int) -> SparseTransientEvent:
        coefficients = haar_lift_forward(local)
        positions = tuple(int(item) for item in np.flatnonzero(coefficients))
        return SparseTransientEvent(channel, onset, len(local), 1, positions,
            tuple(int(coefficients[item]) for item in positions))
    def rechecksum(data: bytearray) -> bytes:
        struct.pack_into("<I", data, 36, zlib.crc32(data[HEADER.size:]))
        return bytes(data)
    def uleb(value: int) -> bytes:
        output = bytearray()
        while True:
            octet, value = value & 0x7F, value >> 7
            output.append(octet | (0x80 if value else 0))
            if not value:
                return bytes(output)
    def replace_value(payload: bytes, replacement: bytes) -> bytes:
        data, fields = bytearray(payload), list(RECORD.unpack_from(payload, HEADER.size))
        start = HEADER.size + RECORD.size + fields[7]
        data[start:start + fields[8]] = replacement
        fields[8], fields[9] = len(replacement), RECORD.size + fields[7] + len(replacement)
        RECORD.pack_into(data, HEADER.size, *fields)
        struct.pack_into("<I", data, 32, len(data))
        return rechecksum(data)
    failures = partition_failures = seek_failures = 0
    vectors = 1
    if detect_transient_peaks(np.zeros((1, 2), dtype=np.int16)):
        failures += 1
    representative = None
    for phase in range(512):
        for channel, amplitude in ((0, 32767), (1, -32768)):
            local = np.zeros(32, dtype=np.int16); local[16] = amplitude
            item = event(local, channel, 768 + phase - 16)
            payload = pack_tse1(2048, 48000, 2, (item,))
            scalar = render_prediction(unpack_tse1(payload))
            session = candidate.open_sparse_transients(payload)
            native = np.zeros((2048, 2), dtype=np.int16)
            candidate.mix_sparse_transient_session(session, native)
            if not np.array_equal(scalar, native) or native[768 + phase, channel] != amplitude or np.count_nonzero(native) != 1:
                failures += 1
            representative = (payload, scalar)
            vectors += 1
    adjacent = np.zeros((2048, 2), dtype=np.int16)
    first = np.zeros(32, dtype=np.int16); first[31] = 32767
    second = np.zeros(32, dtype=np.int16); second[0] = -32768
    adjacent_events = (event(first, 0, 992), event(second, 0, 1024))
    opposite = np.zeros(32, dtype=np.int16); opposite[16] = 32767
    opposite_negative = np.zeros(32, dtype=np.int16); opposite_negative[16] = -32768
    for events in (adjacent_events, (event(opposite, 0, 1008), event(opposite_negative, 1, 1008))):
        payload = pack_tse1(2048, 48000, 2, events)
        scalar = render_prediction(unpack_tse1(payload))
        session = candidate.open_sparse_transients(payload)
        native = np.zeros((2048, 2), dtype=np.int16)
        candidate.mix_sparse_transient_session(session, native)
        if not np.array_equal(scalar, native):
            failures += 1
        representative = (payload, scalar); vectors += 1
    payload, expected = representative
    for partition in ((2048,), (1, 2047), (7, 5, 4, 9, 2023), (511, 1, 512, 1024)):
        session = candidate.open_sparse_transients(payload)
        cursor, pieces = 0, []
        for count in partition:
            piece = np.zeros((count, 2), dtype=np.int16)
            candidate.mix_sparse_transient_session(session, piece, start_frame=cursor)
            pieces.append(piece); cursor += count
        if cursor != 2048 or not np.array_equal(np.concatenate(pieces), expected):
            partition_failures += 1
    for start in (0, 767, 768, 1023, 1024, 1025, 1535, 2048):
        session = candidate.open_sparse_transients(payload)
        actual = np.zeros((2048 - start, 2), dtype=np.int16)
        candidate.mix_sparse_transient_session(session, actual, start_frame=start)
        if not np.array_equal(actual, expected[start:]):
            seek_failures += 1
    local = np.zeros(32, dtype=np.int16); local[5] = 1000
    valid = pack_tse1(2048, 48000, 1, (event(local, 0, 100),))
    fixed = []
    for offset, value, name in ((4, 2, "version"), (5, 1, "flags"), (18, 1, "header-reserved"),
                                (20, 4097, "header-events"), (24, 131073, "header-coefficients"),
                                (28, 2097153, "header-supports"), (32, 2097153, "header-bytes")):
        bad = bytearray(valid)
        (struct.pack_into("<I", bad, offset, value) if offset >= 20 else bad.__setitem__(offset, value))
        fixed.append((name, rechecksum(bad)))
    for offset, value, name in ((HEADER.size + 1, 4, "support-low"), (HEADER.size + 1, 10, "support-high"),
                                (HEADER.size + 2, 9, "step-high"), (HEADER.size + 8, 0, "zero-count"),
                                (HEADER.size + 8, 129, "event-count-high")):
        bad = bytearray(valid)
        (struct.pack_into("<H", bad, offset, value) if offset == HEADER.size + 8 else bad.__setitem__(offset, value))
        fixed.append((name, rechecksum(bad)))
    for onset, name in ((0xFFFFFFFF, "onset-max"), (0xFFFFFFE0, "onset-edge")):
        bad = bytearray(valid); struct.pack_into("<I", bad, HEADER.size + 4, onset)
        fixed.append((name, rechecksum(bad)))
    bad = bytearray(valid); bad[HEADER.size + 18] = 1
    fixed.append(("record-reserved", rechecksum(bad)))
    bad = bytearray(valid); bad[-1] ^= 1
    fixed.append(("body-crc", bytes(bad)))
    for name, replacement in (("zero-value", b"\x00"), ("unterminated", b"\x80" * 5),
                              ("ten-byte", b"\x80" * 10), ("nonminimal", b"\x81\x00"),
                              ("unlawful-positive", uleb(16777216)), ("unlawful-negative", uleb(16777215)),
                              ("lawful-max-positive-profile", uleb(16777214)),
                              ("lawful-max-negative-profile", uleb(16777213))):
        fixed.append((name, replace_value(valid, replacement)))
    bad = bytearray(valid); bad[HEADER.size + RECORD.size] |= 0xE0
    fixed.append(("position-padding", rechecksum(bad)))
    two = pack_tse1(2048, 48000, 1, (event(local, 0, 100), event(local, 0, 200)))
    second_record = HEADER.size + RECORD.unpack_from(two, HEADER.size)[9]
    for onset, name in ((110, "overlap"), (50, "order")):
        bad = bytearray(two); struct.pack_into("<I", bad, second_record + 4, onset)
        fixed.append((name, rechecksum(bad)))
    packed_two = pack_tse1(2048, 48000, 1,
        (SparseTransientEvent(0, 100, 32, 1, (0, 1), (1, 1)),))
    position_start = HEADER.size + RECORD.size
    for packed, name in ((b"\x00\x00", "duplicate-position"), (b"\x01\x00", "descending-position")):
        bad = bytearray(packed_two); bad[position_start:position_start + 2] = packed
        fixed.append((name, rechecksum(bad)))
    mutations = [(f"truncated-{length}", valid[:length]) for length in range(103 - len(fixed))] + fixed
    mutation_failures = 0
    for _, mutation in mutations:
        try:
            unpack_tse1(mutation); scalar_rejected = False
        except ValueError:
            scalar_rejected = True
        try:
            candidate.open_sparse_transients(mutation); native_rejected = False
        except Exception:
            native_rejected = True
        if not scalar_rejected or not native_rejected:
            mutation_failures += 1
    total_failures = failures + partition_failures + seek_failures + mutation_failures
    return {"schema": "resonith-r279-s19-focused-conformance-1",
        "authority_sha256": sha256_path(AUTHORITY), "synthetic_fixture_sha256": sha256_path(SYNTHETIC),
        "runner_sha256": sha256_path(Path(__file__)), "baseline_core_sha256": sha256_path(BASELINE_CORE),
        "command": "r277_s19_sparse_transient_gate.py --phase synthetic", "vectors": vectors,
        "positive_failures": failures, "callback_partitions": 4, "callback_failures": partition_failures,
        "seek_positions": 8, "seek_failures": seek_failures, "mutation_vectors": len(mutations),
        "mutation_failures": mutation_failures, "redundant_bound_proofs": {
            "maximum_support_sum": 2097152, "maximum_canonical_payload_bytes": 757288,
            "support_overflow_independently_constructible": False,
            "payload_overflow_independently_constructible": False},
        "failures": total_failures, "candidate_core_sha256": sha256_path(CANDIDATE_CORE),
        "verdict": "PASS" if total_failures == 0 else "FAIL"}
def _has_reparse(path: Path) -> bool:
    current = path.absolute()
    while current != current.parent:
        if current.exists() and getattr(current.lstat(), "st_file_attributes", 0) & 0x400:
            return True
        current = current.parent
    return False
def _fresh_run_root(path: Path) -> Path:
    if path.exists() or _has_reparse(path.parent):
        raise RuntimeError(f"R279 run root is pre-existing or reparse-backed: {path}")
    path.mkdir(parents=False, exist_ok=False)
    return path
def _retain_and_verify(path: Path, payload: bytes, decoder: NativeMain0Decoder,
                       expected_rate: int, expected_pcm: np.ndarray) -> dict[str, object]:
    if path.exists() or _has_reparse(path.parent):
        raise RuntimeError(f"R279 selected path is not fresh: {path}")
    with path.open("xb") as destination:
        destination.write(payload)
        destination.flush()
        os.fsync(destination.fileno())
    retained = path.read_bytes()
    rate, decoded = decode_sparse_transient_truth_candidate(retained, native_decoder=decoder)
    if retained != payload or rate != expected_rate or not np.array_equal(decoded, expected_pcm):
        raise RuntimeError(f"R279 retained selected stream verification failed: {path}")
    return {"path": str(path), "bytes": len(retained), "stream_sha256": sha256_path(path),
        "decoded_pcm16_sha256": pcm16_sha256(decoded)}
def _recover_incumbent(path: Path, incumbent: bytes, decoder: NativeMain0Decoder,
                       rate: int, pcm: np.ndarray, guard: ProfileGuard) -> tuple[dict[str, object], dict[str, object], dict[str, object]]:
    candidate_resources = guard.resources()
    if path.exists():
        if path.parent != path.parent.resolve() or _has_reparse(path.parent):
            raise RuntimeError("R279 refuses fallback replacement outside its fresh run root")
        path.unlink()
    recovery_wall, recovery_cpu = time.perf_counter(), time.process_time()
    retained = _retain_and_verify(path, incumbent, decoder, rate, pcm)
    try:
        recovery_rss, rss_available = _peak_rss_bytes(), True
    except SparseTransientProfileBound:
        recovery_rss, rss_available = guard.peak_memory, False
    recovery = {"wall_seconds": time.perf_counter() - recovery_wall,
        "process_cpu_seconds": time.process_time() - recovery_cpu,
        "retained_bytes": retained["bytes"], "command_peak_rss_bytes": recovery_rss,
        "rss_measurement_available": rss_available}
    return retained, candidate_resources, recovery
def run_long(authority: dict[str, object], run_id: int, run_root: Path) -> dict[str, object]:
    """Run the frozen long-first real-audio gate after manifest authorization."""
    guard = ProfileGuard(7200.0, 115200.0, 8 * (1 << 30), 16 * (1 << 20))
    candidate, baseline = NativeMain0Decoder(CANDIDATE_CORE), NativeMain0Decoder(BASELINE_CORE)
    spec = authority["extra_inputs"]["long_speech"]
    source_path, incumbent_path = Path(spec["path"]), Path(spec["incumbent_path"])
    if sha256_path(source_path) != spec["file_sha256"]:
        raise RuntimeError("long-speech source identity differs")
    rate, source = read_pcm16_channels(source_path)
    if pcm16_sha256(source) != spec["pcm16_sha256"]:
        raise RuntimeError("long-speech PCM16 identity differs")
    incumbent = incumbent_path.read_bytes()
    if len(incumbent) != spec["incumbent_bytes"] or sha256_path(incumbent_path) != spec["incumbent_sha256"]:
        raise RuntimeError("long-speech incumbent identity differs")
    baseline_decoded = baseline.decode_lapped(incumbent)
    candidate_decoded = candidate.decode_lapped(incumbent)
    if not np.array_equal(baseline_decoded.samples, candidate_decoded.samples):
        raise RuntimeError("candidate changed accepted-S12 incumbent decode")
    selected_path = run_root / f"long-{run_id}.resonith"
    try:
        guard.check("long-input-and-incumbent-decode")
        stage = time.perf_counter()
        proposals, enumeration = enumerate_transient_frontiers(source, rate, profile_check=guard.check)
        enumeration_seconds = time.perf_counter() - stage
        guard.check("frontier-enumeration")
        stage = time.perf_counter()
        priced, pricing = price_proposals(source, rate,
            spec["incumbent_settings"]["coefficients_per_frame"], proposals, candidate, guard)
        pricing_seconds = time.perf_counter() - stage
        events = select_intervals(priced, source.shape[1])
        guard.check("interval-dp")
        stage = time.perf_counter()
        result = encode_sparse_transient_truth_candidate(source, rate, incumbent, events,
            coefficients_per_frame=spec["incumbent_settings"]["coefficients_per_frame"],
            native_decoder=candidate)
        encode_seconds = time.perf_counter() - stage
        stage = time.perf_counter()
        decoded_rate, candidate_decoded_pcm = decode_sparse_transient_truth_candidate(result.candidate_payload, native_decoder=candidate)
        decode_seconds = time.perf_counter() - stage
        if decoded_rate != rate or not np.array_equal(candidate_decoded_pcm, result.candidate_reconstruction):
            raise RuntimeError("S19 candidate independent decode differs")
        quality = quality_nonregression(source, baseline_decoded.samples, candidate_decoded_pcm, rate, ("speech",))
        guard.check("quality")
        strict_byte_win = len(result.candidate_payload) < len(incumbent)
        terminal_pass = bool(events) and strict_byte_win and quality["pass"]
        final_payload = result.candidate_payload if terminal_pass else incumbent
        final_pcm = candidate_decoded_pcm if terminal_pass else baseline_decoded.samples
        selected_kind = "sparse-transient+truth" if terminal_pass else "truth-fallback-rejected"
        guard.check("selected-write-preflight", len(final_payload))
        retained = _retain_and_verify(selected_path, final_payload, candidate, rate, final_pcm)
        guard.check("selected-write-complete", len(final_payload))
    except SparseTransientProfileBound as error:
        retained, candidate_resources, recovery = _recover_incumbent(
            selected_path, incumbent, candidate, rate, baseline_decoded.samples, guard)
        return {"schema": "resonith-r279-s19-long-gate-1", "run_id": run_id,
            "verdict": "PROFILE_NEGATIVE", "profile_failure": str(error),
            "selected_kind": "exact-truth-fallback", "retained_selected": retained,
            "incumbent_sha256": spec["incumbent_sha256"],
            "candidate_resources": candidate_resources, "fallback_recovery": recovery}
    return {"schema": "resonith-r279-s19-long-gate-1", "run_id": run_id,
        "input": str(source_path), "input_pcm16_sha256": pcm16_sha256(source),
        "incumbent_bytes": len(incumbent),
        "candidate_complete_bytes": len(result.candidate_payload),
        "selected_kind": selected_kind, "selected_event_count": len(events),
        "retained_selected": retained, "strict_byte_win": strict_byte_win,
        "quality": quality, "enumeration": enumeration, "pricing": pricing,
        "timing_seconds": {"enumeration": enumeration_seconds,
            "local_pricing": pricing_seconds, "whole_stream_encode": encode_seconds,
            "independent_decode": decode_seconds},
        "resources": guard.resources(),
        "verdict": "PASS" if terminal_pass else "FAIL"}
def run_short(authority: dict[str, object], run_id: int, run_root: Path) -> dict[str, object]:
    """Run three positives and two ownership controls after long PASS."""
    candidate, baseline = NativeMain0Decoder(CANDIDATE_CORE), NativeMain0Decoder(BASELINE_CORE)
    manifest = json.loads(Path(authority["r221_baseline"]["registered_manifest_path"]).read_text(encoding="utf-8"))
    registered = {item["id"]: item for item in manifest["items"]}
    descriptors = []
    for item_id in ("ebu-claves", "ebu-side-drum", "ebu-sustained-sine", "ebu-pink-noise"):
        item = registered[item_id]
        descriptors.append((item_id, ROOT / "artifacts/corpus" / item["source"]["path"],
            ROOT / "artifacts/r221-s12-bounded-rate-direct" / item_id / "resonith/challenger.resonith",
            item["challenger"]["coefficients_per_frame"], tuple(item["categories"]), item_id in {"ebu-sustained-sine", "ebu-pink-noise"}))
    drum = authority["extra_inputs"]["patro_de_bateria"]
    descriptors.append(("patro-de-bateria", Path(drum["path"]), Path(drum["incumbent_path"]),
        drum["incumbent_settings"]["coefficients_per_frame"], ("transient", "drum"), False))
    reports = []
    for item_id, source_path, incumbent_path, coefficients, categories, control in descriptors:
        guard = ProfileGuard(1800.0, 28800.0, 8 * (1 << 30), 16 * (1 << 20))
        selected_path = run_root / f"short-{run_id}-{item_id}.resonith"
        try:
            rate, source = read_pcm16_channels(source_path)
            incumbent = incumbent_path.read_bytes()
            incumbent_decoded = baseline.decode_lapped(incumbent).samples
            if not np.array_equal(incumbent_decoded, candidate.decode_lapped(incumbent).samples):
                raise RuntimeError(f"candidate changed S12 decode for {item_id}")
            guard.check("short-input-and-incumbent-decode")
            proposals, enumeration = enumerate_transient_frontiers(source, rate, profile_check=guard.check)
            guard.check("short-frontier-enumeration")
            priced, pricing = price_proposals(source, rate, coefficients, proposals, candidate, guard)
            guard.check("short-local-pricing")
            events = select_intervals(priced, source.shape[1])
            guard.check("short-interval-dp")
            result = encode_sparse_transient_truth_candidate(source, rate, incumbent, events,
                coefficients_per_frame=coefficients, native_decoder=candidate)
            guard.check("short-whole-stream-encode")
            _, candidate_pcm = decode_sparse_transient_truth_candidate(result.candidate_payload, native_decoder=candidate)
            if not np.array_equal(candidate_pcm, result.candidate_reconstruction):
                raise RuntimeError(f"S19 candidate independent decode differs for {item_id}")
            guard.check("short-independent-decode")
            quality = quality_nonregression(source, incumbent_decoded, candidate_pcm, rate, categories)
            guard.check("short-quality")
            strict_win = len(result.candidate_payload) < len(incumbent)
            candidate_eligible = bool(events) and strict_win and quality["pass"] and not control
            final_payload = result.candidate_payload if candidate_eligible else incumbent
            final_pcm = candidate_pcm if candidate_eligible else incumbent_decoded
            mean_base = quality["baseline"]["transient"]["mean_pre_echo_error_db"]
            mean_candidate = quality["candidate"]["transient"]["mean_pre_echo_error_db"]
            improvement = None if mean_base is None or mean_candidate is None else mean_base - mean_candidate
            guard.check("short-selected-write-preflight", len(final_payload))
            retained = _retain_and_verify(selected_path, final_payload, candidate, rate, final_pcm)
            guard.check("short-selected-write-complete", len(final_payload))
            reports.append({"id": item_id, "control": control, "events": len(events),
                "incumbent_bytes": len(incumbent), "candidate_bytes": len(result.candidate_payload),
                "saving_numerator": len(incumbent) - len(result.candidate_payload),
                "saving_denominator": len(incumbent), "strict_win": strict_win,
                "quality": quality, "mean_pre_echo_improvement_db": improvement,
                "selector_exact_incumbent": result.selected_payload == incumbent,
                "final_exact_incumbent": final_payload == incumbent,
                "retained_exact_incumbent": selected_path.read_bytes() == incumbent,
                "retained_selected": retained, "resource_pass": True,
                "enumeration": enumeration, "pricing": pricing,
                "resources": guard.resources()})
        except SparseTransientProfileBound as error:
            retained, candidate_resources, recovery = _recover_incumbent(
                selected_path, incumbent, candidate, rate, incumbent_decoded, guard)
            reports.append({"id": item_id, "control": control, "profile_failure": str(error),
                "incumbent_bytes": len(incumbent), "selector_exact_incumbent": True,
                "final_exact_incumbent": True, "retained_exact_incumbent": True,
                "retained_selected": retained, "resource_pass": False,
                "candidate_resources": candidate_resources, "fallback_recovery": recovery})
            return {"schema": "resonith-r279-s19-short-gate-1", "run_id": run_id,
                "items": reports, "verdict": "PROFILE_NEGATIVE"}
    positives = [item for item in reports if not item["control"] and "saving_numerator" in item]
    savings = [Fraction(item["saving_numerator"], item["saving_denominator"]) for item in positives]
    three_percent = sum(value >= Fraction(3, 100) for value in savings)
    mean_pass = len(savings) == 3 and sum(savings, Fraction()) / 3 >= Fraction(3, 100)
    preecho_pass = sum(item["mean_pre_echo_improvement_db"] is not None and item["mean_pre_echo_improvement_db"] >= 1.0 for item in positives) >= 2
    positives_pass = len(positives) == 3 and all(item["events"] > 0 and item["strict_win"] and item["quality"]["pass"] and item["resource_pass"] for item in positives)
    controls_pass = all(item["selector_exact_incumbent"] and item["final_exact_incumbent"] and item["retained_exact_incumbent"] for item in reports if item["control"])
    verdict = "PASS" if positives_pass and three_percent >= 2 and mean_pass and preecho_pass and controls_pass else "FAIL"
    return {"schema": "resonith-r279-s19-short-gate-1", "run_id": run_id,
        "items": reports, "positives_at_least_three_percent": three_percent,
        "exact_mean_saving": str(sum(savings, Fraction()) / 3) if len(savings) == 3 else None,
        "mean_saving_pass": mean_pass, "preecho_pass": preecho_pass,
        "positives_pass": positives_pass, "controls_pass": controls_pass,
        "configured_cpu_threads": 16, "configured_backend": "cpu-only", "verdict": verdict}
def _retained_identity(record: dict[str, object]) -> tuple[object, ...]:
    return (record["bytes"], record["stream_sha256"], record["decoded_pcm16_sha256"])
def _short_identities(report: dict[str, object]) -> tuple[tuple[object, ...], ...]:
    return tuple((item["id"], *_retained_identity(item["retained_selected"])) for item in report["items"])
def complete_gate(authority: dict[str, object], run_root: Path) -> dict[str, object]:
    """Execute the only real-audio state machine authorized by R-279."""
    root = _fresh_run_root(run_root)
    stages = []
    long_1 = run_long(authority, 1, root)
    stages.append(long_1)
    if long_1["verdict"] != "PASS":
        return {"schema": "resonith-r279-s19-complete-gate-1", "stages": stages,
            "terminal_stage": "long-1", "verdict": long_1["verdict"]}
    long_2 = run_long(authority, 2, root)
    stages.append(long_2)
    long_identity = _retained_identity(long_1["retained_selected"])
    long_repeat_pass = long_2["verdict"] == "PASS" and _retained_identity(long_2["retained_selected"]) == long_identity
    if not long_repeat_pass:
        return {"schema": "resonith-r279-s19-complete-gate-1", "stages": stages,
            "long_in_process_identity_pass": False, "terminal_stage": "long-2", "verdict": "FAIL"}
    short_1 = run_short(authority, 1, root)
    stages.append(short_1)
    if short_1["verdict"] != "PASS":
        return {"schema": "resonith-r279-s19-complete-gate-1", "stages": stages,
            "long_in_process_identity_pass": True, "terminal_stage": "short-1", "verdict": short_1["verdict"]}
    short_2 = run_short(authority, 2, root)
    stages.append(short_2)
    short_repeat_pass = short_2["verdict"] == "PASS" and _short_identities(short_2) == _short_identities(short_1)
    retained_bytes = sum(item["retained_selected"]["bytes"] for stage in stages
        for item in ([stage] if "retained_selected" in stage else stage.get("items", [])))
    storage_pass = retained_bytes <= 64 * (1 << 20)
    verdict = "PASS" if short_repeat_pass and storage_pass else "FAIL"
    return {"schema": "resonith-r279-s19-complete-gate-1", "stages": stages,
        "long_in_process_identity_pass": True,
        "short_in_process_identity_pass": short_repeat_pass,
        "retained_selected_bytes": retained_bytes, "retained_storage_pass": storage_pass,
        "terminal_stage": "complete", "verdict": verdict}
def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--phase", choices=("synthetic", "complete"), required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--run-root", type=Path)
    parser.add_argument("--execution-manifest-sha256")
    arguments = parser.parse_args()
    if arguments.phase == "complete" and (not arguments.execution_manifest_sha256 or not arguments.run_root):
        parser.error("complete phase requires approved manifest SHA-256 and fresh --run-root")
    authority = validate_authority(arguments.execution_manifest_sha256)
    if not CANDIDATE_CORE.is_file():
        raise FileNotFoundError(CANDIDATE_CORE)
    if arguments.phase == "synthetic":
        report = synthetic_gate(NativeMain0Decoder(CANDIDATE_CORE))
    else:
        report = complete_gate(authority, arguments.run_root)
        report["execution_manifest_sha256"] = arguments.execution_manifest_sha256
    destination = arguments.output or (arguments.run_root / "final-receipt.json" if arguments.run_root else OUTPUT / "synthetic-receipt.json")
    if destination.exists() or _has_reparse(destination.parent):
        raise RuntimeError(f"R279 final receipt path is not fresh: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    if arguments.phase == "complete" and sum(path.stat().st_size for path in arguments.run_root.iterdir()) + len(encoded) > 64 * (1 << 20):
        report["verdict"], report["retained_storage_pass"] = "PROFILE_NEGATIVE", False
        encoded = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    with destination.open("xb") as receipt:
        receipt.write(encoded); receipt.flush(); os.fsync(receipt.fileno())
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report.get("verdict", "PASS") == "PASS" else 1
if __name__ == "__main__":
    raise SystemExit(main())
