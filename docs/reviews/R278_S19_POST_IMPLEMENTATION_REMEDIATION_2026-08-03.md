# R-278 S19 Post-Implementation Remediation

Date: 2026-08-03

Status: **SEALED CANDIDATE; REAL AUDIO BLOCKED PENDING INDEPENDENT GO**

## Scope

This document resolves the independent NO-GO findings against the first R-277
implementation snapshot. It does not admit S19, change the S12 default, or
authorize real-audio execution. The new execution manifest is
`experiments/fixtures/r277_s19_execution_manifest_v1.json`, SHA-256
`bb2d5e32fcdb1fa94fbab440d44c7a681f79e0b5591b480221a99a9bfb2851e6`.

## Resolved findings

1. **Persistent callback state.** `TSE1` is parsed and expanded once into a
   caller-owned immutable PCM16 bank and compact index. `session_open` validates
   consecutive bank offsets, canonical channel/onset ordering, stream bounds
   and non-overlap and precomputes channel spans. `session_mix` performs no
   parse, inverse transform, allocation, bank copy, index copy, or full-event
   scan. It binary-searches each non-empty channel span and adds only
   intersecting samples. Partition tests reuse one session.
2. **Complete focused vectors.** The sealed receipt covers 1,027 declared
   vectors, 103 truncated/malformed/profile-invalid inputs, all four callback
   partitions and all eight seek positions. Scalar and native paths agree and
   every failure is transactional.
3. **Authority closure.** Before real execution, the runner validates the
   frozen authority hash, baseline source blobs, immutable baseline Core,
   R-221 aggregate and registered manifest, all 19 source PCM identities, all
   19 receipts and retained files, long speech and retained drum authorities,
   runtime binaries, every allowlisted implementation hash and all candidate
   binaries. Real phases require the independently approved execution-manifest
   hash on the command line.
4. **Quality rejection.** The gate compares the frozen R-216 axes, reliable-bin
   counts, per-channel and interchannel circular coherence, transient axes and
   speech axes. A byte-smaller candidate that fails any guard is not emitted as
   the selected stream; the output is the exact incumbent bytes.
5. **Long and short admission.** The long-first gate has exact byte, event,
   quality and resource predicates. The short gate contains the three positive
   inputs and two ownership controls, exact rational 3-percent calculations,
   two-positive pre-echo improvement and exact-incumbent control selection.
6. **Resource failure.** Peak RSS and wall time are checked during peak
   enumeration and local pricing, the thread limit is fixed before NumPy loads,
   GPU use is false, no search scratch is written to disk, and a typed profile
   failure emits an exact-incumbent file and receipt. Two independently named
   runs are required before any deterministic claim.

## Redundant-bound proofs

Two requested synthetic vectors are mathematically impossible while all other
grammar bounds remain canonical:

- support sum cannot exceed `4,096 * 512 = 2,097,152` samples;
- with at most 4,096 event headers and 131,072 coefficients, a conservative
  payload maximum is
  `40 + 4,096*20 + 151,040 + 4*131,072 = 757,288` bytes, below 2 MiB.

They are therefore not silently omitted. The receipt publishes both proofs and
tests early rejection of noncanonical header declarations for 4,097 events,
131,073 coefficients, 2,097,153 support samples and 2,097,153 payload bytes.

## Focused evidence

- native conformance: 1/1 PASS;
- Python/native focused suite: 5/5 PASS;
- sealed synthetic receipt: 1,027 vectors, 103 mutations, four callback
  partitions, eight seeks, zero failures;
- immutable S12 Core remains
  `f22e3e002f15c811a250446fa08e586805d0cd7b88a8f362ad96e42af85326ba`;
- candidate Core is
  `2209e76bf2cfe0caea4cc475acf5a86abda0fac3d9ac4409e3733fe052e033fe`;
- the implementation uses 2,851 of 3,920 authorized added/changed lines and
  every per-file cap remains satisfied.

## Remaining gate

The same independent auditor must re-check the sealed hashes and issue an
explicit execution GO. Only then may long-speech run 1 execute. Run 2 follows
only after a terminal run-1 result; short runs follow only after two identical
long PASS streams and PCM. S20 and maximum-effort Opus remain blocked until an
S19 generation is actually admitted.
