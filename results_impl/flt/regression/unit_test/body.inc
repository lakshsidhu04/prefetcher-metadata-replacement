constexpr uint32_t TRAINING_ENTRIES = 1024;
struct TrainingEntry {
    uint64_t pc = 0;
    uint64_t last_miss_line = 0;
    bool valid = false;
    uint8_t reuse_conf = 8;   // TRIANGEL_FILTER
    uint8_t pattern_conf = 8; // TRIANGEL_FILTER
};
TrainingEntry training_table[TRAINING_ENTRIES];

// ---------------------------------------------------------------------------
// TRIANGEL_FILTER: Triangel's ReuseConf / PatternConf training filters and History Sampler.
// ---------------------------------------------------------------------------
constexpr uint32_t FILTER_HS_ENTRIES = 1024;
constexpr uint32_t FILTER_HS_WAYS = 8;
constexpr uint32_t FILTER_HS_SETS = FILTER_HS_ENTRIES / FILTER_HS_WAYS;
constexpr uint8_t FILTER_CONF_MAX = 15;
constexpr uint8_t FILTER_CONF_INIT = 8;
constexpr uint8_t FILTER_CONF_THRESH = 8;

struct HistoryEntry {
    bool valid = false;
    bool reused = false;
    uint64_t trigger = 0;
    uint64_t target = 0;
    uint64_t pc = 0;
    uint64_t time = 0;  // training-event count at insertion or last update
    uint64_t lru = 0;
};

struct FilterStats {
    uint64_t train_events = 0;
    uint64_t reuse_blocked = 0;
    uint64_t pattern_suppressed = 0;
    uint64_t sampler_hits = 0;
    uint64_t sampler_inserts = 0;
    uint64_t sampler_unreused_evictions = 0;
};

bool g_filter = false;
HistoryEntry g_hs[FILTER_HS_SETS][FILTER_HS_WAYS];
uint64_t g_hs_time = 0;   // training events seen, warmup included
uint64_t g_hs_lru = 0;
uint64_t g_hs_rng = 0x9E3779B97F4A7C15ULL;
FilterStats g_fstats;

uint64_t filter_rand()
{
    uint64_t x = g_hs_rng;
    x ^= x << 13;
    x ^= x >> 7;
    x ^= x << 17;
    g_hs_rng = x;
    return x;
}

uint32_t hs_set_index(uint64_t line)
{
    uint64_t x = line * 0x9E3779B97F4A7C15ULL;
    x ^= x >> 29;
    x *= 0xbf58476d1ce4e5b9ULL;
    x ^= x >> 32;
    return static_cast<uint32_t>(x) & (FILTER_HS_SETS - 1);
}

void conf_inc(uint8_t& c) { if (c < FILTER_CONF_MAX) ++c; }
void conf_dec(uint8_t& c) { if (c > 0) --c; }

// Training entry of `pc` if that PC still owns it, else nullptr.
TrainingEntry* filter_owner(uint64_t pc)
{
    TrainingEntry& t = training_table[pc % TRAINING_ENTRIES];
    return (t.valid && t.pc == pc) ? &t : nullptr;
}

// May a prefetch from an entry last trained by `pc` be issued?
bool filter_pattern_ok(uint64_t pc)
{
    if (!g_filter)
        return true;
    const TrainingEntry* t = filter_owner(pc);
    return !t || t->pattern_conf >= FILTER_CONF_THRESH;
}

// One training event (t.pc trains trigger -> target) seen by the History Sampler. Returns whether the
// metadata table may be trained with it (reuse_conf of the PC >= threshold after the update).
bool filter_train(TrainingEntry& t, uint64_t trigger, uint64_t target, uint32_t meta_entries, bool roi)
{
    const uint64_t now = ++g_hs_time;
    if (roi)
        g_fstats.train_events++;
    HistoryEntry* ways = g_hs[hs_set_index(trigger)];
    HistoryEntry* slot = nullptr;
    for (uint32_t w = 0; w < FILTER_HS_WAYS; ++w) {
        HistoryEntry& e = ways[w];
        if (e.valid && e.trigger == trigger) {
            if (roi)
                g_fstats.sampler_hits++;
            if (now - e.time < meta_entries)
                conf_inc(t.reuse_conf);
            else
                conf_dec(t.reuse_conf);
            if (e.target == target)
                conf_inc(t.pattern_conf);
            else
                conf_dec(t.pattern_conf);
            e.target = target;
            e.time = now;
            e.pc = t.pc;
            e.reused = true;
            e.lru = ++g_hs_lru;
            slot = &e;
            break;
        }
    }
    if (!slot && (FILTER_HS_ENTRIES >= meta_entries || filter_rand() % meta_entries < FILTER_HS_ENTRIES)) {
        for (uint32_t w = 0; w < FILTER_HS_WAYS; ++w) {
            HistoryEntry& e = ways[w];
            if (!slot || !e.valid || (slot->valid && e.lru < slot->lru))
                slot = &e;
            if (!e.valid)
                break;
        }
        if (slot->valid && !slot->reused) {
            if (roi)
                g_fstats.sampler_unreused_evictions++;
            if (TrainingEntry* o = filter_owner(slot->pc))
                conf_dec(o->reuse_conf);
        }
        if (roi)
            g_fstats.sampler_inserts++;
        slot->valid = true;
        slot->reused = false;
        slot->trigger = trigger;
        slot->target = target;
        slot->pc = t.pc;
        slot->time = now;
        slot->lru = ++g_hs_lru;
    }
    if (t.reuse_conf >= FILTER_CONF_THRESH)
        return true;
    if (roi)
        g_fstats.reuse_blocked++;
    return false;
}
