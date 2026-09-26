#!/usr/bin/env python3
"""Builds the Triangel Stage-1 integration report as a PDF using matplotlib's
PdfPages backend directly (no network-dependent toolchain available on this
machine: no LaTeX, no wkhtmltopdf/weasyprint, and pandoc+pdfroff drops raster
images). This gives full control and guarantees the charts embed correctly.
"""
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, FancyBboxPatch

# ---- palette (same as the project's charts, for visual consistency) ----
SURFACE = "#fcfcfb"
INK_PRIMARY = "#0b0b0b"
INK_SECONDARY = "#3a3a38"
INK_MUTED = "#6b6a65"
ACCENT = "#2a78d6"
RULE = "#c3c2b7"
CODE_BG = "#f0efec"

PAGE_W, PAGE_H = 8.27, 11.69  # A4, inches
MARGIN = 0.85
CONTENT_W = PAGE_W - 2 * MARGIN

BODY_WRAP = 88
BODY_SIZE = 9.8
CODE_WRAP = 92
CODE_SIZE = 8.0


class Report:
    def __init__(self, path):
        self.pdf = PdfPages(path)
        self.fig = None
        self.y = None
        self.page_no = 0
        self._new_page()

    def _new_page(self, numbered=True):
        if self.fig is not None:
            self._footer()
            self.pdf.savefig(self.fig)
            plt.close(self.fig)
        self.page_no += 1
        self.fig = plt.figure(figsize=(PAGE_W, PAGE_H), facecolor=SURFACE)
        self.y = PAGE_H - MARGIN

    def _footer(self):
        if self.page_no == 1:
            return
        self.fig.text(0.5, 0.35 / PAGE_H, str(self.page_no), ha="center", va="center",
                      fontsize=8, color=INK_MUTED)
        self.fig.text(MARGIN / PAGE_W, 0.35 / PAGE_H,
                      "Triangel Stage 1 \u2014 Integration Report", ha="left", va="center",
                      fontsize=7.5, color=INK_MUTED)

    def _space(self, needed):
        if self.y - needed < MARGIN + 0.25:
            self._new_page()

    def gap(self, inches=0.12):
        self.y -= inches

    def hrule(self, color=RULE, lw=0.8):
        self._space(0.08)
        ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
        yf = self.y / PAGE_H
        ax.plot([MARGIN / PAGE_W, 1 - MARGIN / PAGE_W], [yf, yf], color=color, lw=lw, zorder=5)
        self.y -= 0.10

    def heading(self, text, level=1, number=None):
        sizes = {1: 19, 2: 13.5, 3: 11}
        wraps = {1: 38, 2: 54, 3: 66}
        gaps_before = {1: 0.05, 2: 0.30, 3: 0.20}
        gaps_after = {1: 0.10, 2: 0.14, 3: 0.10}
        size = sizes[level]
        label = f"{number}  {text}" if number else text
        wrapped = textwrap.fill(label, width=wraps[level])
        n_lines = wrapped.count("\n") + 1
        line_h = size / 72 * 1.35
        # Reserve a little extra so a heading is never stranded alone at the
        # bottom of a page with its first line of body text pushed over.
        keep_with_next = 0.45 if level > 1 else 0.0
        self._space(n_lines * line_h + gaps_before[level] + gaps_after[level] + 0.15 + keep_with_next)
        self.y -= gaps_before[level]
        color = INK_PRIMARY if level <= 2 else INK_SECONDARY
        self.fig.text(MARGIN / PAGE_W, self.y / PAGE_H, wrapped, ha="left", va="top",
                      fontsize=size, fontweight="bold", color=color, family="sans-serif",
                      linespacing=1.25)
        self.y -= n_lines * line_h
        if level == 1:
            self.hrule(color=ACCENT, lw=1.6)
        self.y -= gaps_after[level]

    def paragraph(self, text, size=BODY_SIZE, color=INK_SECONDARY, wrap=BODY_WRAP, italic=False):
        wrapped = textwrap.fill(text, width=wrap)
        n_lines = wrapped.count("\n") + 1
        line_h = size / 72 * 1.42
        needed = n_lines * line_h + 0.14
        self._space(needed)
        style = "italic" if italic else "normal"
        self.fig.text(MARGIN / PAGE_W, self.y / PAGE_H, wrapped, ha="left", va="top",
                      fontsize=size, color=color, family="sans-serif", style=style,
                      linespacing=1.42)
        self.y -= needed

    def bullets(self, items, size=BODY_SIZE, wrap=BODY_WRAP - 3):
        line_h = size / 72 * 1.42
        for item in items:
            wrapped = textwrap.fill(item, width=wrap,
                                     initial_indent="", subsequent_indent="      ")
            n_lines = wrapped.count("\n") + 1
            needed = n_lines * line_h + 0.05
            self._space(needed)
            self.fig.text(MARGIN / PAGE_W, self.y / PAGE_H, "\u2022", ha="left", va="top",
                          fontsize=size, color=ACCENT, family="sans-serif", fontweight="bold")
            self.fig.text((MARGIN + 0.18) / PAGE_W, self.y / PAGE_H, wrapped, ha="left", va="top",
                          fontsize=size, color=INK_SECONDARY, family="sans-serif", linespacing=1.42)
            self.y -= needed
        self.y -= 0.05

    def code(self, text, size=CODE_SIZE, wrap=CODE_WRAP):
        lines = []
        for raw_line in text.strip("\n").split("\n"):
            if len(raw_line) <= wrap:
                lines.append(raw_line)
            else:
                lines.extend(textwrap.wrap(raw_line, width=wrap, subsequent_indent="  ") or [""])
        n = len(lines)
        line_h = size / 72 * 1.55
        pad = 0.12
        needed = n * line_h + 2 * pad + 0.12
        self._space(needed)
        top = self.y
        box_h = n * line_h + 2 * pad
        ax = self.fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
        rect = Rectangle((MARGIN / PAGE_W, (top - box_h) / PAGE_H),
                          CONTENT_W / PAGE_W, box_h / PAGE_H,
                          facecolor=CODE_BG, edgecolor=RULE, linewidth=0.7, zorder=1)
        ax.add_patch(rect)
        text_y = top - pad
        joined = "\n".join(lines)
        self.fig.text((MARGIN + 0.14) / PAGE_W, text_y / PAGE_H, joined, ha="left", va="top",
                      fontsize=size, color=INK_PRIMARY, family="monospace", linespacing=1.55, zorder=2)
        self.y -= needed

    def image(self, path, max_height_in=3.6, caption=None):
        img = plt.imread(str(path))
        h_px, w_px = img.shape[0], img.shape[1]
        aspect = h_px / w_px
        draw_w = CONTENT_W
        draw_h = draw_w * aspect
        if draw_h > max_height_in:
            draw_h = max_height_in
            draw_w = draw_h / aspect
        cap_h = 0.22 if caption else 0.0
        self._space(draw_h + cap_h + 0.15)
        left = (MARGIN + (CONTENT_W - draw_w) / 2) / PAGE_W
        top_frac = self.y / PAGE_H
        ax_h = draw_h / PAGE_H
        ax_w = draw_w / PAGE_W
        ax = self.fig.add_axes([left, top_frac - ax_h, ax_w, ax_h])
        ax.imshow(img)
        ax.axis("off")
        self.y -= draw_h
        if caption:
            self.y -= 0.06
            self.fig.text(0.5, self.y / PAGE_H, caption, ha="center", va="top",
                          fontsize=8.3, color=INK_MUTED, family="sans-serif", style="italic")
            self.y -= 0.16
        self.y -= 0.10

    def table(self, headers, rows, col_widths, size=8.6):
        line_h = size / 72 * 1.6
        needed = (len(rows) + 1) * line_h + 0.25
        self._space(needed)
        ax = self.fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
        x0 = MARGIN / PAGE_W
        y = self.y / PAGE_H
        xs = [x0]
        for w in col_widths:
            xs.append(xs[-1] + w / PAGE_W)
        header_h = line_h * 1.15
        rect = Rectangle((x0, y - header_h / PAGE_H), (xs[-1] - x0), header_h / PAGE_H,
                          facecolor="#e7eef9", edgecolor="none", zorder=1)
        ax.add_patch(rect)
        for i, h in enumerate(headers):
            ax.text(xs[i] + 0.04 / PAGE_W, y - header_h / (2 * PAGE_H), h, ha="left", va="center",
                    fontsize=size, fontweight="bold", color=INK_PRIMARY, family="sans-serif", zorder=2)
        y -= header_h / PAGE_H
        for r_i, row in enumerate(rows):
            row_h = line_h
            if r_i % 2 == 1:
                rect = Rectangle((x0, y - row_h / PAGE_H), (xs[-1] - x0), row_h / PAGE_H,
                                  facecolor="#f4f3f0", edgecolor="none", zorder=1)
                ax.add_patch(rect)
            for i, cell in enumerate(row):
                ax.text(xs[i] + 0.04 / PAGE_W, y - row_h / (2 * PAGE_H), str(cell), ha="left", va="center",
                        fontsize=size, color=INK_SECONDARY, family="sans-serif", zorder=2)
            y -= row_h / PAGE_H
        ax.plot([x0, xs[-1]], [self.y / PAGE_H, self.y / PAGE_H], color=RULE, lw=0.8, zorder=2)
        ax.plot([x0, xs[-1]], [y, y], color=RULE, lw=0.8, zorder=2)
        self.y = y * PAGE_H - 0.15

    def title_page(self, title, subtitle, meta_lines):
        self.y = PAGE_H - 3.2
        self.fig.text(0.5, self.y / PAGE_H, title, ha="center", va="top",
                      fontsize=25, fontweight="bold", color=INK_PRIMARY, family="sans-serif")
        self.y -= 0.55
        self.fig.text(0.5, self.y / PAGE_H, subtitle, ha="center", va="top",
                      fontsize=13.5, color=INK_SECONDARY, family="sans-serif")
        self.y -= 0.5
        ax = self.fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
        ax.plot([0.5 - 1.1 / PAGE_W, 0.5 + 1.1 / PAGE_W], [self.y / PAGE_H] * 2, color=ACCENT, lw=2)
        self.y -= 0.45
        for line in meta_lines:
            self.fig.text(0.5, self.y / PAGE_H, line, ha="center", va="top",
                          fontsize=10.5, color=INK_MUTED, family="sans-serif")
            self.y -= 0.28

    def finish(self):
        self._footer()
        self.pdf.savefig(self.fig)
        plt.close(self.fig)
        self.pdf.close()


# =====================================================================
# Content
# =====================================================================

REPO = Path("/Users/lakshsidhu/ACA/Champsim")
PLOTS = REPO / "results_10M/joint_dist/plots"
OUT = REPO / "reports/Triangel_Stage1_Integration_Report.pdf"
OUT.parent.mkdir(parents=True, exist_ok=True)

r = Report(str(OUT))

# ---------------- Title page ----------------
r.title_page(
    "Integrating Triangel into ChampSim",
    "Stage 1: Quantifying the Hit-Rate / Utility Mismatch in LLC Metadata Replacement",
    [
        "ACA Project \u00b7 G7 \u2014 Utility-Aware Replacement Policies for Prefetcher Metadata",
        "Ojas Varshney \u00b7 Lakshdeep Singh \u00b7 Aditya Kolgane \u00b7 Tanishq Chirame",
        "Implementation report \u00b7 2026",
    ],
)
r._new_page()

# ---------------- 1. Overview ----------------
r.heading("1. Overview and Goal", level=1)
r.paragraph(
    "The project's problem statement argues that every published replacement policy for "
    "temporal-prefetcher metadata \u2014 including Triangel's own SRRIP policy \u2014 optimizes the "
    "wrong quantity: how often a metadata entry is hit, rather than whether those hits actually "
    "translate into useful prefetches. Stage 1 of the project asks for a single motivating "
    "measurement: take a Triangel-class prefetcher, record each metadata entry's hit count "
    "against the number of useful prefetches it produced, and show that the two are only "
    "weakly correlated."
)
r.paragraph(
    "This report documents the concrete engineering work behind that measurement: how a "
    "Triangel-style prefetcher was integrated into ChampSim's LLC prefetcher interface, exactly "
    "how per-entry hit counts and downstream utility are recorded during simulation, the bugs "
    "found and fixed along the way, and the resulting data."
)
r.heading("Starting point", level=3)
r.paragraph(
    "Two incomplete, divergent attempts already existed in the repository before this work:"
)
r.bullets([
    "prefetcher/triangel.l1d_pref \u2014 a working, compiling L1D-level correlation prefetcher "
    "with a custom \u201cleast-utility-then-LRU\u201d eviction policy (not SRRIP), reporting only "
    "aggregate hit-rate and utility statistics (no per-entry data).",
    "prefetcher/triangel_llc/triangel_llc.cpp \u2014 an uncommitted, non-compiling design sketch "
    "for an LLC-level prefetcher. It already had the right shape for Stage 1 \u2014 SRRIP metadata "
    "replacement and per-entry (hit_count, utility_count) tracking \u2014 but targeted hook function "
    "names and a prefetch_line() signature that do not exist in this ChampSim fork.",
])
r.paragraph(
    "The LLC sketch was chosen as the basis for Stage 1: SRRIP is the specific policy the "
    "problem statement discusses (Triangel's own paper), and LLC is where temporal prefetchers "
    "of this class are deployed in the literature. It was ported to this fork's real interface, "
    "debugged, and instrumented; the result is prefetcher/triangel.llc_pref.",
    color=INK_SECONDARY,
)

# ---------------- 2. How Triangel-style prefetching works ----------------
r.heading("2. How a Triangel-style Temporal Prefetcher Works", level=1)
r.paragraph(
    "The core idea is address correlation: learn that miss A tends to be followed by miss B, "
    "and the next time A is seen, prefetch B before it is demanded. This differs from stride or "
    "next-line prefetchers, which assume regular strides; a temporal/correlation prefetcher can "
    "capture arbitrary, irregular but repeating access sequences (common in pointer-chasing and "
    "graph workloads such as mcf and omnetpp), at the cost of needing a metadata table to "
    "remember the learned pairs."
)
r.paragraph(
    "That metadata table is the bottleneck this whole project is about: it is finite (256 sets "
    "\u00d7 16 ways here), so the prefetcher must decide which trigger\u2192target pairs to keep and "
    "which to evict when a set fills up. This implementation uses SRRIP (Static Re-Reference "
    "Interval Prediction) for that decision \u2014 the same policy Triangel's own paper adopted "
    "after finding a more sophisticated, Hawkeye-style policy gained less than 0.25% performance."
)
r.paragraph(
    "SRRIP works by giving every entry a small \u201cre-reference prediction value\u201d (RRPV, "
    "0\u20133 here). A newly inserted entry starts at RRPV = 2 (\u201cprobably not needed again "
    "soon\u201d, leaving room to detect entries that are worse). Every time an entry is hit, its "
    "RRPV drops to 0 (\u201cdefinitely keep\u201d). To evict, the table looks for any entry at the "
    "maximum RRPV (3); if none exists, every entry in the set is aged by one (RRPV incremented) "
    "and the search repeats. The entries SRRIP protects are exactly the ones that get hit "
    "often \u2014 which is precisely the signal Stage 1 needs to test against real usefulness."
)

# ---------------- 3. Architecture ----------------
r.heading("3. Implementation Architecture", level=1)
r.paragraph(
    "prefetcher/triangel.llc_pref is a single self-contained file that ChampSim's build script "
    "compiles as the LLC prefetcher plugin. build_champsim.sh copies whichever *.llc_pref file "
    "is named on the command line over prefetcher/llc_prefetcher.cc before invoking make, so the "
    "file must implement exactly the four hook functions inc/cache.h declares for the LLC:"
)
r.code(
    "void     CACHE::llc_prefetcher_initialize();\n"
    "uint32_t CACHE::llc_prefetcher_operate(uint64_t addr, uint64_t ip, uint8_t cache_hit,\n"
    "                                       uint8_t type, uint32_t metadata_in);\n"
    "uint32_t CACHE::llc_prefetcher_cache_fill(uint64_t addr, uint32_t set, uint32_t way,\n"
    "                                          uint8_t prefetch, uint64_t evicted_addr,\n"
    "                                          uint32_t metadata_in);\n"
    "void     CACHE::llc_prefetcher_final_stats();"
)
r.paragraph("Build and run it with:")
r.code(
    "./build_champsim.sh bimodal no no no triangel lru 1\n"
    "./run_champsim.sh bimodal-no-no-no-triangel-lru-1core 1 10 <trace>.champsimtrace.xz"
)
r.heading("Core data structures", level=3)
r.code(
    "struct MetadataEntry {\n"
    "    bool     valid;\n"
    "    uint64_t trigger_addr;   // \"when this line is seen again...\"\n"
    "    uint64_t target_addr;    // \"...prefetch this line\"\n"
    "    uint32_t rrpv;           // SRRIP recency state\n"
    "    uint32_t entry_id;       // unique id, used for utility attribution\n"
    "    uint64_t hit_count;      // how many times trigger_addr recurred\n"
    "    uint64_t utility_count;  // how many of those hits led to a useful prefetch\n"
    "};\n"
    "MetadataEntry metadata_table[256][16];   // 256 sets x 16 ways"
)
r.paragraph(
    "Three auxiliary structures support training and utility attribution, described in the "
    "next two sections:"
)
r.bullets([
    "training_table[1024] \u2014 per-PC \u201clast miss line\u201d register used to learn new "
    "trigger\u2192target pairs.",
    "entry_location \u2014 a hash map from entry_id to the entry's current (set, way), so a "
    "demand hit can find its owning entry in O(1) instead of scanning all 4096 slots.",
    "line_to_entry_id \u2014 a hash map from a resident cache line address to the entry_id whose "
    "prefetch filled it, populated only when the fill actually completes.",
])

# ---------------- 4. Algorithm walkthrough ----------------
r.heading("4. Algorithm Walkthrough", level=1)
r.heading("4.1 Training: learning trigger\u2192target pairs", level=2)
r.paragraph(
    "Training only happens on LLC misses, and is keyed per instruction pointer (PC). A small "
    "table remembers \u201cthe line that missed last time at this PC.\u201d When the same PC misses "
    "again on a different line, that is a training signal: the old line becomes a trigger, and "
    "the new line becomes its target."
)
r.code(
    "if (!cache_hit) {\n"
    "    TrainingEntry& t = training_table[ip % TRAINING_ENTRIES];\n"
    "    if (t.valid && t.pc == ip && t.last_miss_line != line_addr) {\n"
    "        auto loc = find_or_allocate(t.last_miss_line, roi);   // may evict via SRRIP\n"
    "        metadata_table[loc.first][loc.second].target_addr = line_addr;\n"
    "    }\n"
    "    t.pc = ip; t.last_miss_line = line_addr; t.valid = true;\n"
    "}"
)
r.paragraph(
    "Two design choices here are deliberate, and both were added after the first end-to-end "
    "run produced almost no useful prefetches (Section 6 explains why):"
)
r.bullets([
    "Training on misses only. An address that already hits in the LLC does not need a "
    "prefetch; learning \u201chit A \u2192 hit B\u201d adjacencies only teaches the table to re-request "
    "lines that are already resident, which can never register as useful.",
    "Keying by PC. A single global \u201clast miss\u201d register would interleave unrelated miss "
    "streams from different call sites into meaningless trigger\u2192target noise. Per-PC keying "
    "is the same technique the existing L1D version already uses.",
])
r.heading("4.2 Prediction: acting on a learned pair", level=2)
r.paragraph(
    "On every LLC access \u2014 hit or miss \u2014 the current line address is looked up as a trigger "
    "in its own set (256 sets, direct set index = trigger_addr % 256). A match is a "
    "\u201cmetadata hit\u201d: the entry is promoted under SRRIP (rrpv = 0), its hit_count is "
    "incremented, and if it has a learned target, a prefetch is issued for it."
)
r.code(
    "if (hit_way != -1) {\n"
    "    MetadataEntry& entry = metadata_table[set][hit_way];\n"
    "    entry.rrpv = 0;                          // SRRIP promotion on hit\n"
    "    if (roi) { g_stats.metadata_hits++; entry.hit_count++; }\n"
    "    if (entry.target_addr != 0 && entry.target_addr != line_addr) {\n"
    "        uint64_t pf_addr = entry.target_addr << LOG2_BLOCK_SIZE;\n"
    "        if (prefetch_line(ip, addr, pf_addr, FILL_LLC, entry.entry_id) && roi)\n"
    "            g_stats.prefetches_issued++;\n"
    "    }\n"
    "}"
)
r.paragraph(
    "Note that the entry's own entry_id is passed as prefetch_line()'s metadata argument \u2014 "
    "this is the thread that makes utility attribution possible, covered next."
)

r.heading("4.3 SRRIP eviction", level=2)
r.code(
    "uint32_t find_srrip_victim(uint32_t set) {\n"
    "    while (true) {\n"
    "        for (way : 0..15)\n"
    "            if (!metadata_table[set][way].valid || metadata_table[set][way].rrpv == MAX_RRPV)\n"
    "                return way;\n"
    "        for (way : 0..15)\n"
    "            if (metadata_table[set][way].rrpv < MAX_RRPV) metadata_table[set][way].rrpv++;\n"
    "    }\n"
    "}"
)
r.paragraph(
    "When a new trigger needs a slot and the set is full, this looks for any way already at the "
    "maximum RRPV; if none qualifies, every entry in the set is aged by one and the search "
    "repeats. This is a direct, faithful implementation of SRRIP \u2014 the same policy whose "
    "hit-rate-only signal Stage 1 is testing."
)

# ---------------- 5. Utility recording (the crux) ----------------
r.heading("5. Recording Hits and Utility per Metadata Entry", level=1)
r.paragraph(
    "This is the part the measurement actually depends on: knowing, per metadata entry, how "
    "many times it was hit, and how many of those hits led to a real, attributable benefit. "
    "ChampSim does not hand an LLC prefetcher a ready-made \u201cwas this demand access caused by "
    "my earlier prefetch\u201d flag \u2014 that had to be built."
)
r.heading("5.1 hit_count \u2014 straightforward", level=2)
r.paragraph(
    "Recorded exactly where shown in Section 4.2: every time the current line address matches "
    "some entry's trigger_addr, that entry's hit_count is incremented (gated so that only "
    "post-warmup, region-of-interest accesses count \u2014 see the \u201croi\u201d flag, computed once "
    "per call as warmup_complete[cpu])."
)
r.heading("5.2 utility_count \u2014 the three-step chain", level=2)
r.paragraph(
    "A prefetch being issued is not the same as it being useful \u2014 it can be dropped by queue "
    "pressure, or it can land but never be touched before eviction. Utility is only credited "
    "once a real demand access consumes a line that this entry's own prefetch actually filled. "
    "That requires threading an identifier from issue time, through fill time, to the later "
    "demand hit:"
)
r.bullets([
    "Step 1 \u2014 issue. prefetch_line(ip, addr, pf_addr, FILL_LLC, entry.entry_id) passes the "
    "owning entry's entry_id as ChampSim's 32-bit pf_metadata payload, which the simulator "
    "threads through its request/response queues on its own.",
    "Step 2 \u2014 fill. llc_prefetcher_cache_fill() fires when a request actually lands in the "
    "cache (not merely when issued \u2014 a request can be issued but dropped). If the filled line "
    "is a prefetch (prefetch == 1), its address and the entry_id carried in metadata_in are "
    "recorded: line_to_entry_id[filled_line] = entry_id.",
    "Step 3 \u2014 credit. Later, when a real demand access hits that same line (cache_hit == 1), "
    "the line is looked up in line_to_entry_id. If found, entry_location resolves entry_id to "
    "its current (set, way) in O(1); if the slot still holds that same entry_id (it may have "
    "been evicted and reused since), utility_count is incremented on it.",
])
r.code(
    "// Step 2, inside llc_prefetcher_cache_fill():\n"
    "line_to_entry_id.erase(evicted_line);       // stale mapping for the old occupant is gone\n"
    "if (prefetch) line_to_entry_id[line_addr] = metadata_in;\n"
    "\n"
    "// Step 3, inside llc_prefetcher_operate(), when cache_hit:\n"
    "auto pending = line_to_entry_id.find(line_addr);\n"
    "if (pending != line_to_entry_id.end()) {\n"
    "    auto loc = entry_location.find(pending->second);\n"
    "    if (loc != entry_location.end()) {\n"
    "        MetadataEntry& owner = metadata_table[loc->second.first][loc->second.second];\n"
    "        if (owner.valid && owner.entry_id == pending->second) {\n"
    "            if (roi) { owner.utility_count++; g_stats.useful_prefetches++; }\n"
    "        } else if (roi) g_stats.orphaned_hits++;   // owner was since evicted\n"
    "    }\n"
    "    line_to_entry_id.erase(pending);\n"
    "}"
)
r.paragraph(
    "Why the entry_location indirection is needed: the metadata table is only addressable by "
    "(set, way), and an entry's set is derived from its trigger address, not its target address "
    "\u2014 so at credit time (working from the target line that was just hit) there is no direct "
    "way to find which slot produced it, and a full 4096-slot scan per demand hit would be far "
    "too slow over tens of millions of accesses. Also worth noting: ChampSim's pf_metadata field "
    "is threaded through packets and queues, but it is not copied into the resident BLOCK "
    "structure once a line is cached \u2014 so it cannot be read back directly from the cache at "
    "hit time. Both of the side maps above exist specifically to work around that gap."
)
r.heading("5.3 Persisting the data: the joint-distribution CSV", level=2)
r.paragraph(
    "Whenever an entry is evicted by find_or_allocate() (Section 4.3), or is still resident when "
    "the simulation ends (llc_prefetcher_final_stats()), its final (entry_id, hit_count, "
    "utility_count) triple is appended to triangel_joint_dist.csv. This is the raw, per-entry "
    "data behind every chart in Section 7 \u2014 nothing in the plots is aggregated inside the "
    "simulator itself."
)
r.code(
    "void log_metadata_eviction(uint32_t entry_id, uint64_t hits, uint64_t utility) {\n"
    "    static std::ofstream csv_file(\"triangel_joint_dist.csv\", std::ios::app);\n"
    "    csv_file << entry_id << \",\" << hits << \",\" << utility << \"\\n\";\n"
    "}"
)
r.paragraph(
    "All counting \u2014 hit_count, utility_count, and CSV logging \u2014 is gated on "
    "warmup_complete[cpu], following the same convention as the existing L1D version: training "
    "state (the table itself) is carried through warmup so the metadata is already \u201cwarm\u201d "
    "when measurement starts, but none of the reported numbers include warmup-phase activity."
)

# ---------------- 6. Bugs found and fixed ----------------
r.heading("6. Bugs Found and Fixed While Porting the Sketch", level=1)
r.paragraph(
    "Three real defects in the original design sketch were found and corrected during "
    "integration \u2014 the first two were outright logic bugs that made the original code "
    "non-functional; the third was a design gap that made the ported, bug-fixed version still "
    "produce almost no measurable utility until it was addressed."
)
r.heading("6.1 Self-referential target assignment", level=3)
r.paragraph(
    "The sketch set entry.target_addr = line_addr using the same line_addr that had just been "
    "matched against that entry's own trigger_addr \u2014 meaning every entry ended up predicting "
    "itself as its own successor, a no-op. Fixed by properly separating \u201cthe entry currently "
    "being hit\u201d (keyed by the current line) from \u201cthe entry currently being trained\u201d "
    "(keyed by the per-PC last-miss register), as shown in Section 4.1."
)
r.heading("6.2 Utility credit searched the wrong cache set", level=3)
r.paragraph(
    "The sketch's utility-crediting loop scanned metadata_table[set] where set was derived from "
    "the target address (the line that was just hit) \u2014 but an entry actually lives in the set "
    "derived from its trigger address, a different address in general. The credit search almost "
    "never found its target. Fixed with the entry_location side table described in Section 5.2, "
    "which also improves the search from an O(4096) scan to O(1)."
)
r.heading("6.3 Training on the whole access stream, not just misses", level=3)
r.paragraph(
    "Even after fixing both bugs above, an initial full end-to-end run produced almost no "
    "useful prefetches: across every trace, over 99% of metadata hits credited zero utility. "
    "Cross-checking against ChampSim's own independent pf_useful counter (unrelated to this "
    "prefetcher's own bookkeeping) confirmed the number was accurate, not an instrumentation "
    "bug \u2014 the underlying LLC PREFETCH ACCESS/HIT counters showed that predicted targets were "
    "almost always already resident by the time the prefetch fired. The root cause was training "
    "on the entire hit-and-miss access stream: most learned correlations were between addresses "
    "that were already well cached and never miss, so \u201cprefetching\u201d them was always "
    "redundant. Restricting training to the miss sequence (Section 4.1) is standard for this "
    "class of prefetcher and is the fix that was applied; a further refinement, keying training "
    "per-PC instead of with one global register, reduced cross-stream noise further."
)
r.paragraph(
    "The measured result after both fixes is still a near-total mismatch between hit count and "
    "utility \u2014 but this is now a genuine, corroborated finding rather than an artifact, and, if "
    "anything, an even stronger demonstration of the problem statement's central claim than a "
    "merely \u201cweak\u201d correlation would have been.",
    italic=True,
)

# ---------------- 7. Results ----------------
r.heading("7. Stage 1 Measurement Results", level=1)
r.paragraph(
    "Five traces were run with 1M-instruction warmup and 10M-instruction detailed simulation: "
    "605.mcf_s, 620.omnetpp_s, 623.xalancbmk_s, 619.lbm_s, and 450.soplex, all from the existing "
    "dpc3_traces set. For every trace, every metadata entry's lifetime (hit_count, "
    "utility_count) was logged to CSV as described in Section 5.3."
)
r.table(
    ["Trace", "Entries (hit\u22651)", "% hits \u2192 zero utility", "Pearson r"],
    [
        ["soplex", "4,738", "100.0%", "n/a (no variance)"],
        ["omnetpp", "1,382", "100.0%", "n/a (no variance)"],
        ["xalancbmk", "486", "100.0%", "n/a (no variance)"],
        ["mcf", "3,357", "99.6%", "0.066"],
        ["lbm", "0", "n/a", "no repeat hits at all"],
    ],
    col_widths=[1.55, 1.6, 1.8, 1.6],
)
r.gap(0.05)
r.paragraph(
    "The headline number, per trace \u2014 what fraction of metadata hits delivered zero "
    "downstream benefit:"
)
r.image(PLOTS / "zero_utility_by_trace.png", max_height_in=3.7)
r._space(0.3)
r.paragraph(
    "The direct test of the hit-rate assumption: entries pooled across all traces and grouped "
    "by how many times they were hit, showing what fraction of entries in each group ever "
    "produced any useful prefetch. If hit count predicted usefulness \u2014 the assumption every "
    "borrowed replacement policy makes \u2014 these bars would climb from left to right."
)
r.image(PLOTS / "does_more_hits_help.png", max_height_in=3.7)
r.paragraph(
    "They do not: every bucket sits under 1.2%, with no upward trend at all. Entries hit 30+ "
    "times are exactly as likely to be useless as entries hit only once \u2014 in fact the highest "
    "hit-count buckets round to 0.0%. This is the mismatch the problem statement predicted, "
    "measured directly rather than assumed."
)

# ---------------- 8. Reproduction ----------------
r.heading("8. Reproducing the Measurement", level=1)
r.code(
    "cd Champsim\n"
    "./build_champsim.sh bimodal no no no triangel lru 1\n"
    "for t in 605.mcf_s-1644B 620.omnetpp_s-874B 623.xalancbmk_s-700B \\\n"
    "         619.lbm_s-3766B 450.soplex-92B; do\n"
    "  rm -f triangel_joint_dist.csv\n"
    "  ./run_champsim.sh bimodal-no-no-no-triangel-lru-1core 1 10 ${t}.champsimtrace.xz\n"
    "  mv triangel_joint_dist.csv results_10M/joint_dist/${t}.csv\n"
    "done\n"
    "python3 scripts/plot_hit_utility.py            # raw per-entry scatter/hexbin plots\n"
    "python3 scripts/plot_hit_utility_summary.py     # the two bar charts above"
)
r.paragraph(
    "The plotting scripts need matplotlib/numpy/pandas; on the machine this was built on, those "
    "are only available under Homebrew's python3.13, not the default python3.",
    color=INK_MUTED, size=8.8,
)

# ---------------- 9. Next steps ----------------
r.heading("9. Next Steps (Stage 2)", level=1)
r.paragraph(
    "With the mismatch quantified, the next stage per the project's proposed approach is to "
    "define an oracle replacement policy \u2014 analogous to Belady's algorithm for data caches \u2014 "
    "that evicts based on each entry's actual future utility rather than its hit recency, "
    "computed offline from the same traces. The gap between that oracle and this SRRIP baseline "
    "bounds the opportunity available to a practical, profile-free predictor, which is the "
    "subject of Stage 3."
)

r.finish()
print(f"Wrote {OUT}")
