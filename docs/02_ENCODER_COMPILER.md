# Encoder compiler Resonith

Status: pipeline - **ACCEPTED**; numerical parameters - **TARGET**.

## 1. Encoder understands music, decoder performs physics

Encoder MAY to use:

- pitch/onset/tempo/score transcription;
- source separation and emitter tracking;
- instrument, speaker and room recognition;
- long-context music/audio foundation model;
- global motif retrieval;
- differentiable analysis-by-synthesis;
- exhaustive beam/graph search.

The result of the analysis is not transmitted as mandatory semantics. Encoder
compiles hypotheses into `TIMBRE_BASIS`, atoms, parameter tracks and Innovation and
checks them with the same bit-exact decoder that the listener will receive.

## 2. Not a classifier switch, but a competition of candidates

Router offers top-K views for each source/time-frequency
region. Candidates MAY overlap and stack. Final function:

\[
\begin{aligned}
J={}&R_{\mathrm{total}}
+ \lambda D_{\mathrm{truth}}
+ \alpha D_{\mathrm{perceptual}}\\
&+\mu C_{\mathrm{decode}}
+ \nu M_{\mathrm{state}}
+ \rho L_{\mathrm{latency}}
+ \kappa P_{\mathrm{loss}}
+ \eta S_{\mathrm{switch}}.
\end{aligned}
\]

`R_total` includes basis, adapters, events, indexes, checkpoints, entropy
headers and FEC. Proxy is allowed only for shortlist; final RDO counts
actual bitstream.

An incorrect semantic hypothesis is safe: if the “violin” basis is not
paid off, exact RDO chooses lifting residual.

## 3. Analysis-by-synthesis pipeline

1. Normalize channel layout and sample timeline without losing the source.
2. Find onsets, periodic tracks, residual noise and long decay.
3. Construct source hypotheses without requiring perfect separation.
4. Find reusable timbre/excitation/room bases.
5. For each Basis, compare raw/lifting and CIBS latent+correction.
6. Offer atom tracks with absolute phase.
7. Offer transient and stochastic predictors.
8. Synthesize the candidate bit-exact Core decoder.
9. Code the remainder Innovation.
10. Perform full RDO and temporal dynamic programming.
11. Place checkpoints and packet-loss boundaries.

A source separation error is not a decoder error: it simply raises
Innovation and can make decomposition unprofitable.

## 4. Encoder profiles

### Live

- causal or small lookahead;
- bounded top-K;
- Realtime profile;
- low-delay lifting fallback;
- packet-loss-aware RDO.

### Studio

- full track/product;
- bidirectional analysis;
- global timbre and motif dictionary;
- accurate phase tracking through pauses and re-entry;
- beam search by sections.

### Foundry

- multi-hour/multi-day budget;
- ensemble neural teachers;
- global source/score/room hypothesis;
- Pareto search and distillation in Consumer/Studio router;
- the same bitstream and decoder.

## 5. Consumer practicality

**TARGET:** the first encoder must be run on a regular PC without required
cloud services. The main working set is tiled by source hypotheses, frequency
bands and temporary sections; long-term bases are unloaded into RAM.

Audio is significantly lighter in size than video. GPU is useful for neural analysis
and batched RDO, but the Core prototype must have a CPU path. Productivity
will be measured separately for Live, Studio and Foundry; before implementation numerical
speeds are not declared as a fact.

## 6. How to avoid architectural jerks

The semantic spine is frozen:

```text
continuous timeline
immutable reusable basis
fixed update-time CIBS
absolute parameter tracks
RESET / SET / END
small integer DSP ISA
objective Innovation fallback
optional non-reference Perceptual Detail
```

New encoder models, quantizers and basis synthesizers are only allowed if
they are compiled into this spine. A new opcode is added only after:

1. oracle ablation;
2. net gain after full overhead;
3. decoder complexity audit;
4. conformance and corruption analysis;
5. evidence that the existing ISA does not express the mechanism intelligently.

## 7. Teacher–student moat

Foundry saves not only the winner, but also the Pareto-set:

- rejected basis families;
- atom lifetime and update decisions;
- bit value basis/reuse/innovation;
- phase/pitch tracking alternatives;
- packet and checkpoint decisions;
- uncertainty and reasons for fallback.

The compact router learns to offer top-K. Exact RDO retains the latest
word. The benefit is transferred to encoder/data, not to the private decoder.

## 8. Optional AI semantic arbitration

Cloud analysis is a routed proposal service, not an ensemble vote and not a
codec dependency.

1. A selected AI arbiter analyzes a bounded audio proxy or local feature
   summary and returns timestamped source regions, capabilities required, and
   confidence.
2. A deterministic local policy gate removes tasks without explicit upload
   permission and enforces provider, byte, cost, duration, and privacy limits.
3. The capability router sends each region only to the best enabled
   specialist.
4. Provider results are normalized to timestamp/source IDs and added to the
   local top-K candidate pool.
5. The native analyzer measures the original PCM, and the exact decoder-in-loop
   RDO either admits or rejects every resulting MAF representation.

The initial provider roles are:

| Adapter | Assigned work |
|---|---|
| OpenAI or Gemini | User-selectable global analyst and AI arbiter: source types, musical sections, motifs, causal structure, and top-K MAF hypotheses |
| ElevenLabs | Speech regions, speaker identity and lifetime, word/phoneme timing, voiced/unvoiced proposals, and optional voice-isolation masks |
| Azure | Long-form and domain speech, custom vocabulary, diarization, speaker roles, segmentation, and enterprise metadata |

`Gemini`, `OpenAI`, and `Auto` are the global-analyst choices. `Gemini` is the
active research default. OpenAI remains disabled until explicitly selected,
even when credentials exist. `Auto` selects by declared capability and policy
only after the user enables automatic selection; it MUST NOT send the same
audio to both merely to compare answers. ElevenLabs and Azure remain
independently enabled specialists.

Every adapter starts disabled until credentials and per-provider data
permission exist. Credentials remain in the operating-system credential store.
The provider interface accepts structured, time-bounded proposals only; no
provider output can define Truth, enter the decoder, or make offline encoding
unavailable.

## 9. OWNER-P40-01 frozen-neural Foundry lane

The highest-priority research lane adds four competing, fully paid candidates
to the existing Foundry rather than replacing its direct-Truth incumbent:

1. a frozen learned entropy model over incumbent Truth symbols with bit-exact
   decoded PCM;
2. one registered bounded int8 residual graph that consumes a paid latent,
   synthesized MAF/Capture signal, and bounded decoder-visible causal state;
3. a quantized per-track or per-component Acoustic DNA adapter;
4. a shared Capture operator for recurring channel, room, microphone, and
   mastering response.

The first shadow freezes observations, train/evaluation split, tokenization,
model family, arithmetic, and complete byte ledger before fitting. The second
freezes graph topology, weights, quantizers, rounding, saturation, model ID and
hash, operation bound, working memory, page independence, checkpoints, parser,
and independent decoder before real-audio admission.

The conditional-entropy shadow contains no waveform predictor. It models the
incumbent Truth-symbol probability from bounded decoder-visible context and
must preserve the incumbent decoded PCM bit for bit. The later residual graph
has an exact page reset or complete checkpoint, cannot inspect future PCM or
encoder-only features, and publishes its maximum causal history.

For every candidate, Foundry minimizes:

```text
container + registered model + Acoustic DNA + MAF laws/events
+ Capture + stochastic/transient state + learned latent
+ final Truth + seek/index/integrity + distortion + decoder cost
```

Model and adapter fitting may use CUDA and unshipped Python orchestration. The
released decoder uses only the frozen finite integer graph and preserves a
byte-identical incumbent direct-Truth fallback. A cloud or semantic proposer
cannot supply model
weights, change decoding, or become necessary for encoding.

Fidelity and enhancement are optimized separately. Only microphone-domain
Fidelity may satisfy the codec/Opus objective. A Restored Master proposal has
its own bytes, model, compute, memory, delay, provenance, reference, and
listening report and cannot compensate for a Fidelity loss.

Evaluation publishes both complete Fidelity stream bytes and decoder/system
footprint. The finite model registry and train/validation/evaluation split are
frozen before held-out inputs; any model value chosen with an evaluation item
is per-file payload. Post-hoc registration is forbidden.
