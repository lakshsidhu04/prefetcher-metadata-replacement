#include <cstdint>
#include <cstdio>
#include <iostream>
using std::cout; using std::endl;
namespace {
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
}
int main(){
  int fails=0; auto chk=[&](bool c,const char* m){ if(!c){printf("FAIL %s\n",m);++fails;} };
  const uint32_t M=16;
  TrainingEntry& t=training_table[5]; t.valid=true; t.pc=5;
  chk(filter_train(t,100,200,M,true),"init conf 8 trains");
  chk(g_fstats.sampler_inserts==1,"inserted");
  filter_train(t,100,200,M,true); chk(g_fstats.sampler_hits==1,"hit"); chk(t.reuse_conf==9 && t.pattern_conf==9,"both inc");
  filter_train(t,100,300,M,true); chk(t.pattern_conf==8 && t.reuse_conf==10,"pattern dec");
  for(int i=0;i<20;i++) filter_train(t,100000+i*7919,1,M,true);
  int r=t.reuse_conf; filter_train(t,100,300,M,true); chk(t.reuse_conf==r-1,"far reuse dec");
  chk(filter_pattern_ok(5),"filter off -> always ok");
  g_filter=true; t.pattern_conf=7; chk(!filter_pattern_ok(5),"pattern gate blocks"); t.pattern_conf=8; chk(filter_pattern_ok(5),"pattern gate allows");
  chk(filter_pattern_ok(77),"unowned PC allowed");
  TrainingEntry& u=training_table[6]; u.valid=true; u.pc=6; u.reuse_conf=15; u.pattern_conf=8;
  uint32_t s0=hs_set_index(1); uint64_t found[9]; int n=0; for(uint64_t x=2; n<9; ++x) if(hs_set_index(x*1000003)==s0) found[n++]=x*1000003;
  filter_train(u,1,2,M,true); for(int i=0;i<7;i++) filter_train(u,found[i],2,M,true);
  int before=u.reuse_conf; uint64_t ev=g_fstats.sampler_unreused_evictions; filter_train(u,found[7],2,M,true);
  chk(g_fstats.sampler_unreused_evictions==ev+1,"evicted one"); chk(u.reuse_conf==before-1,"unreused eviction dec owner");
  uint64_t h=g_fstats.sampler_hits; filter_train(u,1,2,M,true); chk(g_fstats.sampler_hits==h,"LRU victim was oldest");
  /* reused entry evicted: no decrement */
  filter_train(u,found[0],2,M,true); /* may hit or miss */
  uint64_t ins0=g_fstats.sampler_inserts; for(int i=0;i<40000;i++) filter_train(u,(uint64_t)i*104729+77,1,4096,true);
  double frac=double(g_fstats.sampler_inserts-ins0)/40000; printf("insert fraction at 4096 entries: %.4f (expect ~0.25)\n",frac); chk(frac>0.23&&frac<0.27,"prob");
  t.reuse_conf=15; conf_inc(t.reuse_conf); chk(t.reuse_conf==15,"sat hi"); t.reuse_conf=0; conf_dec(t.reuse_conf); chk(t.reuse_conf==0,"sat lo");
  t.reuse_conf=3; uint64_t bl=g_fstats.reuse_blocked; chk(!filter_train(t,999999999,1,M,true),"blocked"); chk(g_fstats.reuse_blocked==bl+1,"blocked count");
  printf("fails=%d\n",fails); return fails!=0; }
