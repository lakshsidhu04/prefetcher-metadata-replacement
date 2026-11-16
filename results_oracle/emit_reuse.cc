// Emits the future of ALL lookups, per line, from a recorded no-prefetch LLC stream, for the `oracle_reuse` policy of
// prefetcher/triangel_cfg.llc_pref: Belady's MIN over metadata lookups, the reuse-based control for the utility oracle.
//
// usage: clang++ -O2 -std=c++17 -o emit_reuse emit_reuse.cc && ./emit_reuse streams/X.skipK.bin out.reuse.bin
//
// Input: prefetcher/record.llc_pref records (25 bytes: line u64, pc u64, cycle u64, flags u8; flags bit2 = a fill, not a
// demand). Demand records are numbered g = 0, 1, 2, ... in order, the same global demand index that `oracle --emit-future`
// uses (its `g`). Output: magic u32 0x4f524332, number of lines u32, then per line, in ascending line order:
// line u64, count u32, count x g u32 (the global indices of every demand access to that line).
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <unordered_map>
#include <vector>

#pragma pack(push, 1)
struct Record {
    uint64_t line, pc, cycle;
    uint8_t flags;
};
#pragma pack(pop)

int main(int argc, char** argv)
{
    if (argc < 3) {
        std::fprintf(stderr, "usage: emit_reuse <stream.bin> <out.reuse.bin>\n");
        return 1;
    }
    FILE* f = std::fopen(argv[1], "rb");
    if (!f) {
        std::fprintf(stderr, "cannot read %s\n", argv[1]);
        return 1;
    }
    std::unordered_map<uint64_t, std::vector<uint32_t>> at;
    std::vector<Record> buf(1 << 16);
    uint32_t g = 0;
    size_t got;
    while ((got = std::fread(buf.data(), sizeof(Record), buf.size(), f)) > 0)
        for (size_t k = 0; k < got; ++k)
            if (!(buf[k].flags & 4))
                at[buf[k].line].push_back(g++);
    std::fclose(f);
    std::vector<uint64_t> lines;
    lines.reserve(at.size());
    for (const auto& kv : at)
        lines.push_back(kv.first);
    std::sort(lines.begin(), lines.end());
    FILE* o = std::fopen(argv[2], "wb");
    if (!o) {
        std::fprintf(stderr, "cannot write %s\n", argv[2]);
        return 1;
    }
    const uint32_t magic = 0x4f524332, n = static_cast<uint32_t>(lines.size());
    std::fwrite(&magic, 4, 1, o);
    std::fwrite(&n, 4, 1, o);
    for (uint64_t line : lines) {
        const auto& v = at[line];
        const uint32_t cnt = static_cast<uint32_t>(v.size());
        std::fwrite(&line, 8, 1, o);
        std::fwrite(&cnt, 4, 1, o);
        std::fwrite(v.data(), 4, cnt, o);
    }
    std::fclose(o);
    std::printf("EMITTED reuse future: %u lines, %u demand accesses -> %s\n", n, g, argv[2]);
    return 0;
}
