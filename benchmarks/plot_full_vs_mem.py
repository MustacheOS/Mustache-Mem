"""Draws benchmarks/full_vs_mustache_mem.png from the files in benchmarks/raw.
Use: python plot_full_vs_mem.py RAW_FOLDER UNUSED OUTPUT.png (needs matplotlib)."""
import json, glob, os, csv, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
R, S, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
J = lambda f: json.load(open(os.path.join(R, f)))
def rows(*fs):
    out = []
    for f in fs: out += J(f)["rows"]
    return out
def agg(rs, mode, val):
    d = {}
    for r in rs:
        if r.get("mode") == mode and r.get(val) is not None: d.setdefault(r["D"], []).append(r[val])
    return sorted((k, max(v)) for k, v in d.items())
# Gemma 26B int4
g = rows("u4_nocap_1k_32k.json", "u4_nocap_49k.json", "u4_nocap_full_66k_131k.json", "u4_nocap_memonly_1k_32k.json", "u4_nocap_memonly_66k.json", "u4_nocap_memonly_98k_131k.json")
g_ok = [r for r in g if r.get("mode") != "full" or r.get("ok")]
gf_v = agg(g_ok, "full", "peak_gb"); gf_t = agg(g_ok, "full", "prompt_tokens")
big = [J(f"ram_int4_full_{d}.json")["rows"][0]["full"] | {"D": d} for d in (73728, 81920, 90112, 94208)]
gf_v = sorted(dict(gf_v + [(b["D"], b["vram_gb"]) for b in big]).items()); gf_t = sorted(dict(gf_t + [(b["D"], b["D"] + 30) for b in big]).items())
gf_ram = [(b["D"], b["sys_ram_used_gb"]) for b in big]; gf_srv = [(b["D"], b["ram_private_gb"]) for b in big]
g_fail = [98304, 131072]
gmo = rows("u4_nocap_memonly_1k_32k.json", "u4_nocap_memonly_66k.json", "u4_nocap_memonly_98k_131k.json")
gw_v = agg(gmo, "mem_write", "peak_gb"); gr_v = agg(gmo, "mem", "peak_gb"); gw_c = agg(g, "mem_write", "llm_calls"); gr_t = agg(g, "mem", "prompt_tokens")
for d in (524288, 950000):
    x = J(f"ram_int4_mem_{d}.json")["rows"][0]
    gw_v.append((d, x["mem_write"]["vram_gb"])); gr_v.append((d, x["mem_read"]["vram_gb"])); gw_c.append((d, x["mem_write"]["spans"]))
gm_ram_w = [(d, J(f"ram_int4_mem_{d}.json")["rows"][0]["mem_write"]["sys_ram_used_gb"]) for d in (524288, 950000)]
gm_ram_r = [(d, J(f"ram_int4_mem_{d}.json")["rows"][0]["mem_read"]["sys_ram_used_gb"]) for d in (524288, 950000)]
# Qwen
qf = J("qwen35_vram_full_1k_131k.json")["rows"]; qm = J("qwen35_vram_mem_1k_131k.json")["rows"]
qf_v = agg(qf, "full", "peak_gb"); qf_t = agg(qf, "full", "prompt_tokens")
qw_v = agg(qm, "mem_write", "peak_gb"); qr_v = agg(qm, "mem", "peak_gb"); qw_c = agg(qm, "mem_write", "llm_calls"); qr_t = agg(qm, "mem", "prompt_tokens")
def suite_ram(f):
    v = [float(r["sys_used_gb"]) for r in csv.DictReader(open(f)) if float(r["suite_private_gb"]) > 0]
    return min(v), max(v)
s_g, s_q = suite_ram(os.path.join(R, "ram_int4_26b_1.1.0.csv")), suite_ram(os.path.join(R, "ram_qwen35_1.1.0.csv"))

SUMMARY = ("Gemma 4 26B, saved with Mustache-Mem (stock at 94k, its longest run, compared with Mustache-Mem at 950k, 10 times longer)\n"
 "GPU memory (VRAM), peak : stock 15.85 GiB | Mustache-Mem write 14.82 GiB (1.03 GiB less), read 14.24 GiB (1.61 GiB less)\n"
 "VRAM above the model    : stock 1.39 GiB   | Mustache-Mem 0.36 GiB or less (74% less)\n"
 "PC RAM used             : stock 47.8 GiB   | Mustache-Mem write 28.5 GiB (19.2 GiB less), read 14.8 GiB (32.9 GiB less)\n"
 "Model server RAM        : stock 46.4 GiB   | Mustache-Mem 16.7 GiB (29.7 GiB less)\n"
 "From 96k: stock cannot run at all. Mustache-Mem runs to 950k. Qwen stock did not fail up to 128k.")
RED, BLUE, LB, GR = "#c0392b", "#1f5fa8", "#6fa8dc", "#888888"
fig, ax = plt.subplots(4, 2, figsize=(14, 19.5), sharex=True)
kfmt = FuncFormatter(lambda x, _: "1M" if x >= 1e6 else f"{x/1024:g}k")
def P(a, pts, **k):
    if pts: a.plot([p[0] for p in pts], [p[1] for p in pts], **k)
for c, (name, idle) in enumerate((("Gemma 4 26B MoE, OpenVINO INT4, KV cache u4", 14.462), ("Qwen4-35B-Bitcos-Ternary-Hybrid-Uncensored", None))):
    a = ax[0, c]; a.set_title(name, fontsize=13, weight="bold")
    if c == 0:
        P(a, gf_v, color=RED, marker="o", lw=2.5, label="Stock (full history): read all text (1 call)")
        P(a, gw_v, color=BLUE, marker="s", lw=2, label="Mustache-Mem WRITE (short calls)")
        P(a, gr_v, color=LB, marker="o", lw=2, ls="--", label="Mustache-Mem READ (1 short call)")
        for d in g_fail: a.axvline(d, color=RED, ls=":", lw=1.5)
        a.axvspan(96000, 1.2e6, color=RED, alpha=.07, hatch="//", lw=0)
        yl = a.get_ylim(); ym = yl[0] + .62 * (yl[1] - yl[0]) if a.get_yscale() == "linear" else 3e3
        a.text(330000, ym, "STOCK BLOCKED\nfrom 96k:\nout of GPU\nmemory", color=RED, fontsize=10, weight="bold", ha="center", va="center",
               bbox=dict(fc="white", ec=RED, lw=1.5))
        a.plot(g_fail, [15.84, 15.84], "X", color=RED, ms=16, mec="k", label="Stock BLOCKED (failed run)")
        a.text(140000, 16.25, "stock fails at 96k and 128k:\none 4.4 GiB GPU buffer is too large", color=RED, fontsize=9, va="top")
        a.axhline(idle, color=GR, ls=":", lw=1); a.text(1100, idle - 0.08, "model only: 14.46 GiB", color=GR, fontsize=9, va="top")
        a.axhline(16.0, color="k", lw=1); a.text(1100, 16.02, "card limit: 16 GiB (A770)", fontsize=9, va="bottom")
        a.set_ylim(14.0, 16.3)
    else:
        P(a, qf_v, color=RED, marker="o", lw=2.5, label="Stock (full history)")
        P(a, qw_v, color=BLUE, marker="s", lw=2, label="Mustache-Mem WRITE")
        P(a, qr_v, color=LB, marker="o", lw=2, ls="--", label="Mustache-Mem READ")
        a.axhline(16.0, color="k", lw=1); a.set_ylim(13.5, 16.3)
        a.text(1100, 13.6, "With full history, Qwen VRAM also stays near 15.3 GiB to 131k.\nWhere its server keeps the KV cache was not measured.", fontsize=9, color=GR)
    a.set_ylabel("GPU memory (VRAM), GiB, peak"); a.legend(loc="center left", fontsize=9); a.grid(alpha=.3)
    a = ax[1, c]
    if c == 0:
        P(a, gf_ram, color=RED, marker="o", lw=2.5, label="Stock (full history): whole PC RAM used")
        P(a, gf_srv, color=RED, marker="^", lw=1.5, ls="--", label="Stock (full history): model server private memory")
        P(a, gm_ram_w, color=BLUE, marker="s", lw=2, label="Mustache-Mem WRITE: whole PC RAM used")
        P(a, gm_ram_r, color=LB, marker="o", lw=2, ls="--", label="Mustache-Mem READ: whole PC RAM used")
        a.fill_between([1024, 32768], *s_g, color=LB, alpha=.35, label=f"Mustache-Mem 1.1.0 suite, 1k to 32k: {s_g[0]:.1f} to {s_g[1]:.1f} GiB")
        for d in g_fail: a.axvline(d, color=RED, ls=":", lw=1.5)
        a.axvspan(96000, 1.2e6, color=RED, alpha=.07, hatch="//", lw=0)
        yl = a.get_ylim(); ym = yl[0] + .62 * (yl[1] - yl[0]) if a.get_yscale() == "linear" else 3e3
        a.text(330000, ym, "STOCK BLOCKED\nfrom 96k:\nout of GPU\nmemory", color=RED, fontsize=10, weight="bold", ha="center", va="center",
               bbox=dict(fc="white", ec=RED, lw=1.5))
    else:
        a.fill_between([1024, 32768], *s_q, color=LB, alpha=.35, label=f"Mustache-Mem 1.1.0 suite, 1k to 32k: {s_q[0]:.1f} to {s_q[1]:.1f} GiB")
        a.text(1500, 8, "Stock CPU RAM for Qwen was not measured.", fontsize=10, color=GR)
    a.axhline(48, color="k", lw=1); a.text(200000 if c == 0 else 1100, 49, "PC RAM: 48 GiB", fontsize=9)
    a.set_ylim(0, 56); a.set_ylabel("CPU RAM, GiB"); a.legend(loc="center left", fontsize=9); a.grid(alpha=.3)
    a = ax[2, c]
    P(a, gf_t if c == 0 else qf_t, color=RED, marker="o", lw=2.5, label="Stock (full history): tokens in the one prompt")
    P(a, gr_t if c == 0 else qr_t, color=LB, marker="o", lw=2, ls="--", label="Mustache-Mem READ: tokens in the prompt")
    if c == 0:
        for d in g_fail: a.axvline(d, color=RED, ls=":", lw=1.5)
        a.axvspan(96000, 1.2e6, color=RED, alpha=.07, hatch="//", lw=0)
        yl = a.get_ylim(); ym = yl[0] + .62 * (yl[1] - yl[0]) if a.get_yscale() == "linear" else 3e3
        a.text(330000, ym, "STOCK BLOCKED\nfrom 96k:\nout of GPU\nmemory", color=RED, fontsize=10, weight="bold", ha="center", va="center",
               bbox=dict(fc="white", ec=RED, lw=1.5))
    a.set_yscale("log"); a.set_ylabel("Tokens the model reads in one call"); a.legend(loc="upper left", fontsize=9); a.grid(alpha=.3, which="both")
    a = ax[3, c]
    P(a, gw_c if c == 0 else qw_c, color=BLUE, marker="s", lw=2, label="Mustache-Mem WRITE: short calls (one for each part with a number)")
    P(a, [(d, 1) for d, _ in (gf_t if c == 0 else qf_t)], color=RED, marker="o", lw=2.5, label="Stock (full history): 1 call for each question")
    P(a, [(d, 1) for d, _ in (gr_v if c == 0 else qr_v)], color=LB, marker="o", lw=2, ls="--", label="Mustache-Mem READ: 1 call (plus 1 for keys)")
    a.set_yscale("log"); a.set_ylabel("Model calls for one text"); a.legend(loc="center right", fontsize=9); a.grid(alpha=.3, which="both")
    a.set_xscale("log", base=2); a.xaxis.set_major_formatter(kfmt); a.set_xlabel("Length of the text (tokens)")
    a.set_xticks([1024, 4096, 16384, 32768, 131072, 524288, 950000]); a.set_xticklabels(["1k", "4k", "16k", "32k", "128k", "512k", "950k"], rotation=0)
fig.suptitle("Stock (full history) compared with Mustache-Mem, on one Intel Arc A770 (16 GiB) and a PC with 48 GiB RAM", fontsize=15, weight="bold")
fig.text(0.5, 0.045, SUMMARY, ha="center", va="bottom", fontsize=10.5, family="monospace", multialignment="left", bbox=dict(fc="#f4f8fc", ec=BLUE))
fig.text(0.5, 0.005, "Sources (benchmarks/raw in MustacheOS/Mustache-Mem): u4_nocap_*.json and ram_int4_*.json (Gemma), qwen35_vram_*.json (Qwen), "
         "1.1.0 suite RAM logs (ram_*_1.1.0.csv).\nEach point is a measured value; a gap means no measurement. Mustache-Mem VRAM points are from runs with no full-history call before them.\n"
         "WRITE = the model reads one short part of the text and writes a key and a value (at most 64 new tokens).\n"
         "READ = the model writes 3 to 5 keys, then reads the question and 3 candidates (at most 64, then 16 new tokens).", ha="center", fontsize=9)
fig.tight_layout(rect=(0, 0.125, 1, 0.97)); fig.savefig(OUT, dpi=130)
print("saved", OUT)
