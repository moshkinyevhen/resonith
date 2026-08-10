#ifndef RESONITH_TRANSIENT_SPARSE_H
#define RESONITH_TRANSIENT_SPARSE_H

#include <stddef.h>
#include <stdint.h>

#include "resonith/maf.h"
#include "resonith/status.h"

#ifdef __cplusplus
extern "C" {
#endif

enum {
    RESONITH_TSE1_HEADER_BYTES = 40,
    RESONITH_TSE1_RECORD_BYTES = 20,
    RESONITH_TSE1_MAX_CHANNELS = 8,
    RESONITH_TSE1_MAX_EVENTS = 4096,
    RESONITH_TSE1_MAX_COEFFICIENTS = 131072,
    RESONITH_TSE1_MAX_SUPPORT_SAMPLES = 2097152,
    RESONITH_TSE1_MAX_PAYLOAD_BYTES = 2097152,
    RESONITH_TSE1_MAX_SUPPORT = 512,
    RESONITH_TSE1_MAX_COEFFICIENTS_PER_EVENT = 128
};

typedef struct resonith_tse1_inspection {
    uint32_t total_frames;
    uint32_t sample_rate;
    uint32_t event_count;
    uint32_t coefficient_count;
    uint32_t support_sample_count;
    uint32_t payload_bytes;
    uint64_t resource_score;
    uint16_t channels;
    uint16_t reserved;
} resonith_tse1_inspection;

/* Runtime-only index into the caller-owned consecutive PCM16 event bank. */
typedef struct resonith_tse1_event_index {
    uint32_t onset;
    uint32_t bank_offset;
    uint16_t support;
    uint8_t channel;
    uint8_t reserved;
} resonith_tse1_event_index;

/* Validated persistent callback state over caller-owned immutable storage. */
typedef struct resonith_tse1_session {
    const int16_t* bank;
    const resonith_tse1_event_index* index;
    size_t bank_samples;
    size_t event_count;
    uint32_t total_frames;
    uint32_t channel_begin[RESONITH_TSE1_MAX_CHANNELS];
    uint32_t channel_end[RESONITH_TSE1_MAX_CHANNELS];
    uint16_t channels;
    uint16_t reserved;
} resonith_tse1_session;

/* Allocation-free full grammar, checksum, arithmetic and profile validation. */
RESONITH_API resonith_status resonith_tse1_inspect(
    const uint8_t* data,
    size_t size,
    resonith_tse1_inspection* inspection
);

/*
 * Transactionally expands canonical records into caller-owned persistent
 * storage. Bank, index and budget are unchanged on every failure.
 */
RESONITH_API resonith_status resonith_tse1_expand(
    const uint8_t* data,
    size_t size,
    int16_t* bank,
    size_t bank_capacity_samples,
    resonith_tse1_event_index* index,
    size_t index_capacity,
    resonith_maf_operation_budget* budget
);

/* Validates immutable runtime storage once, before entering playback. */
RESONITH_API resonith_status resonith_tse1_session_open(
    const int16_t* bank,
    size_t bank_samples,
    const resonith_tse1_event_index* index,
    size_t event_count,
    uint32_t total_frames,
    uint16_t channels,
    resonith_tse1_session* session
);

/* Adds intersecting persistent events without parse, transform or allocation. */
RESONITH_API resonith_status resonith_tse1_session_mix(
    const resonith_tse1_session* session,
    uint32_t start_frame,
    size_t frame_count,
    int16_t* frame_major_pcm,
    size_t pcm_capacity_samples
);

#ifdef __cplusplus
}
#endif

#endif
