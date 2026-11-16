// Offline metadata-table replay and utility oracle for the Triangel-style
// temporal prefetcher (ACA project, Phase 2).
//
//   oracle <stream.bin> [--policy srrip|oracle] [--sets N] [--ways N]
//          [--llc-ways N] [--emit-future f] [--same-page 0|1] [--lead CYCLES] [--resident-check 0|1] [--pq-delay CYCLES]
//          [--csv entries.csv]
//
// The input is the no-prefetch LLC demand stream recorded by
// prefetcher/record.llc_pref (25-byte records: line u64, pc u64, cycle u64, flags u8; flags
// bit0 = LLC hit, bit1 = region of interest, bit2 = a fill event: `line` was
// filled and `pc` holds the evicted line, used to track exact LLC residency).
//
// The replay mirrors prefetcher/triangel*.llc_pref: a per-PC last-miss training
// table (1024 entries), a hashed set-associative trigger->target table, training
// on baseline misses only, and a lookup on every demand access that issues a
// prefetch for the stored target.
//
// Utility scoring (the oracle's definition). A prefetch for line X issued at
// stream position t is useful iff
//   1. the next demand access to X after t, at position j, was a miss in the
//      recorded no-prefetch run (so the prefetch converts a miss into a hit),
//   2. X was not resident in the LLC at t (a prefetch for a resident line hits
//      and fills nothing; residency comes from the recorded fill events),
//   3. the prefetched line survives until j: fewer than --llc-ways distinct
//      other lines are touched in its LLC set between t and j (the LLC is a
//      2048-set true-LRU cache, so this is its exact stack-distance test,
//      ignoring the extra pressure the prefetch fills themselves add), and
//   4. no earlier prefetch has already claimed position j (the first issuer
//      gets the credit, matching the in-simulator line->entry attribution).
//
// Policies. `srrip` is the Triangel-style baseline. `oracle` is Belady's MIN in
// which only *useful* lookups count as reuses: it evicts the entry whose next
// useful lookup is furthest away (or never comes), and bypasses an insertion
// whose next useful lookup is no sooner than every resident entry's. The future
// useful lookups come from a first pass with an unbounded table (target =
// latest successor of the trigger), so they are an idealisation: with a finite
// table the stored target can differ.
//
// Prefetching changes the real LLC miss stream, which this replay does not
// model; the recorded stream is the no-prefetch stream throughout.
//
// oracle_glb (results_impl/glb, 2026-11-13) adds the two markov_glb options, both defaulting to the
// original behaviour (with neither given the emitted future is byte-identical to oracle's):
//   --train pc|global   global: one register holds the previous baseline miss (of any PC); each miss
//                       B != A trains A -> B (as TRIANGEL_TRAIN=global in prefetcher/markov_glb.llc_pref)
//   --targets 1|2       2: two successors per trigger in MRU order (B == s0: unchanged; B == s1: swap;
//                       otherwise s1 = s0, s0 = B). A lookup prefetches s0 and then s1 (if valid, not
//                       the trigger, not equal to s0, same-page check as before), each scored; the lookup
//                       counts as useful (for the emitted future and for Belady) if any of them is.

#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <unordered_map>
#include <vector>

namespace {

constexpr uint32_t NONE = UINT32_MAX;
constexpr uint32_t TRAINING_ENTRIES = 1024;
constexpr uint32_t MAX_RRPV = 3;
constexpr uint32_t INF = UINT32_MAX;

// ChampSim's prefetch_line() drops a prefetch whose target is on a different
// 4 KB page (64 lines) from the triggering access. --same-page reproduces that.
bool g_same_page = false;
// Minimum cycles between a prefetch issue and the demand it covers; closer than
// this and the prefetch is late (the simulator's demand merges into the MSHR
// and the prefetch is not credited).
uint64_t g_lead = 0;
// A prefetch for a line that is still resident hits the LLC and fills nothing.
bool g_resident_check = true;
uint64_t g_pq_delay = 0; // cycles between a prefetch being issued and the LLC looking it up
uint32_t g_llc_ways = 16;
bool g_train_global = false; // --train global
uint32_t g_targets = 1;      // --targets

// MRU update of a trigger's successors (t0, t1) with new successor b; with one target b replaces t0.
void markov_update(uint32_t& t0, uint32_t& t1, uint32_t b)
{
    if (g_targets < 2) { t0 = b; return; }
    if (t0 == b) return;
    if (t1 == b) { std::swap(t0, t1); return; }
    t1 = t0;
    t0 = b;
}
bool page_ok(const std::vector<uint64_t>& line, uint32_t a, uint32_t b)
{
    return !g_same_page || (line[a] >> 6) == (line[b] >> 6);
}

#pragma pack(push, 1)
struct Record {
    uint64_t line;
    uint64_t pc;
    uint64_t cycle;
    uint8_t flags;
};
#pragma pack(pop)

struct Stream {
    std::vector<uint32_t> id;       // dense line id per event
    std::vector<uint64_t> line;     // line address per dense id
    std::vector<uint64_t> pc;       // pc per event
    std::vector<uint64_t> cycle;    // core cycle per event (no-prefetch run)
    std::vector<uint8_t> hit, roi;  // per event
    std::vector<uint32_t> miss_prefix; // baseline misses in [0, i)
    std::vector<uint32_t> pos_off, pos;  // CSR: event positions per dense id
    std::vector<uint32_t> res_off;                       // CSR over dense ids
    std::vector<std::pair<uint64_t, uint64_t>> res;      // [start, end) in core cycles
    std::vector<uint32_t> touch_off;                     // CSR over LLC sets
    std::vector<std::pair<uint64_t, uint32_t>> touch;    // (cycle, dense id) per set, in log order
    uint64_t n = 0;
};
constexpr uint32_t LLC_SETS = 2048;

bool load(const char* path, Stream& s)
{
    FILE* f = std::fopen(path, "rb");
    if (!f)
        return false;
    std::unordered_map<uint64_t, uint32_t> ids;
    auto id_of = [&](uint64_t line) {
        auto it = ids.find(line);
        if (it != ids.end())
            return it->second;
        const uint32_t id = static_cast<uint32_t>(s.line.size());
        ids.emplace(line, id);
        s.line.push_back(line);
        return id;
    };
    // Residency intervals: open[id] = cycle at which the line was filled.
    std::unordered_map<uint32_t, uint64_t> open;
    std::vector<std::pair<uint32_t, std::pair<uint64_t, uint64_t>>> closed; // id, [start, end)
    std::vector<Record> buf(1 << 16);
    std::vector<std::pair<uint32_t, std::pair<uint64_t, uint32_t>>> touches; // set, (cycle, id)
    size_t got;
    while ((got = std::fread(buf.data(), sizeof(Record), buf.size(), f)) > 0) {
        for (size_t k = 0; k < got; ++k) {
            const Record& r = buf[k];
            if (r.flags & 4) {
                const uint32_t fid = id_of(r.line);
                if (r.pc != 0) {
                    const uint32_t eid = id_of(r.pc);
                    auto it = open.find(eid);
                    if (it != open.end()) {
                        closed.push_back({eid, {it->second, r.cycle}});
                        open.erase(it);
                    }
                }
                if (!open.count(fid))
                    open[fid] = r.cycle;
                touches.push_back({static_cast<uint32_t>(r.line & (LLC_SETS - 1)), {r.cycle, fid}});
                continue;
            }
            s.id.push_back(id_of(r.line));
            touches.push_back({static_cast<uint32_t>(r.line & (LLC_SETS - 1)), {r.cycle, s.id.back()}});
            s.pc.push_back(r.pc);
            s.cycle.push_back(r.cycle);
            s.hit.push_back(r.flags & 1);
            s.roi.push_back((r.flags >> 1) & 1);
        }
    }
    std::fclose(f);
    for (auto& kv : open)
        closed.push_back({kv.first, {kv.second, UINT64_MAX}});
    s.n = s.id.size();
    s.miss_prefix.assign(s.n + 1, 0);
    for (uint64_t i = 0; i < s.n; ++i)
        s.miss_prefix[i + 1] = s.miss_prefix[i] + (s.hit[i] ? 0 : 1);
    const size_t nid = s.line.size();
    s.pos_off.assign(nid + 1, 0);
    for (uint64_t i = 0; i < s.n; ++i)
        s.pos_off[s.id[i] + 1]++;
    for (size_t k = 0; k < nid; ++k)
        s.pos_off[k + 1] += s.pos_off[k];
    s.pos.resize(s.n);
    std::vector<uint32_t> fill(s.pos_off.begin(), s.pos_off.end() - 1);
    for (uint64_t i = 0; i < s.n; ++i)
        s.pos[fill[s.id[i]]++] = static_cast<uint32_t>(i);
    std::sort(closed.begin(), closed.end());
    s.res_off.assign(nid + 1, 0);
    for (auto& c : closed)
        s.res_off[c.first + 1]++;
    for (size_t k = 0; k < nid; ++k)
        s.res_off[k + 1] += s.res_off[k];
    s.res.reserve(closed.size());
    for (auto& c : closed)
        s.res.push_back(c.second);
    // Per-set touch lists. A stable counting sort keeps log order within a set.
    s.touch_off.assign(LLC_SETS + 1, 0);
    for (auto& t : touches)
        s.touch_off[t.first + 1]++;
    for (uint32_t k = 0; k < LLC_SETS; ++k)
        s.touch_off[k + 1] += s.touch_off[k];
    s.touch.resize(touches.size());
    std::vector<uint32_t> tfill(s.touch_off.begin(), s.touch_off.end() - 1);
    for (auto& t : touches)
        s.touch[tfill[t.first]++] = t.second;
    return true;
}

// Was dense id x resident in the LLC at core cycle c?
bool resident_at(const Stream& s, uint32_t x, uint64_t c)
{
    auto b = s.res.begin() + s.res_off[x];
    auto e = s.res.begin() + s.res_off[x + 1];
    auto it = std::upper_bound(b, e, std::make_pair(c, UINT64_MAX));
    if (it == b)
        return false;
    --it;
    return c < it->second;
}

// Would a line inserted at cycle c0 still be in its LLC set at cycle c1? True iff fewer than `ways` distinct
// other lines are touched in that set in between.
bool survives(const Stream& s, uint32_t x, uint64_t c0, uint64_t c1)
{
    const uint32_t set = static_cast<uint32_t>(s.line[x] & (LLC_SETS - 1));
    auto b = s.touch.begin() + s.touch_off[set];
    auto e = s.touch.begin() + s.touch_off[set + 1];
    const uint64_t lo = c0, hi = c1;
    auto it = std::upper_bound(b, e, std::make_pair(lo, UINT32_MAX));
    uint32_t seen[64];
    uint32_t n = 0;
    for (; it != e && it->first < hi; ++it) {
        const uint32_t id = it->second;
        if (id == x)
            continue;
        bool dup = false;
        for (uint32_t k = 0; k < n; ++k)
            if (seen[k] == id) { dup = true; break; }
        if (dup)
            continue;
        if (++n >= g_llc_ways)
            return false;
        seen[n - 1] = id;
    }
    return true;
}

// Last position <= t at which dense id x was demanded, or NONE.
uint32_t prev_access(const Stream& s, uint32_t x, uint32_t t)
{
    auto b = s.pos.begin() + s.pos_off[x];
    auto e = s.pos.begin() + s.pos_off[x + 1];
    auto it = std::upper_bound(b, e, t);
    return it == b ? NONE : *(it - 1);
}

// Is a demand miss for x outstanding while the demand at position t is served,
// i.e. x's latest demand missed and its fill has not yet been logged? A
// prefetch for such a line merges into the existing MSHR and fetches nothing.
bool inflight_at(const Stream& s, uint32_t x, uint32_t t, uint64_t c)
{
    const uint32_t p = prev_access(s, x, t);
    if (p == NONE || s.hit[p])
        return false;
    auto b = s.res.begin() + s.res_off[x];
    auto e = s.res.begin() + s.res_off[x + 1];
    auto it = std::upper_bound(b, e, std::make_pair(s.cycle[p], UINT64_MAX));
    return it == e || it->first > c;
}

// Next position > t at which dense id x is demanded, or NONE.
uint32_t next_access(const Stream& s, uint32_t x, uint32_t t)
{
    auto b = s.pos.begin() + s.pos_off[x];
    auto e = s.pos.begin() + s.pos_off[x + 1];
    auto it = std::upper_bound(b, e, t);
    return it == e ? NONE : *it;
}

struct Scorer {
    const Stream& s;
    std::vector<uint8_t> claimed;
    bool dropped_resident = false; // set by score(): the prefetch hit a resident line
    uint64_t fetches = 0; // prefetches that miss the LLC and so really fetch a line
    uint64_t inflight = 0; // of those, targets already being fetched for a demand miss
    std::vector<uint64_t> last_fetch; // per dense id: cycle of the latest prefetch that fetched it
    explicit Scorer(const Stream& st) : s(st), claimed(st.n, 0), last_fetch(st.line.size(), UINT64_MAX) {}
    bool score(uint32_t t, uint32_t x)
    {
        dropped_resident = false;
        // The prefetch queue is drained after demand traffic, so the LLC looks
        // the prefetch up g_pq_delay cycles after it is issued.
        const uint64_t c = s.cycle[t] + g_pq_delay;
        if (g_resident_check && resident_at(s, x, c)) {
            dropped_resident = true;
            return false; // still resident: the prefetch hits the LLC and is dropped
        }
        // An earlier prefetch of x filled it; it is still resident if the set
        // has not pushed it out since, so this prefetch hits too.
        if (g_resident_check && last_fetch[x] != UINT64_MAX && survives(s, x, last_fetch[x], c)) {
            dropped_resident = true;
            return false;
        }
        last_fetch[x] = c;
        if (s.roi[t]) {
            fetches++;
            if (inflight_at(s, x, t, c))
                inflight++;
        }
        const uint32_t j = next_access(s, x, t);
        if (j == NONE || s.hit[j] || claimed[j])
            return false;
        if (s.cycle[j] < c + g_lead)
            return false; // late: the demand arrives before the fill could complete
        if (!survives(s, x, c, s.cycle[j]))
            return false;
        claimed[j] = 1;
        return true;
    }
};

// Same MurmurHash3 finalizer as the prefetcher, keyed by line address.
uint32_t set_index(uint64_t line_addr, uint32_t num_sets)
{
    uint64_t x = line_addr;
    x ^= x >> 33;
    x *= 0xff51afd7ed558ccdULL;
    x ^= x >> 33;
    return static_cast<uint32_t>(x) & (num_sets - 1);
}

// Pass 1: unbounded table. Returns, per dense trigger id, the sorted positions
// of lookups that would be useful.
std::vector<std::vector<uint32_t>> useful_lookups(const Stream& s)
{
    const size_t nid = s.line.size();
    std::vector<std::vector<uint32_t>> useful(nid);
    std::vector<uint32_t> target(nid, NONE), target2(nid, NONE);
    std::vector<uint8_t> present(nid, 0);
    struct T { uint64_t pc = 0; uint32_t last = NONE; bool valid = false; };
    std::vector<T> tt(TRAINING_ENTRIES);
    T glob;
    Scorer sc(s);
    for (uint64_t i = 0; i < s.n; ++i) {
        const uint32_t L = s.id[i];
        if (!s.hit[i]) {
            T& t = g_train_global ? glob : tt[s.pc[i] % TRAINING_ENTRIES];
            if (t.valid && (g_train_global || t.pc == s.pc[i]) && t.last != L) {
                present[t.last] = 1;
                markov_update(target[t.last], target2[t.last], L);
            }
            t.pc = s.pc[i];
            t.last = L;
            t.valid = true;
        }
        if (!present[L])
            continue;
        bool u = false;
        if (target[L] != NONE && target[L] != L &&
            page_ok(s.line, L, target[L]) && sc.score(static_cast<uint32_t>(i), target[L]))
            u = true;
        if (g_targets > 1 && target2[L] != NONE && target2[L] != L && target2[L] != target[L] &&
            page_ok(s.line, L, target2[L]) && sc.score(static_cast<uint32_t>(i), target2[L]))
            u = true;
        if (u)
            useful[L].push_back(static_cast<uint32_t>(i));
    }
    return useful;
}

struct Entry {
    bool valid = false;
    uint32_t trigger = NONE;
    uint32_t target = NONE;
    uint32_t target2 = NONE;
    uint32_t rrpv = MAX_RRPV;
    uint64_t hits = 0, util = 0;
};

struct Result {
    uint64_t lookups = 0, hits = 0, issued = 0, useful = 0, bypasses = 0,
             evictions = 0, base_misses = 0, entries_hit = 0, entries_useful = 0;
};

} // namespace

int main(int argc, char** argv)
{
    if (argc < 2) {
        std::fprintf(stderr, "usage: oracle <stream.bin> [--policy srrip|oracle] [--sets N] [--ways N] [--llc-ways N] [--csv f]\n");
        return 1;
    }
    std::string policy = "srrip", csv_path, dump_path, emit_path;
    bool selfcheck = false;
    uint32_t num_sets = 256, num_ways = 16;
    for (int a = 2; a + 1 < argc; a += 2) {
        if (!std::strcmp(argv[a], "--policy")) policy = argv[a + 1];
        else if (!std::strcmp(argv[a], "--sets")) num_sets = std::atoi(argv[a + 1]);
        else if (!std::strcmp(argv[a], "--ways")) num_ways = std::atoi(argv[a + 1]);
        else if (!std::strcmp(argv[a], "--llc-ways")) g_llc_ways = std::atoi(argv[a + 1]);
        else if (!std::strcmp(argv[a], "--csv")) csv_path = argv[a + 1];
        else if (!std::strcmp(argv[a], "--pq-delay")) g_pq_delay = std::strtoull(argv[a + 1], nullptr, 10);
        else if (!std::strcmp(argv[a], "--lead")) g_lead = std::strtoull(argv[a + 1], nullptr, 10);
        else if (!std::strcmp(argv[a], "--resident-check")) g_resident_check = std::atoi(argv[a + 1]) != 0;
        else if (!std::strcmp(argv[a], "--emit-future")) emit_path = argv[a + 1];
        else if (!std::strcmp(argv[a], "--dump-issues")) dump_path = argv[a + 1];
        else if (!std::strcmp(argv[a], "--selfcheck")) selfcheck = std::atoi(argv[a + 1]) != 0;
        else if (!std::strcmp(argv[a], "--same-page")) { g_same_page = std::atoi(argv[a + 1]) != 0; }
        else if (!std::strcmp(argv[a], "--train")) {
            if (!std::strcmp(argv[a + 1], "global")) g_train_global = true;
            else if (std::strcmp(argv[a + 1], "pc")) { std::fprintf(stderr, "--train must be pc or global\n"); return 1; }
        }
        else if (!std::strcmp(argv[a], "--targets")) g_targets = std::atoi(argv[a + 1]);
    }
    if (g_targets < 1 || g_targets > 2) {
        std::fprintf(stderr, "--targets must be 1 or 2\n");
        return 1;
    }
    const bool belady = policy == "oracle";
    if (!belady && policy != "srrip") {
        std::fprintf(stderr, "unknown policy %s\n", policy.c_str());
        return 1;
    }

    Stream s;
    if (!load(argv[1], s)) {
        std::fprintf(stderr, "cannot read %s\n", argv[1]);
        return 1;
    }

    if (selfcheck) {
        // The recorded hit flag and the reconstructed residency must agree.
        uint64_t agree = 0, hit_not_res = 0, miss_res = 0;
        for (uint64_t i = 0; i < s.n; ++i) {
            const bool r = resident_at(s, s.id[i], s.cycle[i]);
            if (r == (s.hit[i] != 0)) agree++;
            else if (s.hit[i]) hit_not_res++;
            else miss_res++;
        }
        std::printf("SELFCHECK agree %llu of %llu; recorded hit but not resident %llu; recorded miss but resident %llu\n",
                    (unsigned long long)agree, (unsigned long long)s.n,
                    (unsigned long long)hit_not_res, (unsigned long long)miss_res);
    }

    std::vector<std::vector<uint32_t>> future;
    if (belady || !emit_path.empty())
        future = useful_lookups(s);
    if (!emit_path.empty()) {
        // For the in-simulator oracle (prefetcher/triangel_cfg.llc_pref). Per
        // trigger line: its useful lookups as (k, g), where k is the 1-based
        // occurrence number of that lookup among all demands to the trigger and
        // g the global demand index. k stays valid when prefetching reorders
        // other lines; g is the common clock for the eviction comparison.
        FILE* ef = std::fopen(emit_path.c_str(), "wb");
        if (!ef) {
            std::fprintf(stderr, "cannot write %s\n", emit_path.c_str());
            return 1;
        }
        uint32_t magic = 0x4f524331, n_trig = 0;
        for (const auto& v : future)
            if (!v.empty()) n_trig++;
        std::fwrite(&magic, 4, 1, ef);
        std::fwrite(&n_trig, 4, 1, ef);
        for (size_t id = 0; id < future.size(); ++id) {
            const auto& v = future[id];
            if (v.empty()) continue;
            const uint64_t line = s.line[id];
            const uint32_t cnt = static_cast<uint32_t>(v.size());
            std::fwrite(&line, 8, 1, ef);
            std::fwrite(&cnt, 4, 1, ef);
            for (uint32_t g : v) {
                auto b = s.pos.begin() + s.pos_off[id];
                const uint32_t k = static_cast<uint32_t>(std::lower_bound(b, s.pos.begin() + s.pos_off[id + 1], g) - b) + 1;
                std::fwrite(&k, 4, 1, ef);
                std::fwrite(&g, 4, 1, ef);
            }
        }
        std::fclose(ef);
        std::printf("EMITTED future for %u triggers to %s\n", n_trig, emit_path.c_str());
        if (!belady)
            return 0;
    }
    auto next_useful = [&](uint32_t trig, uint32_t t) -> uint32_t {
        const auto& v = future[trig];
        auto it = std::upper_bound(v.begin(), v.end(), t);
        return it == v.end() ? INF : *it;
    };

    FILE* dump = dump_path.empty() ? nullptr : std::fopen(dump_path.c_str(), "w");
    FILE* csv = csv_path.empty() ? nullptr : std::fopen(csv_path.c_str(), "w");
    if (csv)
        std::fprintf(csv, "hit_count,utility_count\n");

    std::vector<Entry> table(static_cast<size_t>(num_sets) * num_ways);
    struct T { uint64_t pc = 0; uint32_t last = NONE; bool valid = false; };
    std::vector<T> tt(TRAINING_ENTRIES);
    T glob;
    Scorer sc(s);
    Result r;
    // Dense id -> set, cached because the hash is on the line address.
    std::vector<uint32_t> set_of(s.line.size());
    for (size_t k = 0; k < s.line.size(); ++k)
        set_of[k] = set_index(s.line[k], num_sets);

    auto retire = [&](Entry& e, bool roi_now) {
        if (!roi_now)
            return;
        r.evictions++;
        if (e.hits) r.entries_hit++;
        if (e.util) r.entries_useful++;
        if (csv) std::fprintf(csv, "%llu,%llu\n", (unsigned long long)e.hits, (unsigned long long)e.util);
    };

    // Returns the entry for `trigger`, allocating if absent; nullptr = bypassed.
    auto find_or_allocate = [&](uint32_t trigger, uint32_t t, bool roi_now) -> Entry* {
        Entry* base = &table[static_cast<size_t>(set_of[trigger]) * num_ways];
        for (uint32_t w = 0; w < num_ways; ++w)
            if (base[w].valid && base[w].trigger == trigger)
                return &base[w];
        uint32_t victim = NONE;
        for (uint32_t w = 0; w < num_ways; ++w)
            if (!base[w].valid) { victim = w; break; }
        if (victim == NONE) {
            if (belady) {
                uint32_t far = 0;
                for (uint32_t w = 0; w < num_ways; ++w) {
                    const uint32_t nu = next_useful(base[w].trigger, t);
                    if (victim == NONE || nu > far) { far = nu; victim = w; }
                }
                if (next_useful(trigger, t) >= far) {
                    if (roi_now) r.bypasses++;
                    return nullptr;
                }
            } else {
                while (victim == NONE) {
                    for (uint32_t w = 0; w < num_ways; ++w)
                        if (base[w].rrpv == MAX_RRPV) { victim = w; break; }
                    if (victim == NONE)
                        for (uint32_t w = 0; w < num_ways; ++w)
                            if (base[w].rrpv < MAX_RRPV) base[w].rrpv++;
                }
            }
            retire(base[victim], roi_now);
        }
        base[victim] = Entry{};
        base[victim].valid = true;
        base[victim].trigger = trigger;
        base[victim].rrpv = MAX_RRPV - 1;
        return &base[victim];
    };

    for (uint64_t i = 0; i < s.n; ++i) {
        const uint32_t t = static_cast<uint32_t>(i);
        const uint32_t L = s.id[i];
        const bool roi_now = s.roi[i];
        if (roi_now && !s.hit[i])
            r.base_misses++;

        if (!s.hit[i]) {
            T& tr = g_train_global ? glob : tt[s.pc[i] % TRAINING_ENTRIES];
            if (tr.valid && (g_train_global || tr.pc == s.pc[i]) && tr.last != L) {
                if (Entry* e = find_or_allocate(tr.last, t, roi_now))
                    markov_update(e->target, e->target2, L);
            }
            tr.pc = s.pc[i];
            tr.last = L;
            tr.valid = true;
        }

        if (roi_now)
            r.lookups++;
        Entry* base = &table[static_cast<size_t>(set_of[L]) * num_ways];
        for (uint32_t w = 0; w < num_ways; ++w) {
            Entry& e = base[w];
            if (!e.valid || e.trigger != L)
                continue;
            e.rrpv = 0;
            if (roi_now) { r.hits++; e.hits++; }
            if (e.target != NONE && e.target != L && page_ok(s.line, L, e.target)) {
                if (roi_now) r.issued++;
                const bool u = sc.score(t, e.target);
                if (dump)
                    std::fprintf(dump, "%u,%llu,%d,%d,%llu\n", t, (unsigned long long)s.line[e.target],
                                 sc.dropped_resident ? 1 : 0, roi_now ? 1 : 0, (unsigned long long)s.cycle[t]);
                if (u && roi_now) {
                    r.useful++;
                    e.util++;
                }
            }
            if (g_targets > 1 && e.target2 != NONE && e.target2 != L && e.target2 != e.target &&
                page_ok(s.line, L, e.target2)) {
                if (roi_now) r.issued++;
                const bool u = sc.score(t, e.target2);
                if (u && roi_now) {
                    r.useful++;
                    e.util++;
                }
            }
            break;
        }
    }
    for (Entry& e : table)
        if (e.valid)
            retire(e, true);
    if (csv)
        std::fclose(csv);
    if (dump)
        std::fclose(dump);

    std::printf("PREFETCH_FETCHES %llu (issued prefetches whose target was not resident), of which IN_FLIGHT %llu\n",
                (unsigned long long)sc.fetches, (unsigned long long)sc.inflight);
    const double upm = r.hits ? 100.0 * r.useful / r.hits : 0.0;
    const double cov = r.base_misses ? 100.0 * r.useful / r.base_misses : 0.0;
    std::printf("policy=%s sets=%u ways=%u entries=%u llc_ways=%u same_page=%d lead=%llu events=%llu\n", policy.c_str(),
                num_sets, num_ways, num_sets * num_ways, g_llc_ways, (int)g_same_page, (unsigned long long)g_lead, (unsigned long long)s.n);
    std::printf("LOOKUPS %llu HITS %llu ISSUED %llu USEFUL %llu BYPASSES %llu\n",
                (unsigned long long)r.lookups, (unsigned long long)r.hits,
                (unsigned long long)r.issued, (unsigned long long)r.useful,
                (unsigned long long)r.bypasses);
    std::printf("BASE_MISSES %llu COVERAGE %.3f%% USEFUL_PER_HIT %.3f%% ENTRIES_LOGGED %llu ENTRIES_HIT %llu ENTRIES_USEFUL %llu\n",
                (unsigned long long)r.base_misses, cov, upm, (unsigned long long)r.evictions,
                (unsigned long long)r.entries_hit, (unsigned long long)r.entries_useful);
    return 0;
}
