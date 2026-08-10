#include "resonith/transient_sparse.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string_view>
#include <vector>

namespace {

[[noreturn]] void fail(const char* message) {
    std::cerr << message << '\n';
    std::exit(1);
}

void require(bool condition, const char* message) {
    if (!condition) fail(message);
}

std::uint8_t nybble(char value) {
    if (value >= '0' && value <= '9') return static_cast<std::uint8_t>(value - '0');
    if (value >= 'a' && value <= 'f') return static_cast<std::uint8_t>(value - 'a' + 10);
    fail("invalid hexadecimal fixture");
}

std::vector<std::uint8_t> from_hex(std::string_view text) {
    if ((text.size() & 1U) != 0U) fail("odd hexadecimal fixture");
    std::vector<std::uint8_t> output(text.size() / 2U);
    for (std::size_t index = 0; index < output.size(); ++index) {
        output[index] = static_cast<std::uint8_t>(
            (nybble(text[2U * index]) << 4U) | nybble(text[2U * index + 1U]));
    }
    return output;
}

std::uint32_t crc32(const std::uint8_t* data, std::size_t size) {
    std::uint32_t value = 0xffff'ffffU;
    for (std::size_t index = 0; index < size; ++index) {
        value ^= data[index];
        for (unsigned bit = 0; bit < 8U; ++bit) {
            value = (value >> 1U) ^ (0xedb8'8320U & (0U - (value & 1U)));
        }
    }
    return value ^ 0xffff'ffffU;
}

void write_u32(std::uint8_t* destination, std::uint32_t value) {
    for (unsigned index = 0; index < 4U; ++index) {
        destination[index] = static_cast<std::uint8_t>(value >> (8U * index));
    }
}

}  // namespace

int main() {
    auto payload = from_hex(
        "54534531010028000008000080bb000002000000020000000200000040000000"
        "5600000012ff2b04000500056400000001000500010002001700000000d00f01"
        "050005c800000001000500010002001700000000cf0f");
    require(payload.size() == 86U, "fixture byte count differs");

    resonith_tse1_inspection inspection{};
    require(resonith_tse1_inspect(payload.data(), payload.size(), &inspection)
            == RESONITH_STATUS_OK, "valid TSE1 inspect failed");
    require(inspection.total_frames == 2048U && inspection.sample_rate == 48000U
            && inspection.channels == 2U && inspection.event_count == 2U
            && inspection.coefficient_count == 2U
            && inspection.support_sample_count == 64U
            && inspection.resource_score == 770U,
            "TSE1 inspection values differ");

    std::array<std::int16_t, 64> bank{};
    std::array<resonith_tse1_event_index, 2> index{};
    resonith_maf_operation_budget budget{inspection.resource_score};
    require(resonith_tse1_expand(
                payload.data(), payload.size(), bank.data(), bank.size(),
                index.data(), index.size(), &budget) == RESONITH_STATUS_OK,
            "valid TSE1 expansion failed");
    require(budget.remaining == 0U
            && std::all_of(bank.begin(), bank.begin() + 32,
                           [](std::int16_t value) { return value == 1000; })
            && std::all_of(bank.begin() + 32, bank.end(),
                           [](std::int16_t value) { return value == -1000; }),
            "TSE1 expansion differs");
    require(index[0].channel == 0U && index[0].onset == 100U
            && index[0].support == 32U && index[0].bank_offset == 0U
            && index[1].channel == 1U && index[1].onset == 200U
            && index[1].support == 32U && index[1].bank_offset == 32U,
            "TSE1 index differs");

    resonith_tse1_session session{};
    require(resonith_tse1_session_open(
                bank.data(), bank.size(), index.data(), index.size(), 2048U, 2U,
                &session) == RESONITH_STATUS_OK,
            "TSE1 persistent session open failed");
    std::vector<std::int16_t> pcm(256U * 2U, 0);
    require(resonith_tse1_session_mix(
                &session, 0U, 256U, pcm.data(), pcm.size()) == RESONITH_STATUS_OK,
            "TSE1 mix failed");
    for (std::size_t frame = 0; frame < 256U; ++frame) {
        require(pcm[2U * frame] == (frame >= 100U && frame < 132U ? 1000 : 0),
                "TSE1 channel-zero mix differs");
        require(pcm[2U * frame + 1U]
                    == (frame >= 200U && frame < 232U ? -1000 : 0),
                "TSE1 channel-one mix differs");
    }

    std::array<std::int16_t, 64> unchanged_bank{};
    unchanged_bank.fill(1234);
    auto unchanged_index = index;
    resonith_maf_operation_budget unchanged_budget{inspection.resource_score};
    require(resonith_tse1_expand(
                payload.data(), payload.size(), unchanged_bank.data(), 63U,
                unchanged_index.data(), unchanged_index.size(), &unchanged_budget)
            == RESONITH_STATUS_OUTPUT_TOO_SMALL,
            "undersized TSE1 expansion did not fail");
    require(std::all_of(unchanged_bank.begin(), unchanged_bank.end(),
                        [](std::int16_t value) { return value == 1234; })
            && unchanged_budget.remaining == inspection.resource_score,
            "failed TSE1 expansion changed output or budget");

    auto corrupt = payload;
    corrupt.back() ^= 1U;
    require(resonith_tse1_inspect(corrupt.data(), corrupt.size(), &inspection)
            == RESONITH_STATUS_CHECKSUM_MISMATCH,
            "TSE1 checksum corruption was accepted");

    auto onset_overflow = payload;
    write_u32(onset_overflow.data() + RESONITH_TSE1_HEADER_BYTES + 4U,
              0xffff'ffffU);
    write_u32(onset_overflow.data() + 36U,
              crc32(onset_overflow.data() + RESONITH_TSE1_HEADER_BYTES,
                    onset_overflow.size() - RESONITH_TSE1_HEADER_BYTES));
    require(resonith_tse1_inspect(
                onset_overflow.data(), onset_overflow.size(), &inspection)
            == RESONITH_STATUS_MALFORMED,
            "TSE1 onset overflow was accepted");

    auto invalid_index = index;
    invalid_index[1].bank_offset = 64U;
    std::array<std::int16_t, 32> unchanged_pcm{};
    unchanged_pcm.fill(2222);
    resonith_tse1_session invalid_session{};
    require(resonith_tse1_session_open(
                bank.data(), bank.size(), invalid_index.data(), invalid_index.size(),
                2048U, 2U, &invalid_session)
            == RESONITH_STATUS_MALFORMED,
            "invalid TSE1 runtime index was accepted");
    require(std::all_of(unchanged_pcm.begin(), unchanged_pcm.end(),
                        [](std::int16_t value) { return value == 2222; }),
            "failed TSE1 mix changed PCM");
    return 0;
}
