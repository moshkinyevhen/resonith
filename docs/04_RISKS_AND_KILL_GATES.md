# Risks and kill-gates Resonith

Status: criteria - **ACCEPTED**; thresholds - **TARGET**.

## 1. Main ways to fail

1. Basis metadata eats up the savings of waveform.
2. The real timbre changes faster than the persistent basis suggests.
3. Source separation creates a remainder of almost the original complexity.
4. Sinusoidal tracks give phasiness/warble.
5. Stochastic predictor changes the recognizable texture.
6. Resonator state complicates seek and packet-loss recovery.
7. Dense polyphony exceeds bounded atom count.
8. Basis switching is audible.
9. Decoder turns out to be larger and heavier than Opus/xHE-AAC without sufficient gain.
10. Learned Perceptual layer is mistaken for objective fidelity.

## 2. Falsification sequence

### Gate A - periodic oracle

Compare:

```text
universal integer lifting residual
vs
TIMBRE_BASIS + absolute PHASE_TRACK + remaining lifting residual
```

If on isolated pitched material the net rate does not decrease by at least 20% when
equal to objective error, coherent hypothesis is frozen.

### Gate B — broad classical

Add multiple bases and Studio global tracking. If matched-MUSHRA gain
below 15% on broad classical after full overhead, do not build musical VM.

### Gate C — transient/stochastic ablation

Each family must give:

- at least 3% broad net gain, or
- minimum 10% on a predetermined significant class,

in the absence of a statistically significant artifact penalty.

### Gate D - small decoder

Main decoder must have bounded state, bounded atoms/sample and predictable
integer DSP workload. If the worst-case profile cannot be implemented on mobile
CPU/DSP without neural accelerator, complexity is reduced to the next gate.

### Gate E - revolution

Continue the standard proposal as frontier codec only if:

- at least 35% bitrate reduction on broad music/classical against the strongest
  applicable anchor when matched MUSHRA;
- competitive result on speech/general audio;
- absence of systematic phase, timbre and transient degradation;
- independent decoder and conformance vectors.

## 3. Metrics that cannot be masked

The report must show:

- share basis/event/innovation/checkpoint/FEC bits;
- active atoms per sample P50/P95/P99/max;
- MAC/sample and state bytes;
- random access cost;
- packet loss propagation;
- algorithmic delay;
- objective and subjective quality;
- each anchor separately;
- failed clips and worst decile, not only mean.

## 4. Rule of simplicity

A new mechanism is not included in Main if it:

- requires a separate entropy coder;
- creates a new incompatible state machine;
- does not compile into the existing acoustic ISA;
- gives only cosmetic gain;
- does not have a universal Innovation fallback;- worsens deterministic random access.

A bad idea is closed rather than saved by additional modes.

## 5. Resource-profile verdicts

One memory, time, GPU, or implementation-size ceiling MUST NOT serve as a
universal verdict on a codec hypothesis.

- Decoder bounds are normative and remain strict, small, deterministic, and
  suitable for the declared profile/level.
- Consumer-encoder bounds are product-tier admission requirements.
- Foundry-encoder bounds may be materially larger, but remain explicit,
  reproducible, fail-closed, and charged in the complete report.

Crossing a resource ceiling before a decodable candidate exists rejects only
that execution profile. A harness failure before codec execution supplies no
algorithm evidence. A hypothesis is closed as algorithm-negative on rate or
quality only after an actual decoded candidate loses its frozen complete-byte
or quality predicate. Correctness, conformance, security, portability,
decoder-work, random-access, clipping, and failure-behavior gates remain
independent reasons for admission rejection and are never weakened by this
resource taxonomy.

A failed transaction is never rerun with a retroactively raised ceiling or a
disclosed seed. Recovery requires a new audited generation. It may optimize
memory layout, stream or batch the same complete search, or use a separately
declared Foundry tier, but MUST NOT silently prune candidates or weaken decoder
bounds. The R-276 recovery map applies this rule to S11-S17.

## 6. OWNER-P40-01 frozen-neural causal-capture gates

The owner-accepted research priority is
`MAF + Frozen Neural Residual + Acoustic DNA + Shared Capture Operator + Truth`.
Its -40% objective is a **TARGET**, not evidence.

### Gate P40-A - conditional entropy without sample change

The first shadow MUST preserve decoded Fidelity PCM bit for bit and charge the
complete probability model, tables, headers, alignment, index, integrity, and
fallback bytes. It runs full Mozart and long speech first, then the complete
registered manifest against the incumbent and the current official Opus
frontier. A negative result rejects entropy-only coding as the primary route;
it does not prove that a different residual predictor has no value.

P40-A is a probability model over incumbent Truth symbols only. It contains no
waveform predictor and cannot inspect future PCM or encoder-only features.

### Gate P40-B - bounded frozen residual model

Before real audio, freeze one finite int8 graph, weights, quantizers,
arithmetic, model ID/hash, model-distribution contract, operation count,
memory, startup, latency, page/checkpoint behavior, corruption containment,
and independent portable decoder. Arbitrary graphs, downloaded code, floating
normative behavior, cloud inference, and semantic decoder inputs are
forbidden. Rejected candidates retain the incumbent direct-Truth stream and
decoded PCM byte for byte through its independent decoder.

The graph consumes only a paid latent, the synthesized MAF/Capture signal, and
bounded decoder-visible causal state since the page reset or restored complete
checkpoint. Its maximum history and reset law are frozen before real audio.

### Gate P40-C - paid Acoustic DNA and Shared Capture

Adapter and Capture payloads compete as separate ablations. Each report charges
all adapter/model/capture bytes, state, checkpoints, decoder work, and retained
storage. A latent source, room, microphone, or mastering factor is a compression
variable, not a physically identified cause. It loses when the packed complete
description or eligible Fidelity Pareto point does not improve.

Every report separates complete Fidelity stream bytes from decoder/system
footprint. The latter includes model ROM, code/tables, distribution, RAM,
operations, startup, latency, energy where measurable, and license at `N=1`
and one predeclared deployment amortization, under the same convention for
Opus. The finite registry and data split freeze before held-out evaluation;
anything selected using an evaluation item is per-file payload. Post-hoc
registration is forbidden.

### Gate P40-D - Fidelity isolation

Only Fidelity Core targets the input microphone PCM and may satisfy lossless,
waveform, codec, or Opus gates. Enabling, disabling, omitting, rejecting, or
corrupting any Restored Master payload MUST leave Core bytes, state, entropy,
references, checkpoints, concealment, and decoded PCM identical. Enhancement
bytes, model, compute, memory, delay, energy, API/network cost, and provenance
are reported separately.

An objective restoration claim requires an independently acquired clean,
stem, microphone, calibration, or room-response target. Without it, only
blinded preference or usefulness may be reported. Enhancement quality cannot
offset a Fidelity regression.

### Gate P40-E - the -40% claim

The architecture reaches its stated goal only when:

```text
complete Resonith Fidelity bytes <= 0.60 * complete Opus frontier bytes
```

with no worse registered Fidelity quality through actual independent decoders,
including blinded listening before a public perceptual claim. It must also
beat or preserve the immediately preceding accepted Resonith generation,
remain within the declared decoder profile, and pass portability, seek,
corruption, deterministic-hash, and complete-corpus gates. No aggregate mean
may hide a critical input regression.

This no-worse-quality condition is the minimum architecture admission gate.
The intended product claim of both -40% and better quality additionally
requires a predeclared statistically significant blinded-listening win and no
critical objective, identity, phase, transient, or channel regression.
