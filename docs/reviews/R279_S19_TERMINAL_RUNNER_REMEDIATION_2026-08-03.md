# R-279 S19 Terminal Runner Remediation

Date: 2026-08-03

Status: **INDEPENDENT PRE-CODE GO FOR REDUCED RUNNER-ONLY SCOPE**

## Problem and frozen objective

The R-278 sparse-transient codec and persistent callback session passed focused
conformance, but the independently sealed evidence runner cannot authorize real
audio. Its aggregate verdicts can omit already-computed failures, execution
order is not enforced by receipts, resource fallback is incompletely
transactional, and runtime manifest/toolchain closure is not fail-closed.

R-279 changes evidence control only. It MUST NOT change `TSE1` syntax, transient
detection, proposal enumeration, interval selection, Truth encoding, decoded
samples, quality thresholds, or the S12 incumbent.

## Alternatives and falsification

1. **Run audio despite the defects — rejected.** A PASS could be issued after a
   callback, seek, mutation, positive-quality, ordering, or resource failure.
2. **Discard S19 — rejected.** Native and Python conformance plus the persistent
   callback contract pass; the blocking defects are isolated to the runner.
3. **Add another broad test framework — rejected.** R-211 requires the smallest
   public-observable closure, not a new meta-gate.
4. **One bounded runner remediation — selected.** One existing runner performs
   the complete ordered transaction and remains within its 900-line cap.

## Required correction

- derive the synthetic verdict from the complete failure total;
- require positive short-item quality and event eligibility in aggregate
  admission;
- replace independently callable real phases with one in-process
  `long-1 -> long-2 -> short-1 -> short-2` state machine;
- require identical selected stream and decoded-PCM identities between repeats;
- perform stdlib-only manifest, source, line-cap, binary and tool identity
  closure before importing NumPy, project modules, or either decoder DLL;
- type-check phase wall/CPU and command-lifetime process RSS plus retained
  working storage; report the sixteen-thread and CPU-only settings only as
  configuration declarations;
- perform a final short-item resource check and atomically publish the exact
  incumbent on profile failure;
- retain only the selected short stream, avoiding an unreported duplicate
  candidate file.

Frozen profiles are 7,200 wall seconds and 115,200 process-CPU seconds for each
long pass, 1,800 wall seconds and 28,800 process-CPU seconds for each short
item, one command-lifetime 8 GiB process peak-RSS ceiling, 16 MiB retained
output per item, and 64 MiB for the complete command. CPU limits permit the
already frozen sixteen-thread configuration; this generation configures no GPU
backend but makes no GPU-utilization or observed-thread-high-water claim.

The command owns one fresh non-reparse run root and refuses every pre-existing
selected/report path. Every selected stream is reopened, hashed, independently
decoded, and identified from retained bytes. A profile hit stops candidate
sequencing; exact-incumbent recovery is measured separately and may be claimed
only after the retained fallback reopens, hashes, and decodes correctly. Only
the final report is a receipt. Repeats establish in-process identity, not
independent-process reproducibility.

## Kill and verification gates

Any codec/search/quality change, line-budget breach, untyped resource failure,
fallback verification failure, state-order bypass, identity mismatch, or
focused regression is terminal NO-GO for R-279. Final PASS requires both long
passes and their retained stream/PCM identity, both short passes and ordered
five-item retained stream/PCM identity, events plus strict saving plus frozen
quality/resource PASS for every counted positive, and exact incumbent bytes for
both controls. Verification is limited to manifest closure, the existing
native/Python/synthetic checks, and one targeted state-machine test. Real audio
remains blocked until the independent auditor approves the final exact hash
set.
