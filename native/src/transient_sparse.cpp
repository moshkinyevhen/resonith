#include "resonith/transient_sparse.h"

#include "integrity.h"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <limits>

namespace {

constexpr std::uint32_t kMaximumCoefficientMagnitude = 8388607U;

std::uint16_t read_u16(const std::uint8_t* source) noexcept {
    return static_cast<std::uint16_t>(source[0])
        | static_cast<std::uint16_t>(source[1] << 8U);
}

std::uint32_t read_u32(const std::uint8_t* source) noexcept {
    return static_cast<std::uint32_t>(source[0])
        | (static_cast<std::uint32_t>(source[1]) << 8U)
        | (static_cast<std::uint32_t>(source[2]) << 16U)
        | (static_cast<std::uint32_t>(source[3]) << 24U);
}

bool add_u64(std::uint64_t left, std::uint64_t right,
             std::uint64_t& result) noexcept {
    if (right > std::numeric_limits<std::uint64_t>::max() - left) return false;
    result = left + right;
    return true;
}

bool multiply_u64(std::uint64_t left, std::uint64_t right,
                  std::uint64_t& result) noexcept {
    if (left != 0U && right > std::numeric_limits<std::uint64_t>::max() / left) {
        return false;
    }
    result = left * right;
    return true;
}

bool byte_ranges_overlap(const void* left, std::size_t left_size,
                         const void* right, std::size_t right_size) noexcept {
    if (left_size == 0U || right_size == 0U) return false;
    const auto a = reinterpret_cast<std::uintptr_t>(left);
    const auto b = reinterpret_cast<std::uintptr_t>(right);
    const auto limit = std::numeric_limits<std::uintptr_t>::max();
    if (left_size > limit - a || right_size > limit - b) return true;
    return a < b + right_size && b < a + left_size;
}

std::int64_t floor_divide_two(std::int64_t value) noexcept {
    if (value >= 0) return value / 2;
    const std::uint64_t magnitude = static_cast<std::uint64_t>(-(value + 1)) + 1U;
    return -static_cast<std::int64_t>((magnitude + 1U) / 2U);
}

struct Header {
    std::uint32_t frames{};
    std::uint32_t sample_rate{};
    std::uint32_t events{};
    std::uint32_t coefficients{};
    std::uint32_t supports{};
    std::uint32_t payload_bytes{};
    std::uint16_t channels{};
};

struct Record {
    std::uint32_t onset{};
    std::uint32_t support{};
    std::uint32_t step{};
    std::uint32_t coefficient_count{};
    std::uint32_t record_bytes{};
    std::uint8_t channel{};
    std::array<std::uint16_t, RESONITH_TSE1_MAX_COEFFICIENTS_PER_EVENT> positions{};
    std::array<std::int32_t, RESONITH_TSE1_MAX_COEFFICIENTS_PER_EVENT> values{};
};

resonith_status parse_header(const std::uint8_t* data, std::size_t size,
                             Header& header) noexcept {
    if (data == nullptr) return RESONITH_STATUS_INVALID_ARGUMENT;
    if (size < RESONITH_TSE1_HEADER_BYTES) return RESONITH_STATUS_TRUNCATED;
    if (!std::equal(data, data + 4U, "TSE1")) return RESONITH_STATUS_BAD_MAGIC;
    if (data[4] != 1U) return RESONITH_STATUS_UNSUPPORTED_VERSION;
    if (data[5] != 0U || read_u16(data + 6U) != RESONITH_TSE1_HEADER_BYTES
        || read_u16(data + 18U) != 0U) {
        return RESONITH_STATUS_MALFORMED;
    }
    header.frames = read_u32(data + 8U);
    header.sample_rate = read_u32(data + 12U);
    header.channels = read_u16(data + 16U);
    header.events = read_u32(data + 20U);
    header.coefficients = read_u32(data + 24U);
    header.supports = read_u32(data + 28U);
    header.payload_bytes = read_u32(data + 32U);
    if (header.frames == 0U || header.sample_rate < 8000U
        || header.sample_rate > 48000U || header.channels == 0U
        || header.channels > RESONITH_TSE1_MAX_CHANNELS) {
        return RESONITH_STATUS_MALFORMED;
    }
    if (header.events == 0U || header.events > RESONITH_TSE1_MAX_EVENTS
        || header.coefficients == 0U
        || header.coefficients > RESONITH_TSE1_MAX_COEFFICIENTS
        || header.supports == 0U
        || header.supports > RESONITH_TSE1_MAX_SUPPORT_SAMPLES
        || header.payload_bytes > RESONITH_TSE1_MAX_PAYLOAD_BYTES) {
        return RESONITH_STATUS_PROFILE_BOUND;
    }
    if (header.payload_bytes != size) {
        return header.payload_bytes > size
            ? RESONITH_STATUS_TRUNCATED : RESONITH_STATUS_MALFORMED;
    }
    if (resonith::internal::crc32(
            data + RESONITH_TSE1_HEADER_BYTES,
            size - RESONITH_TSE1_HEADER_BYTES) != read_u32(data + 36U)) {
        return RESONITH_STATUS_CHECKSUM_MISMATCH;
    }
    return RESONITH_STATUS_OK;
}

bool lexicographically_less(const Record& left, const Record& right) noexcept {
    const auto left_positions_end = left.positions.begin() + left.coefficient_count;
    const auto right_positions_end = right.positions.begin() + right.coefficient_count;
    if (std::lexicographical_compare(
            left.positions.begin(), left_positions_end,
            right.positions.begin(), right_positions_end)) return true;
    if (!std::equal(left.positions.begin(), left_positions_end,
                    right.positions.begin(), right_positions_end)) return false;
    return std::lexicographical_compare(
        left.values.begin(), left.values.begin() + left.coefficient_count,
        right.values.begin(), right.values.begin() + right.coefficient_count);
}

bool record_key_less(const Record& left, const Record& right) noexcept {
    if (left.channel != right.channel) return left.channel < right.channel;
    if (left.onset != right.onset) return left.onset < right.onset;
    if (left.support != right.support) return left.support < right.support;
    if (left.step != right.step) return left.step < right.step;
    return lexicographically_less(left, right);
}

resonith_status parse_uleb128(const std::uint8_t* data, std::size_t size,
                              std::size_t& cursor, std::int32_t& value) noexcept {
    std::uint32_t encoded = 0U;
    std::uint32_t shift = 0U;
    std::uint32_t groups = 0U;
    std::uint8_t final_payload = 0U;
    while (true) {
        if (cursor >= size) return RESONITH_STATUS_TRUNCATED;
        if (groups == 4U || shift >= 32U) return RESONITH_STATUS_MALFORMED;
        const std::uint8_t octet = data[cursor++];
        const std::uint32_t payload = octet & 0x7fU;
        if (payload > (0x00ff'ffffU >> shift)) return RESONITH_STATUS_MALFORMED;
        encoded |= payload << shift;
        final_payload = static_cast<std::uint8_t>(payload);
        ++groups;
        if ((octet & 0x80U) == 0U) break;
        shift += 7U;
    }
    if (groups > 1U && final_payload == 0U) return RESONITH_STATUS_MALFORMED;
    const std::uint32_t magnitude = (encoded >> 1U) + (encoded & 1U);
    if (magnitude == 0U || magnitude > kMaximumCoefficientMagnitude) {
        return RESONITH_STATUS_MALFORMED;
    }
    value = (encoded & 1U) == 0U
        ? static_cast<std::int32_t>(magnitude)
        : -static_cast<std::int32_t>(magnitude);
    return RESONITH_STATUS_OK;
}

resonith_status parse_record(const std::uint8_t* data, std::size_t size,
                             std::size_t offset, const Header& header,
                             Record& record) noexcept {
    if (offset > size || size - offset < RESONITH_TSE1_RECORD_BYTES) {
        return RESONITH_STATUS_TRUNCATED;
    }
    const std::uint8_t* source = data + offset;
    const std::uint8_t support_log2 = source[1];
    const std::uint8_t step_log2 = source[2];
    const std::uint8_t position_width = source[3];
    if (source[0] >= header.channels || support_log2 < 5U || support_log2 > 9U
        || step_log2 > 8U || position_width != support_log2
        || read_u16(source + 18U) != 0U) {
        return RESONITH_STATUS_MALFORMED;
    }
    record.channel = source[0];
    record.support = 1U << support_log2;
    record.step = 1U << step_log2;
    record.onset = read_u32(source + 4U);
    record.coefficient_count = read_u16(source + 8U);
    const std::uint32_t position_bits = read_u16(source + 10U);
    const std::uint32_t position_bytes = read_u16(source + 12U);
    const std::uint32_t value_bytes = read_u16(source + 14U);
    record.record_bytes = read_u16(source + 16U);
    const std::uint64_t onset_end = static_cast<std::uint64_t>(record.onset)
        + record.support;
    if (onset_end > header.frames || record.coefficient_count == 0U
        || record.coefficient_count > record.support
        || record.coefficient_count > RESONITH_TSE1_MAX_COEFFICIENTS_PER_EVENT
        || position_bits != record.coefficient_count * position_width
        || position_bytes != (position_bits + 7U) / 8U
        || record.record_bytes != RESONITH_TSE1_RECORD_BYTES
            + position_bytes + value_bytes) {
        return RESONITH_STATUS_MALFORMED;
    }
    if (record.record_bytes > size - offset) return RESONITH_STATUS_TRUNCATED;

    const std::uint8_t* packed_positions = source + RESONITH_TSE1_RECORD_BYTES;
    for (std::uint32_t item = 0; item < record.coefficient_count; ++item) {
        const std::uint32_t bit = item * position_width;
        std::uint32_t packed = 0U;
        for (std::uint32_t index = 0; index < 3U && bit / 8U + index < position_bytes;
             ++index) {
            packed |= static_cast<std::uint32_t>(packed_positions[bit / 8U + index])
                << (8U * index);
        }
        const std::uint32_t position = (packed >> (bit & 7U))
            & ((1U << position_width) - 1U);
        if (position >= record.support
            || (item != 0U && position <= record.positions[item - 1U])) {
            return RESONITH_STATUS_MALFORMED;
        }
        record.positions[item] = static_cast<std::uint16_t>(position);
    }
    if ((position_bits & 7U) != 0U) {
        const std::uint8_t used_mask = static_cast<std::uint8_t>(
            (1U << (position_bits & 7U)) - 1U);
        if ((packed_positions[position_bytes - 1U] & ~used_mask) != 0U) {
            return RESONITH_STATUS_MALFORMED;
        }
    }
    std::size_t value_cursor = offset + RESONITH_TSE1_RECORD_BYTES + position_bytes;
    const std::size_t value_end = value_cursor + value_bytes;
    for (std::uint32_t item = 0; item < record.coefficient_count; ++item) {
        resonith_status status = parse_uleb128(data, value_end, value_cursor,
                                               record.values[item]);
        if (status != RESONITH_STATUS_OK) return status;
    }
    if (value_cursor != value_end) return RESONITH_STATUS_MALFORMED;
    return RESONITH_STATUS_OK;
}

resonith_status expand_record(const Record& record,
                              std::array<std::int64_t, RESONITH_TSE1_MAX_SUPPORT>& values,
                              std::array<std::int64_t, RESONITH_TSE1_MAX_SUPPORT>& scratch,
                              int16_t* destination) noexcept {
    values.fill(0);
    for (std::uint32_t item = 0; item < record.coefficient_count; ++item) {
        values[record.positions[item]] = static_cast<std::int64_t>(record.values[item])
            * record.step;
    }
    std::uint32_t active = 1U;
    while (active < record.support) {
        for (std::uint32_t item = 0; item < active; ++item) {
            const std::int64_t low = values[item];
            const std::int64_t difference = values[active + item];
            const std::int64_t even = low - floor_divide_two(difference);
            const std::int64_t odd = difference + even;
            if (even < -(1LL << 47U) || even > (1LL << 47U)
                || odd < -(1LL << 47U) || odd > (1LL << 47U)) {
                return RESONITH_STATUS_PROFILE_BOUND;
            }
            scratch[2U * item] = even;
            scratch[2U * item + 1U] = odd;
        }
        std::copy_n(scratch.begin(), 2U * active, values.begin());
        active *= 2U;
    }
    for (std::uint32_t item = 0; item < record.support; ++item) {
        if (values[item] < -32768 || values[item] > 32767) {
            return RESONITH_STATUS_PROFILE_BOUND;
        }
        if (destination != nullptr) {
            destination[item] = static_cast<std::int16_t>(values[item]);
        }
    }
    return RESONITH_STATUS_OK;
}

resonith_status walk(const std::uint8_t* data, std::size_t size,
                     Header& header, resonith_tse1_inspection& inspection,
                     int16_t* bank, resonith_tse1_event_index* index) noexcept {
    resonith_status status = parse_header(data, size, header);
    if (status != RESONITH_STATUS_OK) return status;
    std::size_t offset = RESONITH_TSE1_HEADER_BYTES;
    std::uint64_t coefficient_sum = 0U, support_sum = 0U, score = 0U;
    std::uint32_t bank_offset = 0U;
    Record previous{};
    bool have_previous = false;
    std::array<std::int64_t, RESONITH_TSE1_MAX_SUPPORT> values{};
    std::array<std::int64_t, RESONITH_TSE1_MAX_SUPPORT> scratch{};
    for (std::uint32_t event = 0; event < header.events; ++event) {
        Record record{};
        status = parse_record(data, size, offset, header, record);
        if (status != RESONITH_STATUS_OK) return status;
        if (have_previous) {
            if (record_key_less(record, previous)) return RESONITH_STATUS_MALFORMED;
            if (record.channel == previous.channel
                && static_cast<std::uint64_t>(previous.onset) + previous.support
                    > record.onset) {
                return RESONITH_STATUS_MALFORMED;
            }
        }
        status = expand_record(record, values, scratch,
                               bank == nullptr ? nullptr : bank + bank_offset);
        if (status != RESONITH_STATUS_OK) return status;
        if (index != nullptr) {
            index[event] = resonith_tse1_event_index{
                record.onset, bank_offset, static_cast<std::uint16_t>(record.support),
                record.channel, 0U};
        }
        std::uint64_t item_score = 0U;
        if (!add_u64(coefficient_sum, record.coefficient_count, coefficient_sum)
            || !add_u64(support_sum, record.support, support_sum)
            || !multiply_u64(record.support, 12U, item_score)
            || !add_u64(item_score, record.coefficient_count, item_score)
            || !add_u64(score, item_score, score)) {
            return RESONITH_STATUS_PROFILE_BOUND;
        }
        bank_offset += record.support;
        offset += record.record_bytes;
        previous = record;
        have_previous = true;
    }
    if (offset != size || coefficient_sum != header.coefficients
        || support_sum != header.supports
        || coefficient_sum > RESONITH_TSE1_MAX_COEFFICIENTS
        || support_sum > RESONITH_TSE1_MAX_SUPPORT_SAMPLES) {
        return RESONITH_STATUS_MALFORMED;
    }
    inspection = resonith_tse1_inspection{
        header.frames, header.sample_rate, header.events, header.coefficients,
        header.supports, header.payload_bytes, score, header.channels, 0U};
    return RESONITH_STATUS_OK;
}

std::int16_t saturate_pcm16(std::int32_t value) noexcept {
    return static_cast<std::int16_t>(std::clamp(value, -32768, 32767));
}

}  // namespace

extern "C" resonith_status resonith_tse1_inspect(
    const std::uint8_t* data, std::size_t size,
    resonith_tse1_inspection* inspection) {
    if (inspection == nullptr) return RESONITH_STATUS_INVALID_ARGUMENT;
    Header header{};
    resonith_tse1_inspection result{};
    const resonith_status status = walk(data, size, header, result, nullptr, nullptr);
    if (status == RESONITH_STATUS_OK) *inspection = result;
    return status;
}

extern "C" resonith_status resonith_tse1_expand(
    const std::uint8_t* data, std::size_t size, std::int16_t* bank,
    std::size_t bank_capacity_samples, resonith_tse1_event_index* index,
    std::size_t index_capacity, resonith_maf_operation_budget* budget) {
    if (bank == nullptr || index == nullptr || budget == nullptr) {
        return RESONITH_STATUS_INVALID_ARGUMENT;
    }
    Header header{};
    resonith_tse1_inspection inspection{};
    resonith_status status = walk(data, size, header, inspection, nullptr, nullptr);
    if (status != RESONITH_STATUS_OK) return status;
    if (bank_capacity_samples < inspection.support_sample_count
        || index_capacity < inspection.event_count) {
        return RESONITH_STATUS_OUTPUT_TOO_SMALL;
    }
    std::uint64_t bank_bytes64 = 0U, index_bytes64 = 0U;
    if (!multiply_u64(inspection.support_sample_count, sizeof(std::int16_t), bank_bytes64)
        || !multiply_u64(inspection.event_count, sizeof(resonith_tse1_event_index),
                         index_bytes64)
        || bank_bytes64 > std::numeric_limits<std::size_t>::max()
        || index_bytes64 > std::numeric_limits<std::size_t>::max()) {
        return RESONITH_STATUS_PROFILE_BOUND;
    }
    const auto bank_bytes = static_cast<std::size_t>(bank_bytes64);
    const auto index_bytes = static_cast<std::size_t>(index_bytes64);
    if (byte_ranges_overlap(data, size, bank, bank_bytes)
        || byte_ranges_overlap(data, size, index, index_bytes)
        || byte_ranges_overlap(data, size, budget, sizeof(*budget))
        || byte_ranges_overlap(bank, bank_bytes, index, index_bytes)
        || byte_ranges_overlap(bank, bank_bytes, budget, sizeof(*budget))
        || byte_ranges_overlap(index, index_bytes, budget, sizeof(*budget))) {
        return RESONITH_STATUS_INVALID_ARGUMENT;
    }
    if (budget->remaining < inspection.resource_score) {
        return RESONITH_STATUS_PROFILE_BOUND;
    }
    resonith_tse1_inspection second{};
    status = walk(data, size, header, second, bank, index);
    if (status != RESONITH_STATUS_OK) return status;
    budget->remaining -= inspection.resource_score;
    return RESONITH_STATUS_OK;
}

extern "C" resonith_status resonith_tse1_session_open(
    const std::int16_t* bank, std::size_t bank_samples,
    const resonith_tse1_event_index* index, std::size_t event_count,
    std::uint32_t total_frames, std::uint16_t channels,
    resonith_tse1_session* session) {
    if (bank == nullptr || index == nullptr || session == nullptr
        || total_frames == 0U || channels == 0U
        || channels > RESONITH_TSE1_MAX_CHANNELS || event_count == 0U
        || event_count > RESONITH_TSE1_MAX_EVENTS) {
        return RESONITH_STATUS_INVALID_ARGUMENT;
    }
    std::uint64_t bank_bytes64 = 0U, index_bytes64 = 0U;
    if (!multiply_u64(bank_samples, sizeof(std::int16_t), bank_bytes64)
        || !multiply_u64(event_count, sizeof(resonith_tse1_event_index), index_bytes64)
        || bank_bytes64 > std::numeric_limits<std::size_t>::max()
        || index_bytes64 > std::numeric_limits<std::size_t>::max()) {
        return RESONITH_STATUS_PROFILE_BOUND;
    }
    if (byte_ranges_overlap(bank, static_cast<std::size_t>(bank_bytes64),
                            index, static_cast<std::size_t>(index_bytes64))
        || byte_ranges_overlap(bank, static_cast<std::size_t>(bank_bytes64),
                               session, sizeof(*session))
        || byte_ranges_overlap(index, static_cast<std::size_t>(index_bytes64),
                               session, sizeof(*session))) {
        return RESONITH_STATUS_INVALID_ARGUMENT;
    }
    resonith_tse1_session candidate{};
    candidate.bank = bank;
    candidate.index = index;
    candidate.bank_samples = bank_samples;
    candidate.event_count = event_count;
    candidate.total_frames = total_frames;
    candidate.channels = channels;
    std::fill_n(candidate.channel_begin, RESONITH_TSE1_MAX_CHANNELS,
                static_cast<std::uint32_t>(event_count));
    std::fill_n(candidate.channel_end, RESONITH_TSE1_MAX_CHANNELS,
                static_cast<std::uint32_t>(event_count));
    std::uint8_t previous_channel = 0U;
    std::uint64_t previous_end = 0U, expected_bank_offset = 0U;
    for (std::size_t item = 0; item < event_count; ++item) {
        const auto& event = index[item];
        const std::uint64_t bank_end = static_cast<std::uint64_t>(event.bank_offset)
            + event.support;
        const std::uint64_t event_end = static_cast<std::uint64_t>(event.onset)
            + event.support;
        if (event.channel >= channels || event.reserved != 0U || event.support < 32U
            || event.support > RESONITH_TSE1_MAX_SUPPORT
            || (event.support & (event.support - 1U)) != 0U
            || event.bank_offset != expected_bank_offset || bank_end > bank_samples
            || event_end > total_frames
            || (item != 0U && (event.channel < previous_channel
                || (event.channel == previous_channel && event.onset < previous_end)))) {
            return RESONITH_STATUS_MALFORMED;
        }
        if (candidate.channel_begin[event.channel] == event_count) {
            candidate.channel_begin[event.channel] = static_cast<std::uint32_t>(item);
        }
        candidate.channel_end[event.channel] = static_cast<std::uint32_t>(item + 1U);
        previous_channel = event.channel;
        previous_end = event_end;
        expected_bank_offset = bank_end;
    }
    if (expected_bank_offset != bank_samples) return RESONITH_STATUS_MALFORMED;
    *session = candidate;
    return RESONITH_STATUS_OK;
}

extern "C" resonith_status resonith_tse1_session_mix(
    const resonith_tse1_session* session, std::uint32_t start_frame,
    std::size_t frame_count, std::int16_t* frame_major_pcm,
    std::size_t pcm_capacity_samples) {
    if (session == nullptr || frame_major_pcm == nullptr || session->bank == nullptr
        || session->index == nullptr || session->channels == 0U
        || session->channels > RESONITH_TSE1_MAX_CHANNELS
        || session->event_count == 0U || session->reserved != 0U) {
        return RESONITH_STATUS_INVALID_ARGUMENT;
    }
    std::uint64_t required64 = 0U, pcm_bytes64 = 0U;
    const std::uint64_t request_end = static_cast<std::uint64_t>(start_frame)
        + frame_count;
    if (!multiply_u64(frame_count, session->channels, required64)
        || !multiply_u64(required64, sizeof(std::int16_t), pcm_bytes64)
        || required64 > pcm_capacity_samples || request_end > session->total_frames
        || pcm_bytes64 > std::numeric_limits<std::size_t>::max()) {
        return RESONITH_STATUS_OUTPUT_TOO_SMALL;
    }
    const auto pcm_bytes = static_cast<std::size_t>(pcm_bytes64);
    if (byte_ranges_overlap(session->bank,
                            session->bank_samples * sizeof(std::int16_t),
                            frame_major_pcm, pcm_bytes)
        || byte_ranges_overlap(session->index,
                               session->event_count * sizeof(resonith_tse1_event_index),
                               frame_major_pcm, pcm_bytes)) {
        return RESONITH_STATUS_INVALID_ARGUMENT;
    }
    for (std::uint16_t channel = 0; channel < session->channels; ++channel) {
        const std::uint32_t begin_offset = session->channel_begin[channel];
        const std::uint32_t end_offset = session->channel_end[channel];
        if (begin_offset == session->event_count) continue;
        const auto* channel_begin = session->index + begin_offset;
        const auto* channel_end = session->index + end_offset;
        auto event = std::lower_bound(
            channel_begin, channel_end, start_frame,
            [](const resonith_tse1_event_index& candidate, std::uint32_t value) {
                return candidate.onset < value;
            });
        if (event != channel_begin) {
            const auto prior = event - 1;
            if (static_cast<std::uint64_t>(prior->onset) + prior->support > start_frame) {
                event = prior;
            }
        }
        for (; event != channel_end && event->onset < request_end; ++event) {
            const std::uint64_t event_end = static_cast<std::uint64_t>(event->onset)
                + event->support;
            const std::uint64_t overlap_start = std::max<std::uint64_t>(
                start_frame, event->onset);
            const std::uint64_t overlap_end = std::min(request_end, event_end);
            for (std::uint64_t frame = overlap_start; frame < overlap_end; ++frame) {
                const std::size_t output_offset = static_cast<std::size_t>(
                    (frame - start_frame) * session->channels + channel);
                const std::size_t event_offset = static_cast<std::size_t>(
                    event->bank_offset + frame - event->onset);
                frame_major_pcm[output_offset] = saturate_pcm16(
                    static_cast<std::int32_t>(frame_major_pcm[output_offset])
                    + session->bank[event_offset]);
            }
        }
    }
    return RESONITH_STATUS_OK;
}
