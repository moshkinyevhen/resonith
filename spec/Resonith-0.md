# Resonith-0 Bitstream and Decoding Process

Version: 0.0.9
Status: **NORMATIVE-DRAFT**
Architecture: **MAF - Memory-oriented Acoustic Field**

Canonical standalone filename extension: `.resonith`.

This document defines the semantic spine. Binary packing, entropy tables,
fixed-point precisions and profile limits will be frozen after oracle and
conformance experiments.

## 1. Conformance language

The key words MUST, MUST NOT, SHOULD, SHOULD NOT, and MAY are to be
interpreted as described by RFC 2119 and RFC 8174.

## 2. Scope

Resonith-0 defines a self-contained deterministic audio bitstream and a
resource-bounded integer decoding process.

The stable public filename extension is `.resonith`. Transport-development
suffixes such as `.lps5` identify experimental packing revisions and are not
part of the final user-facing naming contract.

Resonith-0:

- MUST be decodable without a video stream;
- MUST have a universal objective Innovation fallback;
- MUST support CIBS-0 cached integer Basis synthesis;
- MUST support simultaneous mixing of different Basis families;
- MUST NOT require a semantic classifier or per-sample neural inference;
- MUST separate Truth Core from Optional Perceptual Detail;
- MUST allow the Lossless profile to reconstruct exact PCM.

### 2.1 Encoder resource tiers

Encoder resource tiers are not carried as executable code and do not change
standalone decoding semantics. An implementation MAY expose Realtime,
Consumer, Studio, or Foundry search tiers, but every tier MUST declare finite
CPU, GPU, memory, time, and retained-storage bounds before encoding. Search-tier
failure MUST NOT create a non-conforming stream or weaken the stream-declared
decoder profile/level.

Decoder profile/level bounds remain normative and independent of the resources
used to discover a valid stream. A Foundry encoder MAY use materially greater
resources than a consumer encoder, while the resulting stream MUST still pass
the same declared decoder limits. Research evidence MUST distinguish an
algorithm-negative decoded result from an encoder-profile resource failure.
This distinction does not relax correctness, conformance, security,
portability, decoder-work, random-access, clipping, or failure-containment
requirements.

## 3. Canonical signal

\[
\hat x[n]=
Mix\left(
\sum_{i\in Active(n)}
RenderAtom_i(n)
\right)
+ Innovation[n].
\]

Optional Perceptual Detail is applied only after the Core output is generated
and is not included in \(\hat x[n]\) for objective/lossless conformance.

## 4. Timeline

1. A stream MUST define a rational sample timebase and output sample rate.
2. An event timestamp MUST be an exact integer sample index in that timebase.
3. Every Atom parameter law MUST have an absolute origin.
4. A decoder MUST NOT render an Atom by recursively referencing the previous
   output block.
5. Transport packet boundary MUST NOT terminate atom implicitly.
6. Render block size is an implementation choice and MUST NOT change the output.

### 4.1 Resonith Section Container 1 (`RSC1`)

`RSC1` is the executable Main-0 container candidate. It replaces the
experimental JSON/zlib `MAF0` wrapper. All multi-byte integers are
little-endian.

The fixed 32-byte header contains, in order:

- magic `RSC1`;
- `u8 version_major = 1`, `u8 version_minor = 0`;
- `u8 profile`, `u8 level`;
- `u32 flags`, which is zero in Main-0;
- `u32 timebase_hz`;
- `u32 section_count`;
- `u32 directory_record_bytes = 80`;
- `u32 directory_bytes = section_count * 80`;
- IEEE `u32 directory_crc32` over the directory bytes.

The directory immediately follows the header. Its records are sorted strictly
by the tuple `(type[4], instance_id)` and duplicate keys are prohibited. Each
fixed 80-byte record contains:

- four uppercase ASCII letter/digit bytes `type`;
- `u16 schema_version`, which is non-zero;
- `u16 flags`, where bit zero marks a critical section;
- `u32 instance_id`;
- `u64 start_tick`;
- `u64 payload_offset`;
- `u64 stored_bytes`;
- `u64 raw_bytes`;
- IEEE `u32 payload_crc32`;
- 32 raw bytes of SHA-256 over the stored payload.

Main-0 supports stored self-encoded payloads only, so `stored_bytes` MUST equal
`raw_bytes`. Payloads MUST be tightly packed after the directory in canonical
directory order; the final payload MUST end at the stream boundary. Each
section is limited to 512 MiB, the sum of raw section bytes to 1 GiB, and the
directory to 4,096 records.

A decoder MUST validate the header, directory CRC, strict key order, sizes,
offsets, feature flags, and complete stream coverage before exposing section
views. It MUST validate both section CRC-32 and SHA-256 before passing that
payload to a normative decoder primitive. Unknown critical types MUST cause
profile rejection. Non-critical unknown types MAY be skipped.

#### 4.1.1 Raw Basis section (`BRAW`, schema 1)

The payload contains `u16 channels`, zero `u16 flags`,
`u32 samples_per_channel`, then exactly
`channels * samples_per_channel` channel-major little-endian int16 samples.
Channels are in \([1,8]\), total elements do not exceed 16,384, and trailing
bytes are prohibited. Implementations decode to aligned host-endian Basis
memory before state commit.

#### 4.1.2 Cached CIBS Basis section (`BCIB`, schema 1)

The fixed 48-byte header contains:

| Field | Type | Constraint |
|---|---|---|
| `model_id_bytes` | `u8` | 1 through 255 |
| `flags` | `u8` | zero |
| `latent_elements` | `u16` | 1 through 128 |
| `channels` | `u16` | one in Main-0 |
| `reserved` | `u16` | zero |
| `samples_per_channel` | `u32` | 2 through 2,048 |
| `reserved2` | `u32` | zero |
| `expected_basis_sha256` | 32 bytes | CIBS-0 canonical Basis hash |

The header is followed by exactly `model_id_bytes` UTF-8 bytes and then
`latent_elements` signed int8 values. Trailing bytes are prohibited.

The decoder application supplies an immutable model registry. Exactly one
registered model MUST have a byte-identical model ID. Its latent size, output
channel count, and output length MUST equal the payload declarations. Duplicate
registry IDs, a missing model, or any shape mismatch MUST reject the stream.

Schema 1 has no adapter or objective Basis correction. The decoder runs the
registered CIBS-0 graph once when materializing the immutable Basis, computes
the hash defined in section 6.0, and commits the Basis only when it equals
`expected_basis_sha256`. CIBS staging memory is caller-owned, bounded, and
reported during stream inspection. The executable Main-0 ABI MAY reuse the
LiftPack int64 staging region because residual decoding and Basis
materialization do not overlap; its required capacity is the maximum of the
two exact requirements.

#### 4.1.3 Stream configuration section (`CONF`, schema 1)

The payload is exactly 16 bytes:

| Field | Type | Constraint |
|---|---|---|
| `sample_count` | `u32` | \(1\) through \(2^{31}-1\) |
| `innovation_step` | `u32` | \(1\) through \(2^{20}\) |
| `output_channels` | `u16` | \(1\) through \(8\) |
| `flags` | `u16` | zero |
| `reserved` | `u32` | zero |

`timebase_hz` in the RSC1 header is the PCM sample rate. `sample_count` is the
number of PCM frames; it equals the number of samples only for mono. Every
executable Main-0 subset has profile zero, level zero, and one critical `CONF`
record with instance ID and start tick zero.

#### 4.1.4 Periodic Atom section (`ATOM`, schema 1)

The fixed 24-byte header contains:

| Field | Type | Meaning |
|---|---|---|
| `basis_instance_id` | `u32` | referenced Basis instance |
| `duration_samples` | `u32` | Atom lifetime |
| `phase_origin_q32` | `u32` | absolute phase at local sample zero |
| `phase_knot_count` | `u32` | number of endpoint knots |
| `gain_event_count` | `u32` | number of sparse gain events |
| `flags` | `u32` | zero |

The header is followed by `phase_knot_count` records of
`(u32 position, u32 increment_q32)`, then `gain_event_count` records of
`(u32 position, i32 gain_q15)`. Each record is exactly eight bytes.

Phase positions MUST begin at zero, end exactly at `duration_samples`, increase
strictly, and have no span greater than 32,768 samples. There MUST be between
two and 1,000,000 phase knots. Gain positions MUST begin at zero, increase
strictly, and remain below `duration_samples`; there MUST be between one and
1,000,000 events. Every gain is signed Q17.15 in
\([-131072,131071]\).

The RSC1 record start tick is the Atom lifetime origin. Trajectory and gain
positions remain local to that origin. The referenced `BRAW` or `BCIB` MUST be
mono and contain at least two samples. A referenced Basis record start tick
MUST be no later than the Atom start tick.

#### 4.1.5 First executable Main-0 stream

A profile-zero, level-zero stream contains exactly one critical instance-zero
`CONF`, exactly one critical instance-zero Innovation section (`RSL1` or
`RSL2`), and either no model records or one or more critical `ATOM` plus one or
more critical Basis records (`BRAW` and/or `BCIB`). Both Innovation section
types in one stream are prohibited.
`ATOM` and Basis records MUST be both absent or both present. When present,
Atom instance IDs form one consecutive zero-based sequence. `BRAW` and `BCIB`
share a second consecutive zero-based instance namespace; exactly one of the
two representations MUST exist for every Basis instance ID.

When Atoms are present, they are ordered by instance ID. The first MUST start
at tick zero, every subsequent Atom MUST start exactly where the previous Atom
ends, and the final Atom MUST end at the `CONF` sample count. Simultaneous
overlap is not supported by this executable subset. Any number of Atoms MAY
reference one immutable Basis.

When no Atoms are present, prediction is identically zero and each output
sample is:

\[
\hat{x}[n]=\operatorname{sat}_{16}
\left(\operatorname{Innovation}[n]\cdot innovation\_step\right).
\]

The decoded Innovation sample count MUST equal the `CONF` sample count in both
forms.

Additional unknown non-critical sections MAY be skipped. Unknown critical
sections, unsupported schemas, non-canonical instance IDs, gaps, overlaps, or
non-zero singleton-section start ticks MUST reject this subset.

A decoder MUST verify all required section hashes and all cross-section
lifetimes before rendering. It MUST be able to inspect the stream first,
report the maximum per-Atom Basis, phase, gain, and render workspace plus the
stream-wide Innovation workspace, and then reuse those buffers without hidden
allocation. The zero-Atom form reports zero for every model workspace and
requires only Innovation, LiftPack scratch, and output storage. The CIBS form
additionally reports the maximum CIBS-0 staging requirement across referenced
`BCIB` records.

#### 4.1.6 Independent-channel Main-0 stream

The independent-channel subset carries one through eight residual-only output
channels without a coupled prediction or render graph. It contains exactly one
canonical `CONF` and exactly `output_channels` critical `RSL2` records. No
`RSL1`, `ATOM`, `BRAW`, or `BCIB` record is permitted in this subset.

`RSL2` instance IDs MUST be the consecutive channel indices
\(0,\ldots,output\_channels-1\), and every record start tick MUST be zero.
Every residual MUST declare the `CONF` frame count. All residuals MUST have
identical LiftPack block size and block count. The common partition makes every
decoded block an aligned interval of PCM frames even though each channel
retains independent transform, LPC, and entropy decisions inside that block.

For frame \(n\) and channel \(c\), output is:

\[
\hat{x}[n,c]=\operatorname{sat}_{16}
\left(\operatorname{Innovation}_c[n]\cdot innovation\_step\right).
\]

Canonical channel order is:

| Count | Ordered channels |
| ---: | --- |
| 1 | `MONO` |
| 2 | `FL`, `FR` |
| 3 | `FL`, `FR`, `FC` |
| 4 | `FL`, `FR`, `BL`, `BR` |
| 5 | `FL`, `FR`, `FC`, `BL`, `BR` |
| 6 | `FL`, `FR`, `FC`, `LFE`, `BL`, `BR` |
| 7 | `FL`, `FR`, `FC`, `LFE`, `BC`, `SL`, `SR` |
| 8 | `FL`, `FR`, `FC`, `LFE`, `BL`, `BR`, `SL`, `SR` |

Custom speaker layouts, object metadata, and scene rendering are not part of
this minimum subset. They require a later spatial profile and MUST NOT change
standalone decoding of the base channels.

A whole-stream decoder MUST report one channel-sized Innovation region, the
maximum LiftPack scratch across channels, and
`sample_count * output_channels` interleaved output elements. It MUST validate
and decode every channel before the first whole-stream PCM write. A streaming
decoder MAY reuse one block-sized Innovation region, one maximum scratch
region, and one interleaved block. It emits a callback only after all channels
for that block have reconstructed with equal frame offset and length.

A pull decoder MAY retain one forward LiftPack cursor per channel in
caller-owned state. `decode_next` MUST reconstruct exactly one common block.
It MUST commit every channel cursor, `next_block`, and `next_frame` atomically
only after all channels succeed. A rejected block reports zero output frames
and leaves the session retryable. End-of-stream is reported only after the
declared block and frame counts are both exhausted.

#### 4.1.7 Prospective `LPS1` independent-context packet sequence

`LPS1` is a research candidate and is not yet a mandatory Resonith-0
conformance profile. It provides bounded-memory transport for the prospective
fixed/bounded LPF1 path without cross-packet prediction state.

The little-endian fixed header declares magic, version, zero flags, channel
count, sample rate, total logical frame count, half-window, band count, nominal
packet frames, and packet count. Nominal packet frames MUST be a positive
multiple of the half-window. Packet count MUST equal the canonical ceiling of
total frames divided by nominal packet frames. The header is immediately
followed by its 32-byte SHA-256 digest.

Each packet then contains:

1. `u32 logical_start`, `u32 logical_count`, and `u32 child_bytes`;
2. one complete LPF1/RSC1 child of exactly `child_bytes`;
3. SHA-256 over the packet header and child bytes.

Logical intervals MUST be non-empty, contiguous, ordered, non-overlapping, and
cover the declared output exactly. Each child MUST declare the envelope's
sample rate, channel count, half-window, and band count. Its PCM frame count
MUST equal `logical_count + 2 * half_window`.

The encoder prepends and appends exactly one half-window of source context,
using zeros only outside the logical track. The decoder authenticates and
decodes one child independently, discards the first and final half-window, and
commits only the central logical interval. It MUST NOT use concealment or a
failed child as reference for another packet.

Fixed-density child interiors are required to equal monolithic LPF1
reconstruction for identical coefficient and transform parameters. Adaptive
density is permitted to redistribute its budget independently inside each
child. No whole-file digest is required: header and packet authentication are
independent so a receiver can validate and emit progressively.

#### 4.1.8 Prospective `LPS2` transform-boundary packet sequence

`LPS2` is a research successor to `LPS1` for short independent packets. It
uses the same fixed header, packet index, canonical logical coverage, header
digest, and per-packet digest. Its magic is `LPS2`.

The encoder MUST analyze and select one complete adaptive-density transform
field before packetization. For a half-window-aligned logical interval of
\(m\) half-windows, the packet carries exactly \(m+1\) selected transform
frames. Adjacent packets therefore duplicate exactly their one common boundary
transform frame. A final partial interval carries
`floor(logical_count / half_window) + 1` frames.

The authenticated packet child is the bounded `LSE2` scale, count, position,
and coefficient payload directly. It MUST NOT repeat an RSC1 directory, CONF,
LPF1 header, sample rate, channel count, half-window, or band count. Those
parameters are inherited from the authenticated sequence header. Decoding the
child with any different parameter set is prohibited.

The packet decoder initializes a zero local overlap buffer, synthesizes the
declared transform frames with the unchanged fixed LPF1 kernel, and emits the
central `logical_count` samples. It retains no transform, entropy, or
concealment state for the next packet. Concatenating every decoded packet MUST
equal monolithic synthesis of the globally selected transform field exactly.

Loss MAY create output-only concealment over the absent logical interval.
Concealed samples MUST NOT enter Truth, overlap, density, entropy, or future
packet state. Corrupted packets remain hard errors. `LPS2` is not mandatory
until native parity, hostile-input, resource, and listening gates pass.

#### 4.1.9 Prospective `LPS3` single-owner transform sequence

`LPS3` is a Realtime research alternative to `LPS2`. It uses the same global
analysis, direct LSE2 child grammar, authenticated envelope, packet records,
and canonical logical coverage. Its magic is `LPS3`.

Every selected transform frame MUST occur in exactly one packet. A non-final
packet owns the transform frames whose origins fall within its logical
interval and does not repeat the right boundary frame. The next packet owns
that shared frame. A final packet additionally owns the terminal transform
frame required to finish the track.

The receiver may synthesize most of packet \(k\) immediately, but MUST wait for
the first transform frame of packet \(k+1\) before committing the final
half-window of packet \(k\). This is bounded transform lookahead, not
predictive reference state. Complete uninterrupted LPS3 reconstruction MUST
equal monolithic synthesis of the globally selected field exactly.

If packet \(k\) is absent, its logical interval MAY be concealed. The final
half-window of packet \(k-1\), which awaited packet \(k\)'s first transform
frame, MAY also be concealed. Packet \(k+1\) and every later packet MUST remain
exactly decodable from received Truth fields. Concealment MUST NOT enter any
future codec state.

LPS3 trades strict packet independence for zero boundary-frame duplication,
one-half-window lookahead, and a bounded one-half-window backward loss
extension. It is not mandatory until native scheduling, loss, latency,
hostile-input, and listening gates pass.

#### 4.1.10 Prospective `LPS4` compact transport-framed sequence

`LPS4` retains LPS3 global selection, single ownership, lookahead, loss
containment, and exact reconstruction. Its magic is `LPS4`. It removes fields
that are already determined by the authenticated sequence header and ordered
transport record.

Packet \(k\)'s logical start is `k * packet_frames`; its logical count is the
smaller of `packet_frames` and the remaining declared track frames. The record
contains no repeated logical start, logical count, child byte count, sample
rate, channel count, half-window, band count, transform-frame count, magic, or
version.

Each record begins with this 27-byte little-endian compact entropy descriptor:

| Field | Type |
| --- | --- |
| scale entropy mode and parameter | `u8`, `u8` |
| count entropy mode and parameter | `u8`, `u8` |
| position Rice parameter | `u8` |
| value entropy mode and parameter | `u8`, `u8` |
| selected coefficient count | `u32` |
| scale, count, position, value bit counts | four `u32` |

The four canonical entropy payloads follow in that order, each occupying the
ceiling of its declared bit count divided by eight. A little-endian CRC-32 over
the descriptor and payloads terminates the record. The bit counts therefore
define the record length without another size field. Padding, entropy bounds,
coefficient order, and inherited shape MUST satisfy the unchanged LSE2 rules.

The sequence header retains SHA-256. CRC-32 detects accidental standalone
record corruption but is not cryptographic authentication. A Realtime network
profile using LPS4 MUST obtain replay protection and cryptographic packet
authentication from its transport, such as an authenticated SRTP or QUIC
mapping. A CRC-valid packet from an unauthenticated adversary MUST NOT be
treated as trusted media.

LPS4 remains prospective after passing native parsing, exact sequential and
stateless record-pair pull, cross-platform, and hostile-input gates. The
stateless Core mapping accepts an authenticated 60-byte sequence context,
explicit packet index, exact current record, and exact immediate lookahead
record; it derives all logical shape rather than trusting record metadata.
Before records arrive, a receiver MUST be able to derive conservative maximum
current, immediate-lookahead, overlap, and logical-output storage solely from
the authenticated sequence context. It MUST NOT need a complete stream or
unverified record fields to establish its memory ceiling. A file decoder MAY
use complete-stream preflight to obtain tighter content-dependent requirements.

If a valid non-final record is present but its immediate successor is absent at
playout, a decoder MAY emit the exact prefix ending one half-window before the
record's logical end. It MUST NOT expose the unresolved suffix as Truth. Any
concealment of that suffix is output-only and MUST NOT become reference state.
The normal complete path still requires the immediate successor.

#### 4.1.11 Prospective `LAF1` adaptive integer entropy field

`LAF1` is a research replacement for the entropy representation of an already
selected adaptive-density lapped field. It does not change scales,
coefficients, transform synthesis, packet ownership, or reconstructed PCM. It
resets independently at every field boundary and carries no cross-record
probability state.

The fixed 43-byte little-endian header contains:

| Offset | Field | Type |
| ---: | --- | --- |
| 0 | magic `LAF1` | four bytes |
| 4 | version, currently one | `u8` |
| 5 | flags, zero | `u8` |
| 6 | coefficient-count entropy mode | `u8` |
| 7 | coefficient-count entropy parameter | `u8` |
| 8 | reserved, zero | `u8` |
| 9 | coefficient-gap escape threshold | `u16` |
| 11 | transform-frame count | `u32` |
| 15 | channel count | `u16` |
| 17 | band count | `u16` |
| 19 | selected coefficient count | `u32` |
| 23 | scale arithmetic bit count | `u32` |
| 27 | coefficient-count bit count | `u32` |
| 31 | gap-category arithmetic bit count | `u32` |
| 35 | escaped raw-gap bit count | `u32` |
| 39 | coefficient-value arithmetic bit count | `u32` |

The five zero-padded bit payloads follow in header order. Their ceiling byte
lengths MUST cover the field exactly and trailing bytes are prohibited.
`half_window` is inherited from an authenticated transform envelope and MUST
not be substituted after authentication.

Scale deltas map from \([-31,31]\) to symbols \([0,62]\). Signed coefficient
values map from \([-128,127]\) to symbols \([0,255]\); zero is prohibited
because support is sparse. Gap values below the threshold are direct category
symbols. A category equal to the threshold consumes one raw
`ceil(log2(half_window))`-bit gap when the threshold is smaller than the
half-window. The coefficient-count trajectory retains the existing bounded
packed/Rice representation because adaptive arithmetic increased its measured
size.

Each arithmetic field starts with frequency one for every symbol. Encoding and
decoding update the selected symbol by one. When total frequency reaches
16,384, every frequency becomes `max(1, ceil(frequency / 2))` and the total is
recomputed. Arithmetic state is unsigned 32-bit with the canonical half,
quarter, and three-quarter interval renormalization. No probability table,
semantic context, heap allocation, or floating-point operation is normative.

R-095 measured identical reconstruction and complete-byte reductions of 6.47%
on piano, 5.34% on drums, and 7.67% on Corelli at the three R-084 operating
points. These are corpus results, not a general codec claim. Native parity,
cross-platform, hostile-input, and desktop resource gates have passed. `LAF1`
remains prospective until the existing blinded-listening gate passes; Main-0
does not yet require it.

#### 4.1.12 Prospective `LPS5` independently reset adaptive sequence

`LPS5` retains LPS4's authenticated 60-byte sequence context, transform
ownership, immediate lookahead, exact-prefix salvage rule, CRC-protected
records, and transport authentication requirement. It changes only each
record's entropy representation from compact LSE2 to independently reset
compact LAF1.

Each record starts with this 28-byte little-endian descriptor:

| Field | Type |
| --- | --- |
| coefficient-count entropy mode and parameter | `u8`, `u8` |
| coefficient-gap escape threshold | `u16` |
| selected coefficient count | `u32` |
| scale, count, gap-category, raw-gap, and value bit counts | five `u32` |

The five payloads and little-endian CRC-32 follow exactly as in clauses 4.1.10
and 4.1.11. Magic, version, flags, reserved byte, transform-frame count,
channels, and band count are omitted because the authenticated sequence context
and packet index determine them. Expansion to canonical LAF1 MUST reproduce
those inherited fields; substitution is prohibited.

All adaptive models reset at the start of every record. A missing or corrupted
record therefore cannot alter the entropy state of a later record. Non-final
record \(k\) still requires the first transform frame owned by record \(k+1\)
before its final half-window is Truth-complete.

The selected Streaming/Main point uses 12,288 nominal PCM frames per record,
or 278.64 ms at 44.1 kHz. R-097 measured complete LPS5 reductions against LPS4
of 5.32% on piano, 3.43% on drums, and 5.95% on Corelli with identical
reconstruction. At the 1,536-frame Realtime point, the reductions were only
2.88%, 0.66%, and 2.54%; therefore LPS4 remains the low-latency fallback.
These are research-corpus results, not a general codec claim.

A transport scheduler MUST keep authentication, replay policy, reordering, and
playout deadlines outside the decoder Core. At each deadline it selects
complete record-pair decode, exact prefix decode plus output-only suffix
concealment, or full output-only interval concealment. A record used as
lookahead MAY be retained as the next current record. Future-index buffering
MUST have an explicit profile bound.
Cryptographic transport integration, physical-device resource measurements,
reordered/lost-packet scheduling, and listening still MUST pass before LPS4
becomes mandatory.

## 5. State records

### 5.1 `STREAM_CONFIG`

Defines:

- profile/level;
- sample rate and channel/output layout;
- fixed-point precision identifiers;
- entropy configuration;
- resource limits;
- capability flags.

### 5.2 `STATE_RESET(t)`

Atomically clears the Atom namespace, Basis Bank, and dependent filter state.

### 5.3 `BASIS_SET(t, basis_id, family, lifetime, payload)`

Creates an immutable Basis. Reusing a `basis_id` before reset is prohibited.
`family` MAY identify a waveform/timbre Basis, filter/resonator Basis, or
`CONTROL_BASIS`.

`lifetime` defines a half-open interval beginning at `t` and ending at an
absolute `death_time`, or an open-ended lifetime terminated by `BASIS_END`.
Content-identical Basis payloads MAY be deduplicated by the encoder, but every
normative reference resolves to one explicit immutable Basis ID.

`payload_mode` MUST be:

- `RAW_INT`;
- `LIFTED_INT`;
- `CIBS_LATENT`.

A Main-0 decoder MUST implement all three modes. A CIBS payload MUST contain
`synth_model_id`, target schema, quantized latent, optional bounded adapter,
optional objective correction and expected Basis hash.

### 5.4 `BASIS_END(t, basis_id)`

Terminates a Basis immediately before sample `t`. No live Atom may reference a
Basis at or after its termination time. A decoder MUST validate the complete
mutation before removing the Basis.

### 5.5 `ATOM_SET(t, atom_id, changed_fields, payload)`

Creates an atom or atomically modifies the listed fields. Unspecified fields
retain the same value.

Every Atom that references a Basis MUST have a lifetime fully contained by the
Basis lifetime. An update that violates this invariant MUST be rejected before
state commit.

### 5.6 `ATOM_END(t, atom_id)`

Terminates an Atom immediately before sample `t`.

### 5.7 `INNOVATION(t, duration, payload)`

Adds a bounded objective residual. `EXACT_REPLACE` MUST be able to define any
interval completely, independently of model Atoms.

### 5.8 `CHECKPOINT(t)`

Contains a self-contained Core state, or a `STATE_RESET` followed by enough
payload to provide bounded random access.

### 5.9 `PERCEPTUAL(t, duration, payload)`

Defines a discardable enhancement and MUST NOT change Core state.

## 6. Basic families

A Main decoder uses one common operator ISA. Basis families do not have separate
entropy coders or clocks.

### 6.0 CIBS Basis materialization

\[
B =
Clip_{basis}\left(
Synth^{int}_{model}(z,adapter)
+ LIFT^{-1}(q_{correction})
\right).
\]

Decoder MUST:

1. check model/schema/resource limits;
2. execute fixed versioned integer graph in staging;
3. apply correction;
4. calculate the normative Basis hash;
5. commit immutable Basis only if the hash matches.

CIBS MUST be executed only at `BASIS_SET` or materialization checkpoint.
Per-sample CIBS inference is prohibited.

The CIBS-0 Basis hash MUST be SHA-256 over this canonical byte sequence:

```text
u8 model_id_utf8_length
u32le basis_channels
u32le samples_per_channel
model_id_utf8
int16le basis_samples[channel-major]
```

`model_id` MUST occupy 1–255 UTF-8 bytes.

### 6.1 `PERIODIC`

\[
y[n]=A[n]\sum_k a_k[n]B_k(\phi[n]).
\]

- `B_k` MUST be immutable bounded integer periodic tables;
- phase law MUST be absolute fixed-point;
- interpolation and wrapping MUST have canonical rounding;
- an Atom update MUST preserve phase continuity or provide an objective
  correction/crossfade.

The first executable phase law uses knots \((p_i,f_i)\), where positions are
absolute local sample indices and \(f_i\) is unsigned Q0.32 cycles/sample.
Positions begin at zero, increase strictly, and no span exceeds 32,768
samples. For interval length \(L=p_{i+1}-p_i\) and local position
\(0\le j<L\):

\[
\phi_i(j)=
\phi_i(0)+j f_i+
RoundAway\left(
\frac{(f_{i+1}-f_i)j(j-1)}{2L}
\right)
\pmod {2^{32}}.
\]

The next knot origin is the same equation evaluated at \(j=L\). A decoder
MUST derive every rendered slice from a prepared knot origin, not a preceding
output sample.

For a Basis of \(N\) int16 samples, the phase lookup position is
\(q=\phi N\). The upper 32 bits select the left sample and bits 16 through 31
define Q16 interpolation fraction \(a\). The output is:

\[
Clip_{16}\left(
\left\lfloor
\frac{B_l(65536-a)+B_{(l+1)\bmod N}a+32768}{65536}
\right\rfloor
\right).
\]

Signed division and negative intermediate behavior MUST follow these equations
explicitly rather than implementation-defined right shift.

The first executable amplitude law is a strictly increasing sequence of
absolute event positions and signed Q17.15 gains. The first position is zero;
each gain remains active until the next event. For unity prediction \(u[n]\)
and active gain \(g[n]\):

\[
p[n]=
\left\lfloor
\frac{u[n]g[n]+16384}{32768}
\right\rfloor.
\]

No periodic gain refresh is required. A constant gain therefore costs one
event for the Atom lifetime.

### 6.2 `PREDICTIVE`

Uses bounded excitation and short, stable integer FIR/IIR sections.
Allowed coefficients MUST belong to the profile-defined stability domain.

### 6.3 `STOCHASTIC`

Uses a normative counter-based PRNG:

\[
u[n]=PRNG(stream\_key,atom\_id,seed,n).
\]

Shaping MUST use bounded integer operations. Random access to `n` MUST NOT
require generation of samples up to `n`.

### 6.4 `RESONANT`

Uses a bounded bank of stable resonators or a short convolution Basis.
Unbounded convolution and undefined recursive state are prohibited.

### 6.5 `TRANSIENT`

Uses an onset-relative bounded envelope and/or a short inverse-integer-lifting
Basis. Long-window pre-echo MUST have a separate conformance test.

A Main transient event:

- has explicit half-open sample support;
- MUST reconstruct the identity contribution outside that support;
- MUST use a profile-bounded transform length and coefficient count;
- MUST NOT overlap another exact-replacement transient event in the same
  dependency layer;
- MAY be skipped by the encoder when its event, coefficient, and remaining
  Innovation cost is not lower than the universal fallback.

Detection is non-normative. The declared support and transmitted objective
payload, not an inferred onset label, determine decoder output.

### 6.6 `INNOVATION`

Uses inverse integer lifting, sparse coefficients and exact replacement.
This is a universal fallback, not a separate content classifier.

For the first executable scalar composition, a decoded quantized coefficient
\(q[n]\) and positive integer step \(s\) produce:

\[
\hat x[n]=Clip_{16}(p[n]+q[n]s).
\]

Prediction scaling, Innovation dequantization, addition, and saturation use
wide integer intermediates in one pass.

#### 6.6.1 `LiftPack-1`

`LiftPack-1` is the first executable Main draft for a bounded objective
Innovation payload. All multi-byte integers and entropy bits are little-endian.

The stream header contains:

- four-byte magic `RSL1`;
- unsigned eight-bit version `1`;
- unsigned 16-bit `block_size`;
- unsigned 32-bit `sample_count`;
- unsigned 32-bit `block_count`.

Every block contains:

- unsigned 16-bit original sample length;
- unsigned eight-bit transform ID;
- unsigned eight-bit entropy ID;
- unsigned eight-bit entropy parameter;
- unsigned 32-bit entropy bit count;
- the declared entropy payload.

The stream ends with little-endian IEEE CRC-32 over every preceding byte. The
enclosing Resonith section hash remains mandatory; CRC-32 is a local corruption
check and not a cryptographic authenticator.

Transform IDs are:

- `0`: `IDENTITY`;
- `1`: `DELTA1`, where \(y_0=x_0\) and \(y_n=x_n-x_{n-1}\);
- `2`: `DELTA2`, where \(y_0=x_0\), \(y_1=x_1-x_0\), and
  \(y_n=x_n-2x_{n-1}+x_{n-2}\);
- `3`: reversible integer `HAAR`.

For one Haar pair \(e,o\):

\[
d=o-e,\qquad l=e+\left\lfloor\frac{d}{2}\right\rfloor.
\]

The inverse is:

\[
e=l-\left\lfloor\frac{d}{2}\right\rfloor,\qquad o=d+e.
\]

Haar input is zero-padded to the next power of two; the original block length
defines the returned samples. All transforms MUST use profile-bounded wide
integer arithmetic and MUST reconstruct the quantized residual exactly.

A signed coefficient \(c\) maps to unsigned zigzag value:

\[
u(c)=
\begin{cases}
2c, & c\ge 0,\\
-2c-1, & c<0.
\end{cases}
\]

Entropy ID `0` (`RICE`) uses \(k\in[0,20]\). For
\(q=\lfloor u/2^k\rfloor<31\), it codes \(q\) one bits, one zero bit, and the
\(k\)-bit remainder. For \(q\ge31\), it codes 31 one bits, one zero bit, and
the full unsigned value in 64 bits. Entropy ID `1` (`PACKED`) codes every
zigzag value with the declared fixed width in \([1,64]\).

A Main-0 decoder MUST reject:

- a non-canonical block count or block length;
- a block larger than 32,768 samples;
- a Rice parameter above 20;
- more than 96 coded bits per coefficient;
- non-zero final padding bits;
- an inverse result outside the profile sample bound;
- trailing data, checksum failure, or incomplete coverage.

LiftPack blocks are independently reconstructible after their explicit stream
header. The reference encoder competes every transform and entropy mode by
actual payload size, but encoder search is non-normative.

A decoder or player MAY build an out-of-band block index after validating the
LiftPack checksum and every block envelope. Such an index does not alter Truth,
is not required for sequential decode, and MUST identify each block by its
exact byte interval and output-sample interval. LPC blocks are independently
decodable because their first `order` entropy values are literal seed samples.

A sequential decoder SHOULD retain a caller-owned cursor containing the next
byte offset, next output-sample offset, and next block number. It validates the
outer checksum once, advances only after a complete block succeeds, and MUST
reject final byte or sample coverage that differs from the stream header. This
makes callback-sized playback linear in stored bytes with one-block work
memory. Callback partitioning MUST NOT change reconstructed PCM.

An out-of-band or optional serialized index is never required to recover
Truth. Before trusting serialized offsets, a player MUST verify the index
independently and bind it to the exact verified LiftPack payload identity.
Absence or rejection of the index changes seek work only.

#### 6.6.2 `LiftPack-2`

`LiftPack-2` uses section type and payload magic `RSL2`. Version 1 retains the
LiftPack-1 stream header, block header, CRC, transform IDs 0 through 3, and
entropy modes. It additionally defines transform ID `4` (`LPC`).

An LPC block places the following bytes after its regular block header and
before its entropy payload:

- unsigned eight-bit `order` in \([1,16]\);
- unsigned eight-bit `precision`, which MUST equal 12 in Main-0;
- exactly `order` little-endian signed int16 predictor coefficients.

The sum of absolute coefficient values MUST NOT exceed
\(8\cdot2^{12}\). Order MUST be less than the block sample length. The entropy
coefficient count remains equal to the original block length.

Let decoded entropy values be \(e[n]\), Q12 coefficients be \(a_k\), and
reconstructed values be \(x[n]\). For \(n<order\):

\[
x[n]=e[n].
\]

For later samples:

\[
p[n]=RoundAway\left(
\frac{\sum_{k=1}^{order}a_{k-1}x[n-k]}{2^{12}}
\right),\qquad
x[n]=e[n]+p[n].
\]

`RoundAway` rounds to nearest with exact half cases away from zero. The decoder
MUST use a wide signed accumulator, validate coefficient bounds before
inverse prediction, and reject any reconstructed value outside the profile
sample bound. An `RSL1` payload MUST reject transform ID 4. Main-0 permits
exactly one of `RSL1` or `RSL2`, never both.

#### 6.6.3 Optional `RSI1` seek sidecar

`RSI1` is non-Truth metadata bound to one exact complete `RSL1` or `RSL2`
payload. It MAY be stored out of band or in a non-critical RSC1 section with
type `RSI1`, schema version 1, instance ID zero, and start tick zero. Its
absence or rejection MUST NOT prevent sequential Truth decode.

The 64-byte little-endian header contains:

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 4 | magic `RSI1` |
| 4 | 1 | version `1` |
| 5 | 1 | flags, zero |
| 6 | 2 | header bytes, `64` |
| 8 | 2 | entry bytes, `32` |
| 10 | 2 | reserved, zero |
| 12 | 4 | block count |
| 16 | 2 | LiftPack block size |
| 18 | 2 | reserved, zero |
| 20 | 4 | source sample count |
| 24 | 8 | complete source payload bytes |
| 32 | 32 | SHA-256 of the complete source payload |

Each fixed 32-byte entry contains:

| Offset | Bytes | Field |
|---:|---:|---|
| 0 | 8 | block byte offset in the source |
| 8 | 8 | complete block bytes |
| 16 | 4 | output-sample offset |
| 20 | 4 | entropy bit count |
| 24 | 2 | output-sample count |
| 26 | 1 | transform ID |
| 27 | 1 | entropy ID |
| 28 | 1 | entropy parameter |
| 29 | 1 | LPC order, zero for non-LPC |
| 30 | 2 | reserved, zero |

The table ends with CRC-32 followed by SHA-256 over the header and all entries,
for a total size of \(100+32\cdot block\_count\) bytes. Main-0 limits RSI1 to
1,000,000 entries.

Before exposing an entry, a player MUST:

1. validate the RSI1 version, fixed sizes, reserved fields, total length,
   CRC-32, and SHA-256;
2. validate the complete source LiftPack checksum;
3. match source byte length, SHA-256, block size, block count, and sample
   count;
4. parse every source block envelope and require exact equality with its RSI1
   entry;
5. require canonical final source-byte and output-sample coverage.

After those checks, a player MAY use an entry to initialize a block cursor and
decode that independently seeded block without scanning earlier envelopes.
The opened view and both backing byte arrays MUST remain immutable. If a
transport requires RSI1 for its advertised seek behavior, its bytes MUST be
included in that transport's complete-rate accounting.

### 6.7 `SPATIAL`

Defines source routing, gain/delay laws, and a bounded integer mix matrix.
Immersive renderer MAY be profile-specific, but base Core output MUST
remain self-determined.

## 7. Operator ISA

Main Core MAY use only:

- integer add/subtract/multiply/accumulate;
- canonical shift/round/saturate;
- bounded table lookup and interpolation;
- short FIR/IIR/resonator sections;
- counter-based PRNG;
- inverse integer lifting;
- coefficient-law evaluation;
- gain/delay/matrix mix;
- entropy decode.

A CIBS materialization kernel MAY additionally use fixed-integer matrix or 1D
convolution, dyadic upsampling, short FIR, piecewise-linear activation, and a
bounded low-rank adapter. `synth_model_id` selects the normative graph topology
and weights; the bitstream does not define an arbitrary graph.

A bitstream MUST NOT contain executable code, an arbitrary neural graph,
replacement model weights, or an unbounded loop.

## 8. Canonical composition

1. Events with one timestamp are applied in coded order after full verification.
2. Basis/atom update is first built in staging and then committed atomically.
3. Active atoms are grouped by profile-defined dependency level.
4. Independent atoms MAY be calculated in parallel.
5. Accumulation uses profile-defined wide integer accumulator.
6. Saturation and clipping occur only at profile-defined mix boundaries.
7. Result MUST be independent of implementation block size and thread order.

## 9. Parameter tracks

Main-0 MUST support bounded piecewise:

- constant;
- linear;
- quadratic.

The profile defines maximum duration, knot count, coefficient range, and
derivative. A track is evaluated from its absolute event origin.

For a piecewise-linear Q32 phase-increment interval of length \(L\), local
offset \(r\), starting phase \(\phi_0\), and endpoint increments
\(\omega_0,\omega_1\), Main-0 uses the absolute law:

\[
\phi(r)=\phi_0+r\omega_0+
RoundAway\left(
\frac{(\omega_1-\omega_0)r(r-1)}{2L}
\right)
\quad(\bmod\ 2^{32}).
\]

The next interval origin is \(\phi(L)\). `RoundAway` rounds to nearest with
ties away from zero. A profile MUST bound \(L\) so that the specified
accumulator cannot overflow. Rendering a full interval, arbitrary slices, or
different implementation block sizes MUST produce identical phases and
samples.

Atom MAY reference immutable `CONTROL_BASIS`:

\[
\theta_i(t)=s_iQ_r(\tau_i(t))+o_i.
\]

Scale, offset and time mapping MUST be bounded fixed-point. Reference MUST NOT
create cyclic dependency. Shared control evaluation uses the same
parameter-law operators and is not a separate decoder mode.

## 10. Profiles

### 10.1 `Realtime`

Limits lookahead, atom lifetime dependencies, checkpoint interval and
decoder complexity for low-delay speech/general audio.

### 10.2 `Main`

Supports general mono, stereo and profile-defined multichannel output,
including all Core families and normative `CIBS-0`.

### 10.3 `Immersive`

Adds emitters, listener pose, room/resonant state and profile-defined
spatial renderer.

### 10.4 `Perceptual`

Adds discardable learned or generative detail. Perceptual output is never a
Core reference.

### 10.5 `Lossless`

Uses Core predictions, but Innovation MUST provide sample-exact PCM
when declared input format.

Profiles are constraints of a single syntax, rather than independent subcodecs.

## 11. Resource limits

Each level MUST define:

- maximum active atoms;
- maximum basis bytes;
- maximum table taps and interpolation samples;
- maximum filter/resonator order;
- maximum MAC/sample/channel;
- maximum mix sources and channels;
- maximum parameter knots per unit of time;
- maximum phase-law knot span and accumulator width;
- maximum Basis creations, terminations, and total lifetimes per time unit;
- maximum transient events, support length, transform length, and coefficients
  per time unit;
- maximum checkpoint distance;
- maximum entropy payload;
- maximum state bytes;
- maximum CIBS model ROM, latent, adapter, output elements, MAC/Basis,
  scratch bytes and creations/time;
- accumulator widths and overflow rules.

If a candidate representation exceeds a limit, the encoder MUST use a simpler
representation or `INNOVATION`. A decoder MUST reject a non-conforming stream
deterministically.

## 12. Truth and Perceptual isolation

1. Only Core records MAY change the reference state.
2. `PERCEPTUAL` MUST NOT influence future atom, entropy context, checksum or
   checkpoint.
3. Concealment MUST NOT become a Truth reference.
4. Lossless conformance MUST ignore Perceptual records.
5. Semantic labels MAY appear as non-normative metadata but MUST NOT change
   Core output.

## 13. Random access and loss

1. Random-access point MUST start with validated `CHECKPOINT` or
   `STATE_RESET`.
2. Stochastic samples MUST be counter-addressable.
3. CIBS checkpoint MUST contain self-contained latent+adapter+correction
   or materialized objective Basis.
4. CIBS Basis hash failure MUST NOT commit partial state.
5. Corrupt state event MUST NOT commit partial changes.
6. After integrity failure dependent state MUST be considered invalid until
   next checkpoint.
7. Realtime level MUST limit maximum error propagation.
8. Concealment output MUST be marked and not used as a reference.

## 14. Encoder requirements

An encoder is non-normative, but every conforming bitstream:

- MAY be created by a Live, Studio, or Foundry encoder;
- MUST NOT require a classifier decision for decoding;
- MUST account for all Basis, event, and checkpoint bits;
- MUST provide a Core fallback for every input;
- MUST comply with the declared resource level regardless of encoder quality.

Recommended final selector:

\[
J=R+\lambda D+\mu C+\nu M+\rho L+\kappa P+\eta S.
\]

Acoustic feature analysis MAY propose Atom and Basis lifetimes. A proposed
boundary MUST NOT be treated as valuable merely because a classifier or
change-point detector is confident. Studio and Foundry encoders SHOULD compare
the complete resulting streams, including Basis, Atom, trajectory, gain,
Innovation, checkpoint, and container cost. The canonical zero-Atom
Innovation stream from clause 4.1.4 MUST remain an RDO candidate.

### 14.1 Official research and product implementation boundary

This subsection governs official Resonith project artifacts; it does not
require an independent conforming implementation to use a particular
programming language.

The official Python research layer MAY define hypotheses, search spaces, RDO
costs, training, metrics, experiments, and reports. Material work that scales
with samples, transform coefficients, candidates, or PVQ pulses MUST execute
through bounded native C++23, portable SIMD, or optional accelerator kernels
before an experiment enters the full promotion gate in clause 16.

The official shipped codec, SDK, command-line tools, embedded library, and
Orkela playback path MUST NOT require a Python runtime. Bitstream-critical
behavior promoted from an oracle MUST exist in the portable native Core and
pass exact comparison against an independently structured model. Optional
CUDA or other encoder acceleration MUST NOT change normative decoder output;
if it changes search coverage, the encoder MUST identify the resulting search
level in evidence reports.

### 14.2 Unified memory-oriented representation competition

A Foundry or Studio encoder SHOULD evaluate acoustic state over bounded
`packet × channel-group × band × lifetime` cells. For every cell it SHOULD
select exactly one primary representation:

- `HOLD`: no state mutation; the previous bounded state remains live;
- `COHERENT`: an immutable periodic or cached Basis plus continuous
  phase/pitch/gain laws;
- `SOURCE_FILTER`: separately lived excitation and stable filter/envelope
  state;
- `STOCHASTIC`: a counter-addressable generator plus spectral/temporal law;
- `TRANSIENT`: an onset-addressed bounded short-support event;
- `PVQ`: a bounded gain/shape vector for otherwise unmodelled structured
  detail;
- `TRUTH`: sparse or dense deterministic Innovation.

The encoder MUST account for the complete cost of the selected state,
mutation, mode, correction, checkpoint, model package, dictionary, index, and
container records. It MUST NOT count savings from two mutually exclusive
primary representations in the same cell. A Truth correction MAY accompany a
modelled primary representation only when complete-stream RDO shows that the
combination is preferable to a Truth primary.

State persists until explicit mutation, termination, reset, or expiry. A
conforming stream MUST NOT require periodic retransmission of unchanged
excitation, filter, Basis, stochastic seed law, gain trajectory, routing, or
lifetime state. The decoder MAY render such state in bounded internal quanta,
but those quanta do not create implicit bitstream events.

For a `SOURCE_FILTER` cell, the causal synthesis order MUST be:

1. reconstruct adaptive/coherent and fixed/stochastic excitation from the
   decoder's previously reconstructed excitation state;
2. add bounded excitation Innovation;
3. apply the stable vocal-tract or resonator synthesis filter;
4. apply output mixing and clipping at the declared mix boundary.

The encoder MUST evaluate excitation against the decoder's actual quantized
history. Fitting pitch against the original unquantized history and then
encoding an open-loop residual is insufficient for promotion. Pitch/phase,
adaptive gain, filter envelope, fixed excitation, and stochastic envelope MAY
have independent lifetimes. A render subframe MUST NOT force an implicit
mutation of any of them.

A learned or clustered source-filter state MAY be materialized as an immutable
integer Basis. Its complete dictionary cost counts once, every reference is
bounded, and the exact Innovation is recomputed against the materialized
integer state. Per-sample neural inference and a semantic phoneme dependency
remain prohibited. An algebraic fixed-codebook event, counter-based
stochastic excitation, and bounded transient event compete under the same
complete-rate RDO; they are not parallel full-rate layers.

Independent-channel Innovation and the zero-Atom Innovation stream remain
valid complete candidates. An official encoder MUST retain an admitted
preceding stream whenever the new candidate fails its declared complete-byte,
decoder, objective, perceptual, resource, or robustness gate. File-level
fallback is not evidence that the new representation improved that file.

### 14.3 Bounded MAF Decoder ISA

The Main decoder SHALL expose a fixed deterministic integer operation set. Its
semantic operations are:

1. materialize or reference an immutable raw or CIBS Basis;
2. render a periodic Basis under an absolute phase trajectory;
3. apply a sparse piecewise gain law;
4. render a counter-addressed stochastic field;
5. inject a bounded onset-addressed transient;
6. add quantized deterministic Innovation;
7. apply a stable causal source or resonator filter;
8. apply a bounded channel matrix and saturating output mix.

Profiles MAY omit operations, reduce limits, or fuse operations without
changing their integer result. A conforming Truth decoder MUST NOT substitute
floating-point, generative, or implementation-dependent output for a declared
integer operation.

For a signed fixed-point value \(v\) and positive power-of-two denominator
\(d\), `RoundAway(v/d)` SHALL compute the signed quotient truncated toward
zero and its signed remainder. It SHALL increment the quotient when
`remainder >= d/2` and decrement it when `remainder <= -d/2`. This signed
quotient/remainder rule is normative for positive and negative MAF operation
inputs.

A stream contains data and operation parameters only. It MUST NOT contain
native code, general bytecode, loops, recursion, shaders, scripts, dynamic
library references, network locations, or an unbounded graph. CIBS model
execution is permitted only during validated immutable Basis materialization
before the Basis becomes visible to rendering.

Before PCM commit, preparation MUST validate a profile resource declaration
covering at least:

- sample rate, duration, output channels, and render quantum;
- active emitters and live state records;
- Basis count and total Basis elements;
- phase knots and gain events;
- filter instances and maximum order;
- stochastic fields and transient events;
- Innovation/PVQ dimensions and pulses;
- persistent state, scratch, and output memory;
- maximum integer operations per output frame.

The render callback MUST be allocation-free and MUST NOT perform file or
network access, model discovery, logging, locking, or global mutation. It SHALL
consume caller-owned prepared state and a monotonically decreasing operation
budget. Exceeding a resource, arithmetic, reference, lifetime, stability, or
operation bound MUST fail before committing output for the affected
transaction.

Stochastic output SHALL be a pure function of the normative stream seed,
field identifier, channel identifier, and absolute sample index. Output from
every Truth operation SHALL be invariant under callback partitioning, seek
order, scheduling, SIMD width, and CPU architecture.

The required desktop and mobile path is a portable C++23 CPU implementation.
An implementation MAY use a GPU or dedicated hardware, but Truth output MUST
equal the portable integer Core. GPU availability, a Python runtime, an AI
service, and network credentials MUST NOT be decoding requirements.

### 14.4 Optional encoder-side semantic arbitration

An encoder MAY use an AI semantic arbiter to propose a timestamped capability
routing plan before specialist analysis. The arbiter and specialists are
non-normative, replaceable, and never visible to the decoder.

Before any remote request, a deterministic local policy gate SHALL enforce
explicit user permission, data-category restrictions, provider allowlists,
and bounded byte, duration, cost, and time budgets. An encoder SHOULD send the
least revealing bounded audio proxy, feature summary, time span, channel set,
and metadata sufficient for the assigned capability. It SHOULD NOT upload the
same PCM to multiple providers merely to vote.

Remote output SHALL be treated as an untrusted, time-bounded candidate. It MAY
seed source, section, motif, speaker, or representation hypotheses, but it
MUST NOT define Truth, bypass exact decoder-in-loop RDO, become a bitstream
dependency, or prevent fully offline encode/decode. Provider identity and API
syntax are implementation details and are not part of this specification.

Provider timestamps SHALL be treated as centers of bounded local search
windows, never as normative boundaries. The encoder SHALL inspect original
PCM around each proposed change, generate exact source-sample candidates, add
strong locally detected candidates that the provider missed, and evaluate the
candidate neighborhood together with the no-boundary alternative through the
actual integer decoder. Starts, stops, and transients require final
sample-domain envelope or onset refinement after coarse time-frequency
localization. A boundary is serialized only when complete decoder-in-loop RDO
repays its record, reset, checkpoint, and residual consequences.

Local refinement SHALL retain a bounded set of independently strong anchors
rather than one winning analysis-frame center. Around every retained anchor,
the encoder SHALL be capable of evaluating integer source-sample positions;
AI confidence and timestamp precision MAY order this work but MUST NOT select
the admitted boundary. Encoder profiles SHALL bound the remote search radius,
local anchor count, exact samples per anchor, and full-RDO finalist count.
These candidate-search limits are encoder requirements and add no decoder
syntax or resource demand.

### 14.5 Prospective typed MAF lifetime stream

`MFT1` schema 1 is the prospective allocation-free executable syntax for the
periodic-Basis, source-filter, stochastic, transient, and mix portions of the
MAF ISA. It is not yet a frozen Main bitstream requirement. All integers are
little-endian. Every lifetime is half-open in absolute PCM sample frames.

The fixed 64-byte header is:

| Offset | Type | Meaning |
|---:|---|---|
| 0 | `char[4]` | `MFT1` |
| 4 | `u8` | schema version, `1` |
| 5 | `u8` | flags, zero |
| 6 | `u16` | header bytes, `64` |
| 8 | `u32` | sample rate |
| 12 | `u32` | total sample frames |
| 16 | `u32` | maximum render quantum |
| 20 | `u16` | output channels |
| 22 | `u16` | emitter count |
| 24 | `u16` | filter record count |
| 26 | `u16` | stochastic record count |
| 28 | `u16` | source-filter lifetime count |
| 30 | `u16` | transient record count |
| 32 | `u16` | mix lifetime count |
| 34 | `u16` | total record count |
| 36 | `u64` | counter-field stream seed |
| 44 | `u32` | declared maximum integer operations per frame |
| 48 | `u32` | record payload bytes |
| 52 | `u32` | exact logical persistent bytes |
| 56 | `u32` | exact logical scratch bytes |
| 60 | `u32` | reserved, zero |

The header is followed by canonical records and one CRC-32 over the header and
all record bytes. Each record begins with `type:u8`, `version:u8`,
`flags:u16`, and `payload_bytes:u32`. Version is one and flags are zero.
Records are ordered by type and use consecutive identifiers from zero:

1. `FILTER`: identifier, order, reserved zero, then signed Q1.15 reflection
   coefficients. The decoder converts them to a stable prepared filter before
   playback.
2. `STOCHASTIC`: field identifier, direct emitter identifier or `0xffff`,
   start, end, signed Q1.15 gain, and reserved zero. `0xffff` creates a field
   used only as source-filter excitation.
3. `SOURCE_FILTER`: lifetime identifier, emitter, filter or `0xffff`,
   excitation family, flags, excitation reference or `0xffff`, reserved zero,
   start, end, excitation gain, phase origin, and phase increment. Impulse
   excitation uses the gain as its signed PCM16 amplitude. Stochastic
   excitation combines it with the referenced field gain using normative
   signed Q1.15 rounding. Periodic-Basis excitation uses `0xffff` as its
   filter, references one immutable Basis, and applies the signed Q1.15 gain
   after canonical absolute-phase Basis rendering. Schema 1 permits exactly
   one excitation family per lifetime.
4. `TRANSIENT`: identifier, emitter, onset, bounded sample count, reserved
   zero, signed Q1.15 gain, and the immutable PCM16 transient shape.
5. `MIX`: identifier, source count, start, end, output channels, reserved
   zero, canonical emitter identifiers, then an output-major signed Q1.15
   matrix. Schema 1 lists every declared emitter in canonical order.
6. `BASIS`: identifier, unsigned PCM16 sample count, then the immutable mono
   PCM16 table. Basis identifiers are consecutive from zero.
7. `BASIS_INSTANCE`: identifier, emitter, resolved Basis identifier, bounded
   flags, absolute output start, signed Q1.15 start gain, unsigned Basis sample
   offset, unsigned output sample count, and signed Q1.15 end gain. Schema 1
   copies exactly one Basis sample per output sample; pitch/time interpolation
   is not implied.

Basis and Basis Instance counts are obtained by scanning their canonical
record types. Their sum plus all five explicit header counts SHALL equal the
total record count. Main bounds Basis records to 256, Basis samples to 16,384
per record, and Basis Instance records to 4,096. With `CIRCULAR=0`, a Basis
Instance crop SHALL lie completely inside its resolved Basis. With
`CIRCULAR=1`, source offset SHALL be below the Basis length, sample count
SHALL NOT exceed that length, and indexing wraps modulo the Basis length. Its
half-open output support SHALL lie completely inside the stream.

Source-filter lifetimes on one emitter SHALL NOT overlap. A directly rendered
stochastic emitter and a source-filter emitter SHALL NOT share an emitter in
schema 1. A referenced stochastic lifetime SHALL cover its complete consumer
lifetime. Mix lifetimes SHALL be contiguous and cover the complete stream.
Transient and Basis Instance support SHALL lie within the complete stream.
Basis Instances add to their declared emitter in consecutive identifier order
after transient synthesis and before the active output mix. Addition uses
saturating PCM16 arithmetic. The signed instance gain uses the same canonical
Q1.15 quotient/remainder rounding as every other MAF gain. Flag bit zero is
`CIRCULAR`; flag bit one is `LINEAR_GAIN`; all other bits are invalid.

When `LINEAR_GAIN=0`, end gain SHALL be zero and start gain applies to the
complete instance. When set, sample zero uses start gain, the final sample uses
end gain, and intermediate gains use exact signed rational interpolation with
ties away from zero. A linear-gain instance SHALL contain at least two
samples. Canonical composition order is source indexing, gain interpolation,
Q1.15 multiplication, saturating emitter addition, then active output mix.

Inspection SHALL verify the checksum, exact total size, canonical order,
identifier uniqueness, every reference and lifetime, filter stability,
declared persistent and scratch memory, output dimensions, and Main profile
limits. Open SHALL prepare filters and clear caller-owned history before the
session becomes visible. Render SHALL preflight every internal lifetime slice
crossed by one public call before the first state or PCM write.

The sequential result SHALL be invariant under all caller callback
partitions up to the declared quantum. A source history resets exactly at its
lifetime start; render-block boundaries do not reset or mutate it. Counter
fields depend only on the stream seed, field identifier, channel identifier,
and absolute sample index. End of stream is reported as a successful render
with zero frames.

A periodic-Basis lifetime derives phase from its absolute lifetime-local
sample index, origin, and increment. It uses the canonical Q16 periodic Basis
interpolator and signed gain composition already defined by the integer Core.
Splitting one render at arbitrary callback positions MUST therefore produce
the same PCM as rendering the lifetime in one call.

`MFT1` does not remove deterministic Truth Innovation. The official encoder
SHALL retain the preceding complete Truth candidate whenever the typed MAF
candidate fails complete-byte decoder-in-loop RDO or any reconstruction,
resource, robustness, or listening gate.

### 14.6 Prospective immutable motif instances

A Main-development motif dictionary stores each finite objective acoustic
Basis once and places bounded instances on the absolute sample timeline. A
motif Basis MUST be immutable PCM16 or the verified output of a bounded CIBS
materialization. It MUST NOT refer to an external service or mutable decoder
model.

Each motif instance SHALL declare:

- a resolved Basis identifier;
- exact half-open support in source-sample frames;
- output emitter or channel placement;
- signed fixed-point gain;
- absolute phase/time origin;
- a profile-bounded resampling or pitch/time law.

The first executable level SHALL support exact one-shot placement at unity
time scale, bounded crop, and signed gain before optional transformed
placement. Its canonical schema-1 payload is:

```text
u16 instance_id
u16 emitter_id
u16 basis_id
u16 flags: bit 0 CIRCULAR, bit 1 LINEAR_GAIN, bit 2 REVERSE
u32 output_start
i32 start_gain_q15
u16 basis_sample_offset
u16 output_sample_count
i32 end_gain_q15
```

The decoder SHALL resolve the Basis during inspection, preflight the complete
instance operation cost before an output transaction, and render without
allocation or hash search. Callback partitioning SHALL NOT change the output.

Schema 1 circular indexing supplies exact integer-sample phase/alignment and
signed gain supplies polarity/counterphase. Linear gain supplies one bounded
fade or damping trajectory. `REVERSE` reads decreasing Basis indices;
non-circular reverse requires `basis_sample_offset` to name the first (highest)
valid source index, while circular reverse wraps modulo the Basis length.
Schema 1 record type 8 `BASIS_WARP_INSTANCE` adds a bounded fractional
coordinate law without changing record type 7:

```text
u16 instance_id
u16 emitter_id
u16 basis_id
u16 flags: bit 0 CIRCULAR, bit 1 LINEAR_GAIN, bit 2 LINEAR_STEP
u32 output_start
u32 output_sample_count
i32 source_position_q16
i32 source_step_start_q16
i32 source_step_end_q16
i32 start_gain_q15
i32 end_gain_q15
```

The source coordinate and step use signed Q16.16; `65536` means one Basis
sample per output sample and a negative step expresses reverse playback.
Constant step is canonical when `LINEAR_STEP` is clear and
`source_step_end_q16` MUST then be zero. A linear step uses the closed
absolute-index law specified by the conformance model and cannot cross zero
inside one instance. Schema 1 uses fixed two-tap linear interpolation with
ties-away-from-zero signed rounding. Circular positions use Euclidean modulo.
Non-circular positions MUST remain inside the Basis for the complete
instance.

`abs(source_step_q16)` MUST NOT exceed `8 * 65536`. A warp instance contains
at most 65,535 output samples; a longer trajectory is split at canonical
absolute output positions. `LINEAR_STEP` requires at least three output
samples and `LINEAR_GAIN` requires at least two. Integer and warp instances
share the Main limit of 4,096 placements. Future piecewise envelopes,
overlap windows, spectral envelopes, and short transfer filters MUST use a
new explicitly versioned record and MUST declare maximum Basis samples,
instances, simultaneous overlap, operations per output frame, correction
bytes, and random-access dependency span.

Content-defined hashing, fingerprinting, semantic motif recognition, and
near-duplicate search are encoder operations and are non-normative. The
decoder receives no hash search or semantic label. An encoder SHALL account
for the complete dictionary, instance, checkpoint, and objective correction
cost and SHALL retain optimized independent Truth as a complete candidate.

### 14.7 Prospective Complete Pattern Field encoder contract

An official evidence-grade Foundry encoder SHALL publish one finite hypothesis
language for every run. The declaration SHALL enumerate analyzed time origins,
duration scales, frequency cells, channels, Basis candidates, representation
families, transform parameter bounds, composition depth, and resource limits.
The term `complete` or `exhaustive` is valid only when every candidate in that
declaration is evaluated.

Analysis SHALL begin independently from original PCM at every declared scale.
A discovery, selection, or provisional ownership at one scale SHALL NOT remove
an overlapping, nested, cross-band, cross-channel, or direct longer candidate
at another scale. Exact content-defined matching SHALL complement rather than
replace the regular declared lattice.

The candidate language is gridless in meaning even when its execution is
tiled. A fixed transform frame, analysis block, entropy page, checkpoint, GPU
tile, or render callback SHALL NOT restrict an eligible pattern onset,
duration, frequency support, channel route, or compound span. Basis instances
use arbitrary integer output starts and lengths.

An evidence-grade discovery union SHALL declare:

1. exact rolling fingerprints at every sample origin for each declared exact
   duration, followed by objective sample verification;
2. content-defined anchors computed independently from original PCM on each
   declared channel and perfect-reconstruction frequency cell;
3. overlapping regular origins and their hop at every declared scale;
4. cross-channel and cross-band interval candidates;
5. both direct long spans and bottom-up `CompoundBasis` spans.

An implementation MAY use bounded CUDA or CPU tiles to evaluate this union.
Changing tile size, host/device spill boundaries, thread count, or evaluation
order SHALL NOT change declared candidate membership or the selected
fixed-point result.

An evidence-grade Foundry encoder SHALL additionally offer the R-159 Latent
Source Pattern Field. It MAY infer additive layers from complex
time-frequency, cross-channel, cross-occurrence, sparse, low-rank, neural, or
other objective observations, but it SHALL NOT require a semantic source name.
The encoder SHALL run the declared gridless multiscale dictionary search
independently on each admitted layer hypothesis.

Every layer count, factorization iteration, origin, routing law and
fixed-point parameter neighbourhood included by a Foundry run SHALL appear in
the finite run manifest. Phase and cross-channel transfer SHALL be part of
candidate verification; magnitude-only similarity cannot establish a Truth
relation. Direct observed-channel candidates, composite Basis candidates and
independent Truth SHALL remain in the same global selector and cannot be
pruned by layer inference.

The complete decoded candidate SHALL synthesize and route every layer through
the bounded MAF ISA, compose them in normative integer order, and code the
remaining Truth. Physical source identifiability is not a conformance
assumption. Lossless admission requires exact PCM after composition and Truth;
an incorrect or uneconomic decomposition SHALL fall back without changing the
source.

R-160 defines the prospective event grammar for admitted anonymous layers.
Each layer owns immutable Basis references, bounded persistent transform and
route laws, and a sparse event ledger. A motif MAY join non-adjacent events;
unrelated or overlapping events between its steps remain independently
representable. A motif therefore does not require the complete mixture between
its steps to repeat.

A long macro SHOULD be encoded as a bounded DAG of smaller Basis references and
laws when that complete representation wins. A raw long Basis is legal only
when its dictionary payload, activation, dependency and correction costs
amortize under the same global selector. The initial finite parameter-series
language is:

1. literal values;
2. one constant value;
3. an exact affine sequence;
4. run-length values;
5. a modal value with sparse indexed exceptions.

The event decoder SHALL NOT execute an arbitrary mathematical program. Every
law and Basis transform has a versioned integer syntax, bounded state, bounded
operation count and deterministic failure path.

Integer time alignment of a finite Basis SHALL use finite support and SHALL NOT
wrap samples from one boundary to the other. A fractional phase or resampling
claim requires its own normative bounded transform and conformance vectors.
Partial-spectrum ownership SHALL use perfect-reconstruction integer lifting or
another approved exact partition. Magnitude-only subtraction is not a
conforming lossless layer decomposition.

One final Truth correction is computed after the normative sum of all admitted
anonymous fields. An encoder SHALL NOT charge or transmit a separate exact
correction for every hypothetical source unless those corrections themselves
win as independently useful normative atoms.

Compression of an isolated event ledger does not establish audio compression.
Official evidence SHALL price and decode the complete stream, including Basis
payloads, events, transforms, routes, entropy state, checkpoints and the final
Truth correction.

Hashes, fingerprints, learned embeddings, classifiers, and external semantic
analysis MAY order evaluation. They SHALL NOT remove candidates from an
evidence-grade Foundry run. GPU tiling, host spill, and recomputation MAY
change residency or order but SHALL NOT change candidate membership or the
selected fixed-point result. An official portable CPU reference SHALL verify
candidate counts and selected results for bounded gates.

The global selector SHALL jointly price immutable Basis activation,
placements, transform parameters, persistent state laws, routing, entropy
state, checkpoints, deterministic correction, memory, and decoder operations.
It SHALL compare exact and transformed Basis, CompoundBasis, source-filter,
stochastic, transient, cross-channel, and independent Truth candidates. Local
greedy ownership is not sufficient.

For Lossless, only exact reconstructed PCM is eligible. For a lossy profile, a
candidate SHALL first satisfy every declared waveform, spectral,
intelligibility, transient, and channel/spatial quality floor; rate comparison
occurs only among eligible candidates. Independent Truth SHALL remain
available for every span and channel.

Each transform promoted into a decoder record SHALL have a bounded integer
syntax, deterministic composition order, operation and memory limits,
corruption tests, independent-model conformance, exact correction path, and
random-access rule. An arbitrary executable formula, neural program, shader,
or unbounded transform graph SHALL NOT be a Basis transform.

### 14.8 LSPF evidence-carrying implementation order

R-161 assigns highest implementation priority to the Latent Source Pattern
Field until each package below passes or is explicitly rejected by complete
evidence:

1. convolutive anonymous fields;
2. bounded pitch, time, phase, formant, envelope, and route laws;
3. persistent source-filter, stochastic, transient, and cross-channel
   competition;
4. multiple sparse motifs, arbitrary-gap `CompoundBasis` DAGs, and persistent
   parameter laws;
5. correction-entropy-driven complete-stream global RDO;
6. C++23/CUDA Foundry execution with portable fixed-integer CPU parity;
7. the complete R-118 quality and byte frontier.

This order governs the reference project and official evidence encoder; it
does not require a conforming third-party encoder to use the same search
algorithm.

Explained energy, separation quality, semantic confidence, or proposer
likelihood SHALL NOT establish a compression win. A candidate first meets
exact reconstruction or every applicable quality floor, then competes by
complete stream bytes and bounded decoder resources. Only the final
mixture-domain Truth is authoritative.

Every material LSPF generation SHALL retain:

- the original input;
- the encoded `.resonith` stream;
- PCM decoded by the actual candidate decoder;
- the preceding Resonith stream and decoded PCM;
- a current official Opus stream and its actual decoded PCM when a perceptual
  comparison is applicable;
- machine-readable configuration, metrics, resource use, hashes, and
  provenance;
- the exact Orkela executable that opened, decoded, played, sought, and
  inspected the candidate stream.

An evidence report SHALL link every retained local artifact. A work package is
not complete when the stream, decoded listening output, player compatibility,
hashes, or required R-118 rows are missing. A Fast diagnostic MAY use a
declared subset but SHALL NOT create a release, syntax promotion, or general
performance claim.

### 14.9 Simultaneous duration adaptation gate

Every official LSPF work-package generation SHALL evaluate both:

1. continuous material of at least 120 seconds for dictionary amortization,
   persistent-law drift, long motifs, checkpoints, indexes, memory, throughput,
   seeking, and fallback stability;
2. short focused material for onset, phase, boundary, transient,
   intelligibility, local transform, low-latency, and ablation behavior.

Neither duration class substitutes for the other. Reports SHALL retain
individual rows and short/long aggregates. The long gate SHALL execute first.
Its configuration, streams, hashes, metrics, and Pareto frontier SHALL be
frozen before short-input tuning begins. A shared-default change after short
tuning requires the affected long candidates to be rerun.

Live, Studio, and Foundry are encoder policy/resource levels over the same
syntax and decoder. An encoder MAY deterministically adapt its scale union,
factor or convolution depth, candidate residency, dictionary lifetime,
checkpoint cadence, search depth, and scheduling to duration, sample rate,
channels, latency, resource budget, structure, and requested quality.

The selected plan, every enabled family, and every skipped family SHALL appear
in the evidence manifest. Automatic adaptation SHALL NOT remove independent
Truth, applicable quality floors, resource/corruption bounds, or decoder
conformance.

### 14.10 Duration-Pareto preservation

A reference encoder SHALL retain any incumbent candidate that has already won
for a duration bucket by complete bytes at the applicable quality floor, or by
quality at a declared equal complete-byte budget. Tuning for another duration
bucket SHALL add or refine a specialized candidate and SHALL NOT remove,
weaken, or silently retune that incumbent.

For every input, the applicable incumbent, every new challenger, and
independent Truth/fallback SHALL compete under identical decoder-produced
complete-byte and quality accounting. Selection is per input. A cross-duration
average SHALL NOT justify a regression inside any duration bucket.

The generation manifest SHALL record the incumbent identifier, duration class,
evaluated alternatives, quality eligibility, complete bytes, rejection
reasons, and selected winner. Separate short, medium, and long Pareto frontiers
SHALL be retained. A long-only win is a valid capability but SHALL NOT be
reported as a universal duration win.

### 14.11 Dual-axis generation success

A generation is a successful retained Pareto candidate for a duration bucket
when at least one of the following predeclared comparisons passes:

1. complete decoder-produced bytes decrease while all applicable quality floors
   remain satisfied; or
2. objective quality, and subjective quality for a promotion claim, improves
   inside the declared matched-complete-byte tolerance.

Improvement on both axes is preferred but is not required. A rate/quality
trade-off outside the equivalence tolerance SHALL be retained and labelled as
an alternative operating point rather than installed silently as a universal
default. A failed short bucket SHALL NOT erase a successful frozen long point,
and the reciprocal rule applies to a successful short point.

The evidence plan SHALL declare byte tolerance, quality floors, metric deltas,
and listening protocol before encoding. Reports SHALL present the long gate
and frozen frontier first, short tuning second, and final per-duration
selection last.

### 14.12 Dual-axis refinement before freeze

When an initial candidate passes only the rate-success or quality-success axis,
the reference encoder SHALL run a bounded refinement targeting the missing axis
before assigning a fixed generation identifier or release version.

After a rate-only win, refinement SHALL seek higher quality without losing the
proven rate advantage. After a quality-only win, refinement SHALL seek fewer
complete bytes without losing the proven quality advantage. A verified
two-axis point MAY be frozen immediately after conformance verification.

A one-axis point MAY be frozen only after the predeclared candidate lattice,
time and resource budget, and stop conditions have been exhausted. It remains
a successful Pareto candidate if the second axis cannot be improved. The
report SHALL retain the initial point, all refinement points, both axis deltas,
rejection reasons, selected final point, and refinement-exhaustion status.

### 14.13 Maximum-effort Opus anchor

Every real-audio material generation SHALL include the current project-pinned
official libopus encoder and decoder. Complexity 10 is mandatory. The anchor
search SHALL evaluate all applicable application, signal, frame-duration,
bandwidth, VBR/constrained-VBR, channel, and offline file-coding controls and
search bitrate around the declared complete-byte or quality target.

Every candidate SHALL be decoded by the official decoder. The selected Opus
point SHALL be the strongest eligible point under the same predeclared quality
floors, complete-container byte accounting, objective metric panel, and
listening protocol used for Resonith. Encoder delay, pre-skip, sample count,
channel mapping, metadata, and container overhead SHALL be treated
consistently.

Evidence SHALL retain the search configuration, rejected points, winning
`.opus`, decoded PCM, hashes, encoder and decoder versions, and wall time. A
lossless structural proxy MAY include this anchor as context but SHALL NOT
rank lossy Opus bytes against exact-lossless bytes as a codec victory.

### 14.14 Causal acoustic mechanism objective

The reference MAF encoder models output pressure as:

```text
Pressure_c(t) =
  sum_s Route_c,s(Resonator_s(Excitation_s, State_s))
  + Truth_c(t)
```

An excitation MAY contain coherent or quasiperiodic trajectories, sparse
impulses, and counter-addressed stochastic innovation. Resonant state MAY
contain harmonic or bounded-inharmonic partial bundles, source-filter/formant
laws, decay, modulation, and short stable body or room responses. A route MAY
contain bounded delay, gain, phase, channel covariance, and stable propagation
filters.

The reference encoder SHOULD identify these mechanisms jointly at micro,
meso, and macro scales. A law, state, Basis, or motif is paid once and remains
alive until an event changes or expires it. Semantic source names are not
required.

Admission minimizes complete dictionary, state, event, route, checkpoint,
entropy, final-Truth, distortion, decode, and seek cost. Physical plausibility,
semantic analysis, and predicted continuation are proposer evidence only. They
SHALL NOT remove decoder verification, quality floors, deterministic fallback,
or independent Truth.

This model does not assert that arbitrary audio has zero conditional entropy.
Exact reconstruction is established only by the complete bounded render plus
final Truth and the declared PCM hash. Losing causal candidates SHALL fall
back to the simpler incumbent.

### 14.15 Separate causal lanes with single ownership

The reference encoder SHALL allow independent proposals for:

1. coherent harmonic partial bundles;
2. deterministic bounded-inharmonic partial bundles;
3. sparse onset-addressed transients;
4. counter-addressed stochastic fields;
5. complex phase, delay, decay, room, and cross-channel routes;
6. direct innovation/Truth.

Lanes MAY overlap additively in time and frequency, but one primary lane owns
each admitted explanatory coefficient/sample region for rate accounting. A
harmonic lane SHALL NOT absorb transient or stochastic structure merely to
avoid signalling its proper representation. No lane carries an independent
full residual: all selected lanes are rendered and summed before one final
mixture-domain Truth.

Linear reinforcement and cancellation SHALL be reproduced through complex
phase and route laws when selected. Unexplained nonlinear interaction or model
error remains final Truth. The global selector prices every state, partial,
event, phase, route, checkpoint, entropy symbol, composition, and compressed
Truth byte.

### 14.16 Causal Sequence Atlas

The reference Foundry SHALL index canonical event streams in addition to
waveform and coefficient patterns. Event coordinates SHOULD include anonymous
Basis or partial state, arbitrary time gap, pitch/frequency law, complex phase
law, gain/envelope, formant or spectral shape, decay/resonator state, and
channel/route state.

Absolute onset, pitch, phase, gain, and channel position SHALL be separated
from transition laws when constructing transformed motif candidates. For every
declared finite quantization and transform family, an exact suffix automaton or
equivalent compressed index SHALL cover every event origin.

One suffix-automaton end-position class MAY represent a complete interval of
repeated substring lengths. The candidate manifest SHALL record that complete
interval; an encoder SHALL NOT describe a few preferred lengths as exhaustive.
The reference search SHALL include literal, constant-offset, first-difference,
and bounded second-difference pitch/gain/phase/route canonical streams.

Approximate landmarks, LSH, DTW, source separation, learned analysis, and AI
MAY add candidates but SHALL NOT prune the exact declared canonical language.
Arbitrary gaps and unrelated intervening events remain explicit. Maximal
sequences, shorter represented intervals, direct long candidates, and
bottom-up `CompoundBasis` candidates all compete under complete RDO.

### 14.17 All-lane causal event streams

Each separately owned causal lane SHALL expose an independently ordered event
stream for encoder analysis. At minimum these streams cover coherent harmonic,
deterministic bounded-inharmonic, sparse transient, stochastic-law, and
phase/room/channel-route state.

Simultaneous events in different lanes SHALL remain separately addressable.
The encoder MAY define synchronized cross-lane motifs, but SHALL NOT require a
single opaque token to own the combined waveform. Stochastic events describe
distribution, envelope, modulation, density, and channel-correlation laws;
they do not predict a particular random realization phase.

All selected lanes are rendered and summed before the one authoritative
mixture-domain Truth correction. Event discovery alone does not admit a
bitstream representation.

### 14.18 Factorized law atlases

Within each causal lane, the reference Foundry SHALL index timing, pitch,
phase, gain, envelope, resonator, and route laws independently before joint
composition. A repetition in one law SHALL NOT be discarded solely because an
unrelated law differs.

For each declared finite projection and canonical transform family, the exact
index SHALL cover every eligible event origin and every repeated-length
interval represented by its end-position classes. Stochastic realization
phase is excluded from predictive state.

A bounded synchronized grammar MAY compose factorized laws and shared
lifetimes. Its generation manifest SHALL declare the exact composition family,
exceptions, dictionary/state/event cost, render cost, checkpoints, and final
Truth. Approximate or learned joint proposals MAY add candidates but SHALL NOT
prune exact projected candidates.

### 14.19 Hierarchical causal-law ledger

A factorized canonical law stream MAY be serialized as:

1. a literal token ledger;
2. an immutable token dictionary plus symbol ledger; or
3. a bounded acyclic pair grammar whose rules reference literals or earlier
   rules.

The encoder SHALL compare actual complete entropy-coded payload bytes. A
grammar rule SHALL be admitted only when the candidate payload is smaller than
the preceding ledger at that admission step. The selected stream SHALL decode
to the exact canonical token sequence.

The decoder SHALL bound token count, token width, vocabulary size, rule count,
symbol references, and total expansion. Rules SHALL be backward-referencing
and acyclic. Checksum and trailing-byte validation are mandatory.

This ledger alone does not admit an acoustic mode. Complete MAF admission also
prices Basis data, synchronized laws, state, checkpoints, render operations,
and one final audio Truth.

### 14.20 Shared causal-lane timeline

One causal lane SHALL encode at most one ordered event timeline. Pitch, phase,
gain, envelope, resonator, and route columns reference this clock by event
ordinal or bounded lifetime; they SHALL NOT carry independent copies of the
same onset/gap sequence.

Columns that equal their declared default for the complete ledger MAY be
omitted. An empty or constant identity route in a mono lane requires no route
event stream. Omission SHALL reconstruct the exact declared default.

The encoder SHALL compare complete row-oriented and shared-timeline
column-oriented ledgers. The selected representation SHALL reproduce the exact
causal-event sequence under decoder bounds. This selection remains
non-normative until complete acoustic Basis, state, render, checkpoint, and
final-Truth accounting admits it.

### 14.21 Causal Basis Field research transport

The research `CBF1` transport contains an immutable bounded PCM Basis
dictionary and one R-175 event ledger per anonymous emitter. Each warp event
defines onset, Basis ID, source position, start/end source step, start/end
gain, finite lifetime, and bounded flags. No semantic source type is present.

The reference research decoder SHALL validate `CBF1`, reconstruct the
equivalent bounded `MFT1` Basis-warp program, obtain its predictor PCM from the
native decoder, and add exactly one independent lapped Truth. The translated
predictor SHALL be sample-identical to direct native decoding of the source
`MFT1` program.

`CBF1`, direct `MFT1`, and direct Truth remain complete-byte RDO candidates.
`CBF1` is not a normative Main-profile section until a native C++23 decoder
executes it directly with identical output, bounded resources, corruption
tests, and cross-platform parity.

### 14.22 Minimum-description anonymous causal program

The primary MAF encoder objective SHALL be a minimum-description anonymous
causal program, not a semantic content class or a single mutually exclusive
coding mode. For every declared finite candidate language, the encoder SHALL
minimize the complete packed program, event, route, checkpoint, final-Truth,
distortion, bounded-decoder-complexity, and seek-dependency cost.

An anonymous causal program MAY contain simultaneously active:

1. coherent partial or source-filter excitation;
2. deterministic bounded-inharmonic partial trajectories;
3. sparse transient events;
4. stochastic distribution and modulation laws;
5. persistent resonator, envelope, phase, and channel/room-route state;
6. immutable leaf Basis and bounded acyclic CompoundBasis definitions; and
7. exactly one final mixture-domain Truth.

The perfect-reconstruction analysis domain SHALL assign one primary owner to
every modeled coefficient or sample contribution before causal renderers are
summed. Per-lane exact correction streams are forbidden. The authoritative
Truth is computed once from the actual decoder-produced sum.

Timing, pitch, complex phase, gain, envelope, resonator, and route laws SHALL
remain independently addressable. The encoder MAY compose them under a shared
lifetime only when the complete decoder-produced candidate wins RDO. Internal
analysis, CUDA, transform, entropy-page, or checkpoint subdivisions SHALL NOT
reset persistent acoustic state.

The normative program SHALL carry no source, speaker, instrument, note,
speech, music, or noise name. Optional classifiers, source separators,
learned embeddings, fingerprints, and external AI MAY propose additional
columns, boundaries, or initial parameters. They SHALL NOT prune any candidate
from the declared deterministic search language and SHALL NOT decide syntax
admission.

The decoder SHALL execute only the fixed bounded integer ISA. It SHALL
validate the declared Basis bytes, emitter count, simultaneously active state,
expanded event count, grammar depth, operations per frame, workspace, and
checkpoint dependency before rendering. Arbitrary executable programs,
callbacks, shaders, transmitted neural networks, and per-sample neural
inference are forbidden.

Research admission requires actual independent pack and decode. Explained
energy, semantic confidence, separation quality, and analytic fit error are
proposal diagnostics only; none is a bitrate or quality result.

### 14.23 Theory-before-syntax and per-track Foundry learning

Before a material syntax or decoder-state proposal is admitted, its evidence
record SHALL contain: a formal signal model and limits; a current
primary-source prior-art review; bounded alternatives; decoder, memory,
security, seek, mobile, and ASIC consequences; a falsifiable byte/quality
budget; a kill gate; and long-first/short-second test manifests. Defect fixes
that restore already specified behavior do not require a new theory review.

Every material change SHALL also undergo an independent adversarial design
review. The evidence record SHALL include materially different alternatives,
attempted counterexamples, negative results, decoder and resource stress,
complete-byte accounting, explicit accepted/rejected/unresolved claims, and
resolution of every blocking finding before implementation or promotion.

A material step is the smallest independently falsifiable work package capable
of changing syntax, decoded samples or state, compatibility, an admitted
encoder/search/RDO/default, bounded resource or security behavior, a shipped
API/platform contract, evidence semantics, or a public claim. Tightly coupled
edits MAY remain one material step only while the frozen model, scope, bounds,
risks, kill gates, and ablation plan remain unchanged. A commit, source file,
function, test, or ordinary implementation phase is not inherently a material
step.

Before admitted implementation, the material step SHALL freeze its incumbent,
review materially different alternatives and current primary evidence, attempt
falsification, declare byte, quality, resource, compatibility and stopping
gates, and obtain a written binary GO from an independent auditor that did not
author the proposal. Unresolved blocking findings are NO-GO. Audit control
activities are not recursively material steps.

An encoder MAY train or adapt an unlabeled model on the complete input PCM.
Per-track learning MAY infer anonymous emitters, partial trajectories,
excitation, resonator and route state, stochastic laws, transient events, and
hierarchical motifs. Its authoritative objective SHALL include the actual
packed program, final-Truth payload, decoded distortion, and bounded resource
cost.

The trained Foundry state is not a decoder dependency. Only explicitly
admitted bounded Basis, laws, events, routes, checkpoints, and Truth are
carried. A filename, benchmark identity, content label, hand-authored event
map, cloud response, or unbounded learned network SHALL NOT be required for
decoding or released default selection.

### 14.24 Whole-track self-supervised causal compilation

The Foundry encoder MAY use the complete input recording to identify a
file-specific anonymous causal program. Its finite candidate language SHOULD
include overlapping complex partial trajectories, bounded inharmonic
partials, excitation and resonator state, transient events, stochastic laws,
immutable Basis memory, hierarchical gapped motifs, and cross-channel routes.
Analysis windows, accelerator tiles, batches, entropy pages, and checkpoints
SHALL NOT constrain the start, end, or return of an acoustic lifetime.

For a point-like coherent cause, the encoder SHOULD evaluate a vector state
whose partial frequencies obey
`f_k(t) = k * f_0(t) + delta_f_k(t)` and whose amplitude, phase, detuning,
shape, envelope, resonator, and route coordinates can evolve independently.
This state competes against independent inharmonic, transient, stochastic,
route, and direct-Truth explanations. Semantic classes are neither required
nor carried.

The authoritative training objective SHALL charge every packed Basis,
parameter, state law, event, route, checkpoint, entropy record, decoder
resource declaration, and the one final mixture Truth. Learned weights or
external model state not present in the bitstream SHALL NOT be treated as
free decoder knowledge.

The encoder SHALL preserve a direct-Truth candidate. A causal structure is
admissible only when its independently decoded complete file occupies the
rate/quality/resource Pareto frontier. Parameter-fit error, explained energy,
source-separation score, neural likelihood, and semantic confidence SHALL NOT
authorize admission.

Scalable search MAY use deterministic column generation and bounded beam
edits, but SHALL publish its finite candidate manifest, resource limits, and
stopping reason. Claims of unrestricted global optimality are forbidden.
Small declared subproblems SHOULD retain an exact enumeration oracle.

### 14.25 Multivoice causal Basis ledger

A causal Basis transport MAY represent up to the profile limit of anonymous
emitter ledgers and a bounded static output mix. Each ledger SHALL contain a
strictly time-ordered sequence of Basis trajectory events. Different ledgers
MAY overlap and MAY route to the same output channel.

The transport SHALL preserve exact onset, lifetime, Basis identifier, source
position, start and optional end source step, start and optional end gain, and
circularity state. Its validated lowering to the normative bounded DSP SHALL
be sample-identical to the uncompressed typed program.

Output count, emitter count, Basis memory, ledger count, expanded events,
matrix dimensions, operations, and workspace SHALL be validated before
allocation or rendering. This transport defines no source semantics and no
dynamic route law.

### 14.26 Global complex-partial flow

The primary coherent Foundry analysis SHALL NOT require a frame-local
fundamental-frequency decision to define an anonymous source. It SHOULD first
form a finite graph of sub-bin complex partial observations over the complete
input and evaluate continuous, birth, death, crossing, and bounded-gap
continuations.

Every selected partial trajectory SHALL remain representable independently.
The encoder MAY group trajectories under harmonic, bounded-inharmonic,
common-modulation, common-envelope, resonator, motif, or route laws only when
the grouped independently decoded complete candidate reaches the
rate/quality/resource Pareto frontier against those independent paths.

Phase SHALL be an authoritative trajectory coordinate. A continuous path SHALL
derive phase from its declared frequency law and SHALL signal a bounded phase
innovation or restart when required. A magnitude-only match SHALL NOT authorize
selection.

For multichannel input, a shared delay, gain, polarity, decay, or bounded
frequency-dependent transfer law SHOULD compete against independent channel
states. Neither route sharing nor a semantic source identity is mandatory.

### 14.27 Partial-path proposal scores

An encoder MAY retain several bounded partial-path proposal families. A
continuity ranker, an uncertainty-aware local-potential ranker, and a
frequency-stratified weak-line ranker SHOULD remain independent until their
finite top-K unions have been formed. One ranker SHALL NOT erase the candidates
of another ranker merely because their proxy scores use different objectives.

A local observation potential that has not been calibrated by decoded
residual deltas SHALL be identified as a dimensionless search heuristic, not
bits, entropy, rate, or Truth savings. It SHALL decrease with declared
uncertainty and leakage risk, and SHALL be zero when the lower-confidence
amplitude is non-positive. Window, resolution, detector-channel, and
coherent-gain normalization SHALL be declared.

Provisional program cost SHALL be reported separately from heuristic value.
Duplicate channel, aggregate, resolution, and sidelobe hypotheses SHALL carry
ownership conflicts and SHALL NOT be rewarded more than once in a selected
set. Fixed-point scores SHALL saturate and use deterministic lexicographic tie
breaks.

These path scores are encoder-side proposals only. They SHALL NOT authorize a
normative prediction, Basis, grouping, or stream record. Authoritative
selection still requires an independently packed and decoded candidate, its
one final Truth, complete bytes, decoded quality, and bounded resource cost.

### 14.28 Canonical peak proposals

A logarithmic band allocator SHALL NOT manufacture a coherent-partial
observation from the maximum value of a monotonic band boundary. An encoder
using spectral-peak proposals SHOULD first identify plateau-aware local maxima
over the complete positive-frequency detector spectrum, excluding DC and
Nyquist, and only then allocate each canonical peak bin to exactly one
half-open analysis band. A bin exactly on a boundary belongs to the upper
band.

Per-band resource limits MAY rank or omit canonical proposals after
allocation. SNR, prominence, leakage, and uncertainty MAY annotate and rank a
canonical candidate but SHALL NOT erase it before declared resource
allocation. Pruning SHALL report candidate-pool count, retained and discarded
candidate IDs, and the resource bound that caused it. A band containing no
genuine local maximum MAY emit no coherent partial; stochastic, convolutional,
direct-Basis, learned-proposer, and Truth alternatives remain available.

When two or more candidates are permitted per band, the allocation SHOULD
retain the deterministic union of a conservative-salience slot and an
independently ranked protected-line slot. A low-confidence magnitude proposal
MAY survive while its phase is forbidden from continuation cost.

Distinct genuine peaks inside the declared resolution interval SHALL be
retained as an unresolved equivalence group. No group member may be called an
authoritatively resolved partial, and the group SHALL NOT be collapsed to one
representative unless an independently specified and audited observation
hypothesis authorizes that operation.

### 14.29 Transactional analyzer failure precedence

The reference anonymous partial-path analyzer is non-normative encoder
infrastructure, but its public C ABI SHALL remain bounded and transactional.
Before fallible analysis it SHALL validate pointer/header/profile conditions
and atomically reserve the typed stage and commit events needed to publish one
diagnostic report.

Pointer/header/profile failures have absolute precedence through the reservation
transition. After that transition, malformed canonical input, missing or stale
preflight identity, and insufficient exact output capacity are semantic
checkpoints. Declared work and counted-memory limits are per-operation guards.
A semantic failure SHALL win when it is determinable before the next bounded
operation would exceed the caller declaration. Resource exhaustion SHALL win
when the bound is reached before that semantic predicate can be determined.
The analyzer MUST NOT use hidden work or memory to discover a later failure.

The required phase order is:

1. stack-only pointer/header/profile checks and typed report reservation;
2. bounded snapshot, canonicalization, and semantic relation validation;
3. missing expected-identity rejection on fill;
4. canonical named-field fingerprinting and stale-identity rejection;
5. exact pass-one solve and output-capacity rejection;
6. complete staging, typed payload-commit reservation, payload commit, and one
   report commit.

Non-success SHALL NOT modify path or entry payloads. Rows after the report
reservation transition MAY publish one diagnostic report with zero written
counts. Preflight and fill over identical logical input SHALL expose identical
canonical fingerprints.

### 14.30 Generation-safe analyzer state ownership

The reference partial-path analyzer SHALL identify every reclaimable state by
an `(index, generation)` pair. Reusing an index SHALL increment its non-zero
generation and every lookup SHALL reject a generation mismatch.

Only the arena may manufacture an owning state reference. Each live owner or
parent edge SHALL hold one checked reference and one pre-reserved typed release
event. Raw handles are non-owning borrows and SHALL NOT be convertible into an
owner without a checked retain operation.

A root state has length two. Before a child acquires its parent, the analyzer
SHALL validate parent occupancy and generation, child rank equal to parent rank
plus one, identical first observation, and child previous observation equal to
parent current observation. Failed creation/acquire SHALL roll back every
partial slot, parent reference, and reservation.

Zero-ref reclamation SHALL be iterative and deterministic. Generation or
refcount wrap, underflow, stale access, invalid rank/linkage, and free-list
corruption SHALL fail without aliasing another state or committing output. A
successful solver transaction SHALL leave no live arena state or outstanding
arena-owned release reservation.

### 14.31 Analyzer host/device memory provenance

The R-191 v3 memory fields are per-call historical high-water marks:

- `reserved_host_bytes` is the maximum outstanding byte count admitted by the
  caller's host profile before the upstream allocation outcome is known;
- `committed_host_bytes` is the maximum outstanding byte count backed by
  successful upstream allocations;
- `peak_live_host_bytes` is the maximum outstanding byte count made available
  to the analyzer.

Every report SHALL satisfy:

```text
reserved_host_bytes >= committed_host_bytes >= peak_live_host_bytes
```

An upstream allocation failure after profile admission MAY raise reserved
high-water bytes but SHALL NOT raise committed or live high-water bytes. Every
failed allocation SHALL roll current reservation back, and destruction SHALL
return current reserved, committed, and live host bytes to zero.

Every project-controlled dynamic allocation reachable from the R-190 or R-191
C ABI SHALL use the one checked counting resource. An implementation test SHALL
arm a global-allocation tripwire before the first ABI call; only the checked
upstream allocation/deallocation scope may temporarily permit a global
allocation. First-use lazy allocation outside that scope is non-conforming.

Page prepare, commit, cancel, and release transitions SHALL be checked. Their
typed work events use one immutable per-call work ceiling; later passes SHALL
NOT reinterpret already consumed work against a reduced ceiling.

The device fields use the corresponding reserved/committed/live high-water
law. A CPU path that makes no device, pinned-host, or managed-memory allocation
SHALL report all three device fields and all CUDA work events as exactly zero,
irrespective of a non-zero caller device ceiling. Device usage SHALL NOT be
estimated or fabricated.

### 14.32 Frozen-neural causal-capture research admission boundary

Status: **OWNER-ACCEPTED RESEARCH PRIORITY; NOT MAIN-0 SYNTAX**.

The highest-priority future-profile candidate is:

\[
\begin{aligned}
A_c &= MAFRender_c(State,Events,SourceStochastic),\\
M_c &= Capture_{\psi,c}(A)+MixtureStochastic_c,\\
N_c &= F_{\Theta}(Z_c,M_c,Q_c;\Delta),\\
Fidelity_c &= M_c+N_c+Truth_c.
\end{aligned}
\]

This clause defines the admission boundary for research. It does not allocate
an opcode, section, flag, ABI, profile, level, or model registry entry and does
not change any conforming Main-0 decoder.

Before a Frozen Neural Residual candidate can amend this specification, a
separate revision SHALL freeze:

- one finite integer graph and its canonical model ID and SHA-256;
- all weights, quantizers, tensor layouts, rounding, shifts, saturation,
  overflow, update, reset, and failure behavior;
- maximum model ROM, working memory, operations per output sample, startup,
  latency, page span, state, checkpoints, seek cost, and corruption span;
- model distribution and license without executable code, network access,
  downloaded graphs, cloud inference, or semantic decoder inputs;
- an independent portable decoder and byte-identical fallback to the incumbent
  direct-Truth syntax and decoded PCM;
- a complete byte ledger for model, Acoustic DNA, laws, events, Capture,
  stochastic/transient state, latent, Truth, container, alignment, index,
  integrity, checkpoints, and fallback;
- cross-platform deterministic hashes and actual-decoder quality evidence.

`F_Theta` SHALL receive only the paid latent `Z`, the already synthesized MAF
and Capture signal `M`, and bounded decoder-visible causal state `Q`. `Q` MAY
contain already decoded state/samples since the current independently
decodable page reset or complete checkpoint; it SHALL NOT contain future PCM,
encoder-only features, semantic labels, or hidden source observations. The
profile SHALL define exact reset, page, checkpoint, maximum-history, and state
transition behavior. Source-domain stochastic lanes SHALL be rendered before
Capture; separately owned mixture-domain stochastic lanes MAY be added after
Capture.

`Delta` Acoustic DNA and `Capture_psi` SHALL be paid payloads unless their exact
immutable values are in a finite registry frozen before held-out evaluation as
part of the declared decoder profile.
Moving samples or coefficients into either payload does not remove their byte,
memory, operation, startup, or distribution cost.

Every evaluation SHALL publish two ledgers. `complete Fidelity stream bytes`
includes every per-file container, model ID, Acoustic DNA, Capture, law, event,
stochastic/transient, latent, Truth, alignment, index, checkpoint, integrity,
and fallback byte. `decoder/system footprint` includes exact model ROM, code,
tables, distribution/download bytes, RAM, operations, startup, latency, energy
where measurable, and license. The installed-model footprint SHALL be reported
at `N=1` and at one predeclared deployment amortization `N`, using the same
convention for Opus. Any weight, adapter, Capture value, registry entry, or
table selected using an evaluation item SHALL instead be counted as per-file
payload. Post-hoc registry admission is forbidden.

The first admissible experiment SHALL be a conditional-entropy shadow
`P_Phi(TruthSymbol_i | bounded decoder-visible context)` that contains no
sample predictor and preserves incumbent decoded PCM bit for bit. A later
residual predictor SHALL
compete with direct Truth on every independently decodable page. The -40%
objective remains a **TARGET** until complete Resonith Fidelity stream bytes
are at
most 60% of a freshly swept maximum-effort official Opus frontier at no-worse
registered Fidelity quality through actual independent decoders.

#### 14.32.1 Fidelity Core and Restored Master isolation

Fidelity Core targets the input microphone PCM. It is the only output eligible
for lossless conformance, waveform fidelity, codec admission, or Opus
comparison.

A Restored Master or enhancement view SHALL be separately signalled, charged,
discardable, and user-switchable. Removing, disabling, rejecting, corrupting,
or failing to support it SHALL leave Fidelity bytes, decoded PCM, state,
references, entropy context, checkpoints, concealment, and future prediction
identical. Enhancement SHALL NOT be a Core reference and SHALL NOT compensate
for a Core regression.

From one mixture, a dry source, stem set, microphone transfer, room response,
or physical emitter is not generally identifiable. An objective restoration
claim therefore requires an independently acquired target not derived solely
from the same degraded PCM. Otherwise only labelled blinded preference or
usefulness MAY be reported.

#### 14.32.2 Persistent progress is not removal of observable ordering

A future candidate MAY replace repeated regular per-object timestamps with
persistent state, causal relations, progress laws, and sparse metric anchors.
It SHALL retain ordered output samples, the rational sample rate, exact event
ordering, sufficient seek/checkpoint state, and the hardware-facing output
counter. No conformance or compression claim may state that the codec is
literally time-free.

## 15. Security

Decoder MUST:

- validate all sizes, IDs, and ranges before allocation or commit;
- validate the filter-stability domain;
- prevent integer overflow;
- bound entropy operations;
- never execute code from the bitstream;
- follow a deterministic error path;
- reject any Atom that references an undefined or expired Basis.

## 16. Continuous evidence and release protocol

This clause governs official Resonith performance claims and project releases;
it does not add work to a conforming decoder.

Every material encoder, decoder, entropy, transport, Basis, allocation, or
playback milestone MUST:

1. rerun the pinned LibriSpeech `1272-128104-0000` speech reference, the
   eight-second Emotional piano reference, and the complete 400.773-second
   Mozart *Die Zauberflöte* overture;
2. rerun every one of the 16 pinned R-111 heterogeneous classes, making the
   union of three complete and 16 heterogeneous items the non-negotiable
   minimum architecture gate;
3. account for the complete `.resonith` file and a current official Opus
   anchor matched by complete Ogg bytes from the identical PCM16 input;
4. obtain evaluated PCM from the actual released decoders;
5. publish source, executable, configuration, version, commit, wall-time, byte,
   bitrate, hash, waveform, multi-resolution spectral, log-spectral, log-mel,
   harmonic, and speech-intelligibility diagnostics;
6. publish the inputs and listening files with their licenses and hashes,
   including results in which Resonith loses;
7. publish one row and an explicit candidate-pass, fallback, or failure status
   for each of the 19 items;
8. run every additional packet-loss, seek/reset, transient/pre-echo,
   stereo/spatial, latency, corruption, determinism, memory, throughput,
   mobile, or listening gate affected by the change;
9. keep perceptual claims conditional on controlled blinded listening.
10. retain one stable evidence-generation directory containing original,
    encoded Resonith, actual Resonith decode, encoded Opus, actual Opus decode,
    preceding Resonith, metrics, hashes, tools, and the tested Orkela package;
11. provide direct report links to every listening file and executable.

A subset run is a fast diagnostic only. It MUST NOT authorize a material
architecture conclusion, default change, version, general compression or
quality claim, or release.

Every released improvement MUST have a semantic version and an English
`CHANGELOG.md` entry linked to the evidence report. The entry MUST identify
measured improvements and regressions separately from targets or hypotheses.
Local artifacts and the corresponding public release MUST identify the same
version, source commit, filenames, and SHA-256 hashes.

Every coherent change synchronized to an external repository SHALL be
recoverable through an English `CHANGELOG.md` entry, a stable R-decision or
evidence-generation identifier, the exact validation result, and an updated
R-204 checkpoint containing the state of all 63 stable steps. A mixed worktree
SHALL be staged by explicit path; unrelated or generated residue SHALL NOT be
silently included. Experimental checkpoints are identified by immutable commit
SHA plus R-number. `VERSION` SHALL change only for an admitted implementation
generation or release. Commit or push success alone SHALL NOT imply evidence
admission, compatibility, release, or a quality/compression claim.

A normative syntax or decoder-behavior change MUST declare bitstream and ABI
compatibility and increment the appropriate version. An unversioned change
without reproducible before/after evidence remains an experiment and MUST NOT
be presented as a released improvement.

For project execution, every diagnostic, architecture gate, alpha, beta,
release candidate, and player-integration result is a checkpoint rather than
a terminal state while a dependency-ready Resonith 1.0 item remains. Focused
validation SHALL guide edits inside one reviewed experimental generation. No
candidate becomes an accepted improvement, admitted generation, default,
version, release, or public improvement claim until the complete R-118,
maximum-effort Opus, actual-decoder, affected platform, listening, resource,
security and Orkela acceptance gates pass and their comparative report is
published. Each gate SHALL state the risk it controls and the decision enabled
by a pass. The authoritative completion order is recorded in R-194 through
R-196, R-204, and `docs/20_LSPF_MASTER_EXECUTION_PLAN.md`.

The complete derived operational view SHALL be panel `R204-63-V1` in
`docs/23_CONTINUOUS_63_STEP_EXECUTION_PANEL.md`, SHA-256
`6b2d1e21436e22231538d1b362657375c3699892b5290d17843ae025f510684e`.
Its 63 stable IDs SHALL remain durably restorable and SHALL NOT be silently
shortened, regrouped, renumbered, reordered, or reconstructed from memory. The
panel does not override the canonical plan, accepted decisions, dependencies,
quarantines, audits, kill gates, safety, or authority. While continuous
execution remains owner-authorized, a passing subtask is a checkpoint rather
than project completion and execution proceeds to the earliest
dependency-ready, safe, in-scope item. Continuation does not expand authority
or authorize an external push, publication, release, paid service, credential
use, destructive action, or unrelated work.

Every pause, blocker, or execution-boundary yield SHALL update the durable
R-204 checkpoint with all 63 states, repository and evidence identities, the
active generation, blocker, clearance condition, invalidation conditions, and
next safe action. Any clear owner stop, pause, wait, reprioritization,
supersession, or scope reduction controls. Mandatory audit NO-GO, evidence
drift, irreproducibility, missing authority or dependency, and safety,
integrity, privacy, legal, host, storage, compute, or cost risk SHALL fail
closed. A NO-GO blocks promotion and dependent work but does not prohibit
separately authorized remediation.

Every change to the codec algorithm SHALL define a new evidence generation and
SHALL execute the complete versioned registered-music manifest before another
algorithm generation begins. For every music item, the report SHALL compare
the actual decoded challenger against both the actual decoded immediately
preceding Resonith generation and the current maximum-effort official Opus
anchor encoded from identical source PCM.

The English human-readable and machine-readable reports SHALL publish complete
file bytes, bitrate, all applicable objective quality, log-spectral, phase,
transient and channel/stereo metrics, encode/decode wall time, CPU/GPU,
peak-memory, source/stream/decoded hashes, commands, tool versions, fallbacks,
losses, wins and regressions per file and in aggregate. The original, encoded
alternatives and decoded evaluation signals SHALL remain in the generation
evidence directory.

In this section, publishing a report means producing and retaining the local
project evidence artifact. External publication or release requires separate
authority.

The registered-music manifest SHALL contain every project-pinned music file
available to the generation, including all short/long and structural classes.
A selected three-file subset SHALL NOT satisfy this gate. A mechanical
implementation refactor MAY omit recompression only when identical bitstream
and decoded PCM are proven.

The complete operational procedure is defined by
[`docs/15_CONTINUOUS_EVIDENCE.md`](../docs/15_CONTINUOUS_EVIDENCE.md).

### 16.1 Minimal sufficient evidence and anti-recursion

Every official evidence gate SHALL begin with a claim ledger. Each proposed
test SHALL identify an existing production claim or publicly observable
behavior, the risk it controls, identity-current evidence already available,
the expected result, and the decision caused by failure. A test without this
mapping SHALL NOT be admitted.

An implementation SHALL reuse current public-ABI, conformance, comparison,
security, release, and platform gates before creating new evidence
infrastructure. Their source, binary, command, toolchain, and input identities
SHALL match the production version under test. A new harness requires a written
public-observability gap that the retained gates cannot cover.

An official gate SHALL NOT introduce a private or test-only ABI, semantic
backdoor, friend-access hook, patched production binary, or a harness whose
sole purpose is validating another harness. Independent hashes, schema
validation, and repeated execution through the public production interface are
terminal evidence-integrity checks; they SHALL NOT create another meta-gate.

Before implementation, the gate SHALL freeze one cumulative budget covering
human-authored and generated files and lines, runtime, peak memory, retained
storage, CI/device/cloud/API cost, and remediation iterations. Splitting work
across files, processes, names, generations, or harnesses SHALL NOT reset the
budget or remediation count. Every numeric case or repetition count SHALL have
a structural-coverage, boundary, mutation, convergence, statistical, or
defect-detection rationale; an unexplained round count is not an admission
requirement.

Direct structural evidence through the public ABI SHOULD be preferred when it
observes the claimed property. It SHALL NOT replace mandatory runtime,
concurrency, security, compatibility, release, or platform execution when the
property is observable only there.

A gate passes only when its claim ledger is completely covered within the
frozen budget, its result is reproducible, and every artifact is bound to the
exact production identity. The first budget breach or first remediation MAY
authorize one bounded redesign. A repeated breach or a second remediation
cycle for the same claim SHALL stop the gate for independent redesign or scope
reduction; renaming the work does not create a new first attempt. Negative
research evidence blocks only explicitly dependent claims.

This clause SHALL NOT weaken the R-198 registered-music comparisons or any
mandatory release, security, compatibility, resource, or platform gate.

## 17. Open items

- final record packing outside LiftPack-1;
- adaptive entropy contexts beyond LiftPack-1;
- exact PRNG construction;
- exact CIBS-0 graph, weights, quantizers, Basis hash and model package;
- additional lifting kernels beyond LiftPack-1;
- sample formats and channel layouts;
- fixed-point precisions;
- stability domains;
- exact profile/level limits;
- promotion of the prospective `LPS1` packet sequence and FEC;
- MUSHRA conformance corpus;
- reference encoder/decoder;
- container mappings.

No open item changes the accepted semantic spine without a new entry in
`docs/06_DECISION_LOG.md`.
