# Resonith -40% Architecture Priority

Status: **OWNER-ACCEPTED RESEARCH PRIORITY**  
Decision: **OWNER-P40-01**  
Date: **2026-08-10**

> **TARGET, not a measured result:** make a decoded Resonith Fidelity stream no
> larger than 60% of a freshly swept maximum-effort official Opus stream at
> no-worse registered quality.

The minimum architecture gate is no-worse registered quality. The intended
product victory is stricter: statistically better blinded listening quality at
that <=60% size, with no critical objective, identity, transient, phase, or
channel regression.

This file is intentionally prominent. It is the shortest durable statement of
the current highest-priority Resonith research direction. The complete
architecture, evidence boundary, and execution gates remain in the linked
specification and project plans.

## Accepted priority

The highest-priority architecture is:

```text
MAF
+ Frozen Neural Residual
+ Acoustic DNA
+ Shared Capture Operator
+ Truth
```

The stages are deliberately typed rather than hidden inside one renderer. For
output channel `c`:

\[
\begin{aligned}
A_c &= MAFRender_c(State,Events,SourceStochastic),\\
M_c &= Capture_{\psi,c}(A)+MixtureStochastic_c,\\
N_c &= F_{\Theta}(Z_c,M_c,Q_c;\Delta),\\
Fidelity_c &= M_c+N_c+Truth_c.
\end{aligned}
\]

- `MAF State + Events` carries persistent anonymous acoustic laws and changes
  them only when the state changes.
- `Theta` is one pre-evaluation registered, immutable, resource-bounded integer
  residual model shared by many held-out files. Its exact graph, weights,
  quantizers, hash, operations, memory, and license are part of the decoder
  profile rather than hidden side data.
- `Delta_s` is paid, quantized per-track or per-source **Acoustic DNA**. It may
  adapt timbre, excitation, envelope, route, or residual statistics, but every
  adapter byte is counted.
- `Capture_psi` is a paid shared operator for recurring room, microphone,
  channel, and mastering coloration. It is not assumed to be the physically
  true room or microphone.
- `SourceStochastic` is routed through Capture; `MixtureStochastic` owns noise
  added after the shared capture stage. Both are fully paid and mutually
  exclusive with another owner for the same represented structure.
- `Z_c` is the paid learned latent. `Q_c` contains only bounded
  decoder-visible causal state: the current independently decodable page's MAF
  state, synthesized `M`, and already decoded samples/state since its reset.
  It cannot inspect future PCM or encoder-only features.
- `Truth` is the independently decoded universal fallback and the only
  authority for details that the bounded predictors cannot justify.

`F_Theta` resets at an independently decodable page or restores a complete
checkpoint. Its exact causal inputs, state transition, arithmetic, and maximum
history are part of the future profile. P40-A is different: it contains no
sample predictor and uses only a frozen probability model
`P_Phi(TruthSymbol_i | bounded decoder-visible context)` to encode the existing
Truth symbols losslessly.

The encoder may use large local AI models, CUDA search, separation, or semantic
proposals. Those systems propose anonymous candidate descriptions. Actual
packed bytes, decoded Fidelity quality, decoder work, and resource bounds make
the final decision. Cloud availability and semantic labels never become a
decoder dependency.

## What changed

Removing repeated timestamps is no longer the primary compression thesis.
Relational progress, causal order, sparse anchors, and persistent states remain
important because they let one law live for a long interval. By themselves,
however, they usually remove only metadata. The primary rate-distortion engine
is now a fixed learned residual prior conditioned by MAF, followed by paid
track adaptation, shared capture factorization, and one final Truth.

This priority does **not** claim that Resonith is literally time-free. Ordered
PCM samples, sample rate, causal order, sparse metric anchors, seek state, and
the hardware output counter remain observable interfaces.

## Two outputs that must never be confused

### Fidelity Core

`Fidelity = Capture(Render(Scene)) + Truth` targets the input microphone PCM.
It is the only output used for lossless conformance, codec admission, waveform
and perceptual fidelity, or comparison with Opus. Enabling, disabling, losing,
or corrupting an enhancement payload must not change Fidelity bytes, state,
references, checkpoints, concealment, or decoded PCM.

### Restored Master View

`RestoredMaster = TargetCapture(Render(Scene)) + MasterCorrection` is an
optional, user-switchable, separately signalled rendering hypothesis. From one
mixture, dry sources, stems, microphone response, and room response are not
generally identifiable. Without an independently acquired clean/stem/RIR
reference, this view may be judged by blinded preference or usefulness only;
it must never be described as Truth, restoration proof, or a codec win over
Opus.

## Complete objective and two ledgers

The Foundry minimizes a complete stream objective, never latent bytes alone:

\[
J=R_{container}+R_{model}+R_{DNA}+R_{laws}+R_{events}+R_{capture}
 +R_{stochastic}+R_{truth}+R_{seek}+\lambda D+\mu C_{decoder}.
\]

Every result publishes two non-interchangeable ledgers:

1. **Complete Fidelity stream bytes:** every per-file container, model ID,
   Acoustic DNA, Capture, MAF law/event, stochastic/transient, latent, Truth,
   alignment, index, checkpoint, integrity, and fallback byte.
2. **Decoder/system footprint:** exact model ROM, code and tables,
   distribution/download bytes, RAM, operations, startup, latency, energy
   where measurable, and license. Report the installed-model cost at `N=1`
   and at one predeclared deployment amortization `N`; apply the same convention
   to the Opus decoder and tables.

The finite model registry and train/validation/evaluation split freeze before
held-out evaluation. Any weight, adapter, Capture value, registry entry, or
table selected using an evaluation item is per-file payload and is fully
charged. Post-hoc registration is forbidden. Reports also charge encoder
CPU/GPU time, peak RAM/VRAM, retained storage, and every network or API cost.
Moving PCM into an adapter, model, registry, checkpoint, or cache is not
compression.

## Frozen implementation order

1. **Conditional-entropy shadow.** Preserve the accepted decoded PCM bit for
   bit. Test whether a frozen learned probability model can encode the current
   Truth symbols for fewer complete bytes. This is the fastest low-risk probe.
2. **FNR shadow.** Add one small fixed-int8 residual predictor conditioned on
   existing MAF state. It competes with the accepted direct Truth for every
   independently decodable page.
3. **Acoustic DNA ablation.** Add a tightly bounded quantized adapter and admit
   it only when adapter plus latent plus Truth is smaller or creates a better
   eligible Fidelity Pareto point.
4. **Shared Capture ablation.** Factor recurring channel/room/microphone laws
   once, with independent route and direct-Truth alternatives always present.
5. **Integrated candidate.** Run one global RDO over all paid components, then
   execute the complete registered corpus against the immediately preceding
   Resonith generation and a freshly swept official Opus frontier.
6. **Optional Restored Master.** Implement only behind the strict Core-isolation
   and independent-ground-truth gates. It cannot rescue a Fidelity loss.

No new opcode, ABI, Main profile requirement, Orkela release, or superiority
claim is admitted by this document. Each stage first runs as an isolated
research shadow and enters the normative decoder only after its independent
admission gate passes.

## Quantitative complete-stream target and kill gates

For the retained full-Mozart Opus file of 7,002,186 bytes, the historical
diagnostic target is at most 4,201,311 complete bytes. That Opus point was not
a full per-file frontier, so a current official sweep must replace it before a
real claim.

The provisional 60%-of-Opus complete-stream budget is:

| Paid component | Target share of Opus bytes |
|---|---:|
| Container, index, integrity | <= 1% |
| Persistent MAF laws, events, capture, stochastic/transient state | <= 10% |
| Frozen learned latents and entropy | <= 30% |
| Final Truth | <= 19% |
| **Complete Fidelity stream** | **<= 60%** |

These rows are a coupled **TARGET**, not additive evidence. A candidate fails
the -40% target if its complete file exceeds 60% even when one component beats
its individual budget.

Admission requires all of the following:

- actual independent Resonith and Opus decoders;
- identical source PCM and complete-file byte accounting;
- no worse registered Fidelity quality, including blinded listening before a
  public perceptual claim;
- the stronger "better quality" claim additionally requires a predeclared
  statistically significant blinded-listening win, not an objective proxy;
- declared decoder model, operations, memory, startup, latency, seek, error
  containment, and deterministic cross-platform behavior;
- long material first, followed by the complete versioned registered manifest;
- comparison against both the immediately preceding accepted Resonith
  generation and the maximum-effort official Opus Pareto frontier;
- byte-identical fallback to the incumbent direct-Truth stream and decoded PCM
  for every rejected or unsupported candidate.

The first research profile is deliberately small and frozen before held-out
evaluation: one fixed graph, int8
weights and activations, a normative model ID and SHA-256, no downloadable code
or cloud inference, <= 4 MiB model ROM (**TARGET <= 2 MiB**), <= 16 MiB working
memory, and <= 4 GMAC/s/channel initially (**TARGET 1-2 GMAC/s/channel**). The
profile is rejected or reduced if it cannot achieve bounded deterministic
AVX2, NEON, and portable scalar decoding.

## Evidence boundary

Published neural-codec results show that large gains exist in some operating
regions, but they do not prove this architecture or the -40% target:

- [SoundStream](https://research.google/pubs/soundstream-an-end-to-end-neural-audio-codec/)
  demonstrates a streaming
  learned audio codec and low-bitrate subjective gains in its test domain.
- [EnCodec](https://arxiv.org/abs/2210.13438) demonstrates learned latent
  coding and a learned entropy model; its reported latent reduction does not
  translate automatically into the same complete-file gain against Opus.
- [Descript Audio Codec](https://arxiv.org/abs/2306.06546) demonstrates a
  high-fidelity general learned codec, with a substantially larger decoder
  design space than the bounded Resonith target.
- [DDSP](https://arxiv.org/abs/2001.04643) supports combining learned analysis
  with explicit signal generators.
- [Universal Sound Separation](https://research.google/pubs/universal-sound-separation/)
  demonstrates open-domain separation as a proposer prior; it does not
  establish unique physical-source recovery.
- [MixIT](https://research.google/pubs/unsupervised-sound-separation-using-mixture-invariant-training/)
  is prior art for learning mixture-only separation proposals without isolated
  source references.
- [SD-Codec](https://arxiv.org/abs/2409.11228) is a 2024 research preprint on
  coupling source decomposition and neural coding.

Consequently, `-40%`, every component percentage, and every schedule remain
targets until a retained machine report and listening gate prove them.

## Canonical links

- [MAF architecture](docs/01_MAF_ARCHITECTURE.md)
- [Encoder compiler](docs/02_ENCODER_COMPILER.md)
- [Risks and kill gates](docs/04_RISKS_AND_KILL_GATES.md)
- [Decision log](docs/06_DECISION_LOG.md)
- [Whole-track Foundry](docs/22_PER_TRACK_CAUSAL_FOUNDRY.md)
- [Resonith-0 draft](spec/Resonith-0.md)
