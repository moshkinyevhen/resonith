# OWNER-P40-01 Frozen-Neural Causal-Capture Priority Preflight

Date: 2026-08-10
Status: **SECOND INDEPENDENT AUDIT NO-GO; CORRECTED CANDIDATE RE-AUDIT REQUIRED**

## Decision under review

The owner has selected the following as the highest-priority Resonith research
architecture:

```text
MAF + Frozen Neural Residual + Acoustic DNA + Shared Capture Operator + Truth
```

Persistent relational laws remain a lifetime mechanism. Removal of regular
per-object timestamps is not the primary -40% rate-distortion engine.

The candidate stages are typed as `A = MAFRender(State, Events,
SourceStochastic)`, `M = Capture(A) + MixtureStochastic`,
`N = F_Theta(Z, M, Q; Delta)`, and `Fidelity = M + N + Truth`. `Z` is paid and
`Q` is bounded to decoder-visible causal/page state. P40-A is instead a
probability model over incumbent Truth symbols and contains no sample
predictor.

## Alternatives considered

1. **No change.** Continue the stable 63-step plan from S19.
2. **Timestamp/Law-State first.** Repack persistent laws and sparse anchors
   without changing the predictor.
3. **Unrestricted neural codec.** Ship a large end-to-end or downloadable
   generative model.
4. **Frozen-neural causal hybrid.** Keep persistent MAF, add one registered
   bounded integer residual prior, pay for per-track adaptation and capture,
   and retain final Truth.

Option 4 is selected for research. Option 1 remains the fallback. Option 2 is
retained inside MAF but is insufficient as the primary objective: existing
evidence shows that metadata reserialization cannot rescue a predictor whose
final Truth is already larger than the direct incumbent. Option 3 is rejected
for the Core because it makes model distribution, deterministic portability,
resource bounds, and faithful unknown-sound reconstruction unacceptable.

## Independent challenge findings and candidate remediations

The first independent final review returned NO-GO for the unfrozen package and
no authority for a new opcode, Main profile, version, release, Orkela change,
or -40% claim. The remediated package then received one narrow local-commit GO,
but a second independent reviewer found a stale top-level S19 instruction and
retained pending-audit wording. This corrected candidate requires exact
re-audit before its corrective commit. The findings are:

1. **Conflict with CIBS.** Current Main-0 prohibits per-sample neural
   inference. FNR is therefore an isolated research shadow. Existing Main-0
   and CIBS remain unchanged until an admission gate explicitly supersedes the
   relevant clauses.
2. **Fidelity versus enhancement.** Only microphone-domain Fidelity Core may
   satisfy codec and Opus gates. Restored Master is discardable,
   user-switchable, separately charged, and never feeds Core state.
3. **Non-identifiability.** Anonymous emitters, Acoustic DNA, room, microphone,
   and clean sources are latent compression variables unless independently
   observed. No physical-source or restoration claim follows from a shorter
   factorization.
4. **Complete cost.** Model ROM/distribution, adapters, events, capture,
   latents, Truth, container, checkpoints, compute, memory, delay, energy, and
   external service cost are charged and reported.
5. **Time wording.** The architecture removes repeated regular updates where a
   persistent state suffices. It does not remove ordered samples, sample rate,
   causal order, sparse anchors, seek state, or the output counter.
6. **System cost.** Complete Fidelity stream bytes and decoder/system footprint
   are separate mandatory ledgers. Registry and data splits freeze before
   held-out evaluation, post-hoc registration is forbidden, and anything
   selected using an evaluation item is per-file payload.
7. **Canonical state.** The candidate is rebased on synchronized S19 checkpoint
   commit `24e61650c3f46168614e69c045c6ee031644369a`. R-278, R-279, and R-280 are
   retained in the decision log, master plan, and current checkpoint. S19 is
   owner-suspended at the implemented R-280 post-code state rather than
   relabelled, erased, or treated as complete.

## First implementation authority

Only two bounded shadows are eligible before any syntax proposal:

### P40-A - conditional-entropy shadow

- consume the accepted incumbent's deterministic Truth-symbol stream;
- contain no sample predictor and use no future PCM or encoder-only feature;
- freeze one finite probability-model family and all train/evaluation splits;
- preserve decoded PCM bit for bit;
- count model/table bytes and complete container bytes;
- run full Mozart and long speech first, then the complete registered manifest;
- publish comparison with the incumbent and the freshly swept official Opus
  frontier before P40-B begins.

The shadow is useful only if it creates a retained complete-byte Pareto point.
A negative result kills entropy-only coding as the primary route, not FNR.

### P40-B - frozen neural residual shadow

- one fixed int8 graph consuming only a paid latent, synthesized MAF/Capture
  signal, and bounded decoder-visible causal state since a page reset or
  complete checkpoint;
- finite registered model identity and SHA-256;
- no arbitrary graph, downloadable code, cloud inference, or semantic label;
- independent portable decoder and byte-identical incumbent direct-Truth
  fallback;
- per-page RDO against the accepted incumbent;
- full resource, latency, seek, corruption, and cross-toolchain accounting.

P40-B may start only after P40-A has a complete report. It is an algorithm
generation and therefore receives the complete registered comparison before
Acoustic DNA or Shared Capture changes the model.

## Admission and stopping rules

- The -40% stream condition is `complete Fidelity stream bytes <= 0.60 *
  complete Opus stream bytes` at the selected frontier point with no worse
  registered Fidelity quality. Decoder/system footprint is a separate
  mandatory symmetric ledger.
- A better enhancement output cannot compensate for a Fidelity regression.
- Adapter/capture/model bytes are never amortized outside the file unless the
  exact immutable decoder model was in the finite registry frozen before
  held-out evaluation. The system footprint is still reported at `N=1` and at
  one predeclared deployment amortization under the same convention as Opus.
- Any model, adapter, Capture value, registry entry, or table selected using an
  evaluation item is per-file payload. Post-hoc registration is forbidden.
- Any resource or implementation-profile failure is reported without
  relabelling it as an information-theoretic rejection; any decoded
  byte/quality loss is an algorithm-negative result for that frozen candidate.
- One bounded missing-axis refinement is permitted for a one-axis Pareto win.
  Complexity is not accumulated to rescue a candidate that misses its frozen
  full objective.
- A public superiority claim requires the complete corpus, actual decoders,
  maximum-effort official Opus frontier, and blinded listening.

## Scope conclusion

**PROPOSED GO, NOT YET EFFECTIVE:** document the owner priority and implement
P40-A as the next isolated research shadow after a code-specific frozen
preflight.
**PROPOSED CONDITIONAL GO, NOT YET EFFECTIVE:** P40-B after P40-A reporting and
a separate exact graph, arithmetic, model, packer, decoder, and resource
preflight.
**CURRENT NO-GO:** corrective commit, normative syntax, decoder-profile change,
release, Orkela update, or performance claim until the exact corrected
candidate receives independent binary GO. The already published research
candidate commit is historical evidence and is not a canonical merge.
