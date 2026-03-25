#!/usr/bin/env python3
"""
NCAA Tournament — Data-Driven Bracket Analysis
===============================================
Usage:
    python analysis.py --year 2026 --gender mens
    python analysis.py --year 2026 --gender womens
    python analysis.py --year 2026 --gender both

Outputs:
    data/<year>/<gender>/analysis_report.txt
    data/<year>/<gender>/charts/analysis_<year>_<gender>.png

Adding a new year:
    1. Create data/<year>/mens/efficiency.json
    2. Create data/<year>/womens/efficiency.json
    3. Run the script with --year <year>
"""

import argparse
import json
import os
import sys
import warnings
from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.gridspec import GridSpec

warnings.filterwarnings("ignore")

# ── PATHS ─────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).parent
DATA_DIR = ROOT / "data"

# ── CHAMPION PROFILES ─────────────────────────────────────────────────────────
# Historical benchmarks differ between men's and women's tournaments.
# Men's:   Fox Sports Research — 24 champions since 2001 (KenPom era)
# Women's: Based on ESPN/NCAA research — efficiency profiles of 20 champions since 2004

CHAMPION_PROFILES = {
    "mens": {
        "AdjO_rank_cutoff": 21,   # 23/24 champs ranked top-21 AdjO
        "AdjD_rank_cutoff": 31,   # 23/24 champs ranked top-31 AdjD
        "AdjEM_rank_cutoff": 25,  # all 24 champs top-25 AdjEM
        "SimPct_cutoff": 3.0,     # meaningful simulation %
        "Q1W_cutoff": 7,          # 7+ Quad 1 wins
        "seed_cutoff": 4,         # 18/25 champs were 1-seeds; 1-4 seeds realistic
    },
    "womens": {
        "AdjO_rank_cutoff": 15,   # women's champs even more dominant offensively
        "AdjD_rank_cutoff": 20,   # elite defenses define women's champions
        "AdjEM_rank_cutoff": 20,
        "SimPct_cutoff": 5.0,
        "Q1W_cutoff": 8,
        "seed_cutoff": 3,         # women's tournament more top-heavy; 1-3 seeds
    },
}

# ── THEME ──────────────────────────────────────────────────────────────────────
GENDER_ACCENT = {
    "mens":   {"primary": "#00b4d8", "secondary": "#e94560", "title_prefix": "MEN'S"},
    "womens": {"primary": "#e879f9", "secondary": "#f5a623", "title_prefix": "WOMEN'S"},
}

BG    = "#0a0f1e"
PANEL = "#111827"
TEXT  = "#f1f5f9"
MUTED = "#94a3b8"

# ── DATA LOADING ───────────────────────────────────────────────────────────────

def load_efficiency(year: int, gender: str) -> pd.DataFrame:
    path = DATA_DIR / str(year) / gender / "efficiency.json"
    if not path.exists():
        raise FileNotFoundError(
            f"No efficiency data found at {path}\n"
            f"Create data/{year}/{gender}/efficiency.json to run this analysis."
        )
    with open(path) as f:
        raw = json.load(f)

    teams = raw.get("teams", raw)   # support both {"teams": [...]} and flat [...]
    df = pd.DataFrame(teams)

    required = ["team", "seed", "region", "AdjO", "AdjD", "AdjEM", "AdjT", "Q1W", "SimPct"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"efficiency.json missing columns: {missing}")

    return df


def load_bracket(year: int, gender: str) -> dict:
    path = DATA_DIR / str(year) / gender / "bracket.json"
    if not path.exists():
        return {}
    with open(path) as f:
        return json.load(f)


# ── ANALYSIS ───────────────────────────────────────────────────────────────────

def rank_metrics(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for metric in ["AdjO", "AdjD", "AdjEM", "SimPct", "Q1W"]:
        ascending = (metric == "AdjD")
        df[f"{metric}_rank"] = df[metric].rank(ascending=ascending, method="min").astype(int)
    return df


def score_champion_profile(df: pd.DataFrame, profile: dict) -> pd.DataFrame:
    df = df.copy()
    def _score(row):
        s = 0
        if row["AdjO_rank"]  <= profile["AdjO_rank_cutoff"]:  s += 1
        if row["AdjD_rank"]  <= profile["AdjD_rank_cutoff"]:  s += 1
        if row["AdjEM_rank"] <= profile["AdjEM_rank_cutoff"]: s += 1
        if row["SimPct"]     >= profile["SimPct_cutoff"]:     s += 1
        if row["Q1W"]        >= profile["Q1W_cutoff"]:        s += 1
        if row["seed"]       <= profile["seed_cutoff"]:       s += 1
        return s
    df["ChampScore"] = df.apply(_score, axis=1)
    return df


def compute_region_difficulty(df: pd.DataFrame) -> dict:
    result = {}
    for region in df["region"].unique():
        rdf = df[df["region"] == region]
        gauntlet = rdf[rdf["seed"].isin([2, 3, 4])]["AdjEM"].mean()
        seed1_em = rdf[rdf["seed"] == 1]["AdjEM"].values
        seed1    = rdf[rdf["seed"] == 1]["team"].values
        result[region] = {
            "gauntlet":  round(gauntlet, 2),
            "seed1_em":  float(seed1_em[0]) if len(seed1_em) else 0,
            "seed1":     seed1[0] if len(seed1) else "—",
            "gap":       round(float(seed1_em[0]) - gauntlet, 2) if len(seed1_em) else 0,
        }
    return result


def flag_upsets(df: pd.DataFrame) -> list:
    flags = []
    matchups = [(1,16),(8,9),(5,12),(4,13),(6,11),(3,14),(7,10),(2,15)]
    for region in df["region"].unique():
        rdf = df[df["region"] == region]
        for top_seed, bot_seed in matchups:
            top = rdf[rdf["seed"] == top_seed]
            bot = rdf[rdf["seed"] == bot_seed]
            if top.empty or bot.empty:
                continue
            diff = top["AdjEM"].values[0] - bot["AdjEM"].values[0]
            if diff < 8:
                flags.append({
                    "region":   region,
                    "matchup":  f"({top_seed}) {top['team'].values[0]} vs ({bot_seed}) {bot['team'].values[0]}",
                    "gap":      round(diff, 1),
                    "level":    "🚨 HIGH" if diff < 4 else "⚠️  MOD",
                })
    return sorted(flags, key=lambda x: x["gap"])


# ── TEXT REPORT ────────────────────────────────────────────────────────────────

def build_report(df: pd.DataFrame, year: int, gender: str,
                 region_diff: dict, upsets: list) -> str:
    title = GENDER_ACCENT[gender]["title_prefix"]
    lines = []
    lines.append("=" * 70)
    lines.append(f"  {year} NCAA {title} TOURNAMENT — DATA-DRIVEN ANALYSIS")
    lines.append(f"  Metrics: AdjEM · AdjO · AdjD · Q1 Wins · Simulation % · Seed")
    lines.append("=" * 70)

    lines.append("\n📊 CONTENDER SCORECARD (out of 6 champion profile criteria)")
    lines.append("-" * 70)
    contenders = df[df["ChampScore"] >= 4].sort_values(
        ["ChampScore", "AdjEM"], ascending=False
    )
    lines.append(f"{'Team':<20} {'Seed':>4} {'Region':<10} {'AdjEM':>7} "
                 f"{'AdjO':>7} {'AdjD':>7} {'Q1W':>5} {'Sim%':>6} {'Score':>6}")
    lines.append("-" * 70)
    for _, r in contenders.iterrows():
        lines.append(
            f"{r['team']:<20} {int(r['seed']):>4} {r['region']:<10} "
            f"{r['AdjEM']:>7.1f} {r['AdjO']:>7.1f} {r['AdjD']:>7.1f} "
            f"{int(r['Q1W']):>5} {r['SimPct']:>6.1f} {int(r['ChampScore']):>5}/6"
        )

    lines.append("\n\n🗺️  REGION DIFFICULTY (avg AdjEM seeds 2-4 = gauntlet for the 1-seed)")
    lines.append("-" * 50)
    for region, info in sorted(region_diff.items(), key=lambda x: -x[1]["gauntlet"]):
        bar = "█" * max(1, int(info["gauntlet"] / 2))
        lines.append(f"  {region:<12} {info['gauntlet']:>5.1f}  {bar}  ← {info['seed1']}")

    lines.append("\n\n⚠️  UPSET ALERT FLAGS (AdjEM gap < 8 pts/100 possessions)")
    lines.append("-" * 65)
    for f in upsets:
        lines.append(f"  {f['level']}  [{f['region']:<6}] {f['matchup']:<45}  gap: {f['gap']}")

    lines.append("\n\n🏆 DATA BRACKET — FINAL FOUR PROJECTION")
    lines.append("-" * 50)
    for region in df["region"].unique():
        rdf = df[df["region"] == region].sort_values(
            ["ChampScore", "AdjEM"], ascending=False
        )
        w = rdf.iloc[0]
        lines.append(f"  {region:<12} → {w['team']} "
                     f"(AdjEM: {w['AdjEM']:.1f}, Score: {int(w['ChampScore'])}/6)")

    champ = df.sort_values(["ChampScore", "AdjEM"], ascending=False).iloc[0]
    lines.append(f"\n  🥇 PROJECTED CHAMPION: {champ['team'].upper()}")
    lines.append(f"     AdjEM: {champ['AdjEM']:.1f} | AdjO: {champ['AdjO']:.1f} | "
                 f"AdjD: {champ['AdjD']:.1f} | SimPct: {champ['SimPct']:.1f}%")

    lines.append("\n\n📈 CINDERELLA WATCH (Seeds 10-15 with positive AdjEM)")
    lines.append("-" * 60)
    cins = df[(df["seed"] >= 10) & (df["AdjEM"] > 0)].sort_values("AdjEM", ascending=False)
    for _, r in cins.iterrows():
        lines.append(f"  ({int(r['seed'])}) {r['team']:<22} AdjEM: {r['AdjEM']:>5.1f} "
                     f"AdjO: {r['AdjO']:.1f}  [{r['region']}]")

    return "\n".join(lines)


# ── VISUALISATION ──────────────────────────────────────────────────────────────

def build_charts(df: pd.DataFrame, year: int, gender: str,
                 region_diff: dict, upsets: list, out_path: Path):

    accent  = GENDER_ACCENT[gender]
    title   = accent["title_prefix"]
    primary = accent["primary"]
    sec_col = accent["secondary"]

    plt.rcParams.update({
        "figure.facecolor": BG, "axes.facecolor": PANEL,
        "text.color": TEXT, "axes.labelcolor": TEXT,
        "xtick.color": MUTED, "ytick.color": MUTED,
        "axes.edgecolor": "#1e293b", "grid.color": "#1e293b",
        "font.family": "monospace",
    })

    # Unique region colours
    regions = df["region"].unique()
    region_palette = [primary, sec_col, "#4ade80", "#f59e0b",
                      "#818cf8", "#fb7185", "#34d399", "#60a5fa"]
    reg_color = {r: region_palette[i % len(region_palette)] for i, r in enumerate(regions)}

    fig = plt.figure(figsize=(20, 22))
    fig.patch.set_facecolor(BG)
    gs  = GridSpec(3, 2, figure=fig, hspace=0.45, wspace=0.32,
                   top=0.93, bottom=0.04, left=0.06, right=0.97)

    # ── Chart 1: AdjO vs AdjD scatter ────────────────────────────────────────
    ax1 = fig.add_subplot(gs[0, :])
    contenders = df[df["ChampScore"] >= 5]
    others     = df[df["ChampScore"] < 5]

    for _, r in others.iterrows():
        ax1.scatter(r["AdjO"], r["AdjD"], color=reg_color[r["region"]],
                    alpha=0.22, s=38, zorder=2)
    for _, r in contenders.iterrows():
        ax1.scatter(r["AdjO"], r["AdjD"], color=reg_color[r["region"]],
                    s=130, zorder=4, edgecolors="white", linewidths=0.8)
        ax1.annotate(r["team"], (r["AdjO"], r["AdjD"]),
                     textcoords="offset points", xytext=(6, 3),
                     fontsize=8, fontweight="bold", color=reg_color[r["region"]])

    adjO_cut = df.nlargest(21, "AdjO")["AdjO"].min()
    adjD_cut = df.nsmallest(31, "AdjD")["AdjD"].max()
    ax1.axvline(adjO_cut, color="#ffd700", ls="--", lw=1, alpha=0.5)
    ax1.axhline(adjD_cut, color="#ffd700", ls="--", lw=1, alpha=0.5)

    ax1.set_xlabel("Adjusted Offensive Efficiency (AdjO)", fontsize=10)
    ax1.set_ylabel("Adjusted Defensive Efficiency (AdjD) — lower = better", fontsize=10)
    ax1.set_title(
        f"{year} {title} NCAA TOURNAMENT — OFFENSIVE vs DEFENSIVE EFFICIENCY\n"
        "Highlighted = 5+ champion profile matches · Dashed = historical champion threshold",
        fontsize=12, fontweight="bold", pad=10)
    ax1.invert_yaxis()
    ax1.grid(True, alpha=0.3)
    patches = [mpatches.Patch(color=reg_color[r], label=r) for r in regions]
    ax1.legend(handles=patches, loc="lower right", fontsize=9,
               facecolor=PANEL, edgecolor="#334155")

    # ── Chart 2: Champion profile scores ─────────────────────────────────────
    ax2 = fig.add_subplot(gs[1, 0])
    top16 = df.nlargest(16, ["ChampScore", "AdjEM"]).sort_values(
        ["ChampScore", "AdjEM"], ascending=[True, True])
    colors_bar = [reg_color[r] for r in top16["region"]]
    bars = ax2.barh(top16["team"], top16["ChampScore"], color=colors_bar, alpha=0.85, height=0.7)
    for bar, score in zip(bars, top16["ChampScore"]):
        ax2.text(bar.get_width() + 0.05, bar.get_y() + bar.get_height() / 2,
                 f"{int(score)}/6", va="center", fontsize=9, fontweight="bold")
    ax2.set_xlim(0, 7.5)
    ax2.axvline(5, color="#ffd700", ls="--", lw=1, alpha=0.6, label="Contender threshold")
    ax2.set_xlabel("Champion Profile Score (out of 6)", fontsize=9)
    ax2.set_title("CHAMPION PROFILE MATCH\nHistorical champion criteria",
                  fontsize=11, fontweight="bold", pad=8)
    ax2.legend(fontsize=8, facecolor=PANEL, edgecolor="#334155")
    ax2.grid(axis="x", alpha=0.3)

    # ── Chart 3: Region difficulty ────────────────────────────────────────────
    ax3 = fig.add_subplot(gs[1, 1])
    rkeys    = list(region_diff.keys())
    gauntlet = [region_diff[r]["gauntlet"] for r in rkeys]
    gaps     = [region_diff[r]["gap"]      for r in rkeys]
    seed1s   = [region_diff[r]["seed1"]    for r in rkeys]
    x = np.arange(len(rkeys))
    w = 0.35
    b1 = ax3.bar(x - w/2, gauntlet, w, label="Gauntlet avg (seeds 2-4)",
                 color=[reg_color[r] for r in rkeys], alpha=0.7)
    b2 = ax3.bar(x + w/2, gaps,     w, label="1-seed advantage over gauntlet",
                 color=[reg_color[r] for r in rkeys], alpha=1.0)
    for bar, val in zip(b1, gauntlet):
        ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.2,
                 f"{val:.1f}", ha="center", fontsize=8)
    for bar, val in zip(b2, gaps):
        ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.2,
                 f"+{val:.1f}", ha="center", fontsize=8, fontweight="bold")
    ax3.set_xticks(x)
    ax3.set_xticklabels([f"{r}\n({seed1s[i]})" for i, r in enumerate(rkeys)], fontsize=9)
    ax3.set_ylabel("AdjEM (pts/100 possessions)", fontsize=9)
    ax3.set_title("REGION DIFFICULTY\nGauntlet strength vs 1-seed dominance",
                  fontsize=11, fontweight="bold", pad=8)
    ax3.legend(fontsize=7.5, facecolor=PANEL, edgecolor="#334155")
    ax3.grid(axis="y", alpha=0.3)

    # ── Chart 4: SimPct vs AdjEM ──────────────────────────────────────────────
    ax4 = fig.add_subplot(gs[2, 0])
    plot_df = df[df["SimPct"] > 0.5]
    for _, r in plot_df.iterrows():
        ax4.scatter(r["AdjEM"], r["SimPct"], color=reg_color[r["region"]],
                    s=r["Q1W"] * 18 + 40, alpha=0.85,
                    edgecolors="white", lw=0.6, zorder=3)
        ax4.annotate(r["team"], (r["AdjEM"], r["SimPct"]),
                     textcoords="offset points", xytext=(5, 3),
                     fontsize=8, color=reg_color[r["region"]], fontweight="bold")
    ax4.set_xlabel("Adjusted Efficiency Margin (AdjEM)", fontsize=9)
    ax4.set_ylabel("Simulation Win % (100 runs)", fontsize=9)
    ax4.set_title("SIMULATION WIN % vs EFFICIENCY MARGIN\nBubble size = Quad 1 wins",
                  fontsize=11, fontweight="bold", pad=8)
    ax4.grid(True, alpha=0.3)
    ax4.legend(handles=patches, fontsize=8, facecolor=PANEL, edgecolor="#334155")

    # ── Chart 5: Upset flags ─────────────────────────────────────────────────
    ax5 = fig.add_subplot(gs[2, 1])
    if upsets:
        labels = [f"[{u['region']}] {u['matchup']}" for u in upsets]
        gaps_v = [u["gap"] for u in upsets]
        bar_c  = [("#e94560" if "HIGH" in u["level"] else "#f5a623") for u in upsets]
        bars5  = ax5.barh(labels, gaps_v, color=bar_c, alpha=0.85, height=0.6)
        for bar, val, u in zip(bars5, gaps_v, upsets):
            ax5.text(bar.get_width() + 0.05, bar.get_y() + bar.get_height() / 2,
                     f"{val} pts  {u['level']}", va="center", fontsize=8)
        ax5.axvline(4, color="#e94560", ls="--", lw=1, alpha=0.5, label="High risk (<4)")
        ax5.axvline(8, color="#f5a623", ls="--", lw=1, alpha=0.5, label="Moderate risk (<8)")
        ax5.legend(fontsize=8, facecolor=PANEL, edgecolor="#334155")
    ax5.set_xlim(0, 12)
    ax5.set_xlabel("AdjEM Gap (pts/100 possessions)", fontsize=9)
    ax5.set_title("UPSET ALERT FLAGS — ROUND OF 64\nGap < 8 pts = genuine upset threat",
                  fontsize=11, fontweight="bold", pad=8)
    ax5.grid(axis="x", alpha=0.3)

    # ── Main title ────────────────────────────────────────────────────────────
    fig.text(0.5, 0.965,
             f"{year} NCAA {title} TOURNAMENT — DATA-DRIVEN BRACKET ANALYSIS",
             ha="center", fontsize=17, fontweight="bold", color=TEXT)
    fig.text(0.5, 0.950,
             "Metrics: AdjEM · AdjO · AdjD · Quad 1 Wins · Simulation % · Historical Champion Profile",
             ha="center", fontsize=10, color=MUTED)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    print(f"  ✓ Chart saved → {out_path}")


# ── RUNNER ─────────────────────────────────────────────────────────────────────

def run_analysis(year: int, gender: str):
    print(f"\n{'='*60}")
    print(f"  {year} NCAA {GENDER_ACCENT[gender]['title_prefix']} TOURNAMENT")
    print(f"{'='*60}")

    # Load
    df      = load_efficiency(year, gender)
    profile = CHAMPION_PROFILES[gender]

    # Process
    df           = rank_metrics(df)
    df           = score_champion_profile(df, profile)
    region_diff  = compute_region_difficulty(df)
    upsets       = flag_upsets(df)

    # Outputs
    out_dir   = DATA_DIR / str(year) / gender
    chart_dir = out_dir / "charts"
    chart_dir.mkdir(parents=True, exist_ok=True)

    chart_path  = chart_dir / f"analysis_{year}_{gender}.png"
    report_path = out_dir / "analysis_report.txt"

    report = build_report(df, year, gender, region_diff, upsets)
    print(report)

    report_path.write_text(report)
    print(f"\n  ✓ Report saved → {report_path}")

    build_charts(df, year, gender, region_diff, upsets, chart_path)


def main():
    parser = argparse.ArgumentParser(
        description="NCAA Tournament Data-Driven Bracket Analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--year",   type=int, default=2026,
                        help="Tournament year (default: 2026)")
    parser.add_argument("--gender", type=str, default="mens",
                        choices=["mens", "womens", "both"],
                        help="Tournament gender (default: mens)")
    args = parser.parse_args()

    genders = ["mens", "womens"] if args.gender == "both" else [args.gender]

    for gender in genders:
        try:
            run_analysis(args.year, gender)
        except FileNotFoundError as e:
            print(f"\n❌ {e}", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"\n❌ Unexpected error: {e}", file=sys.stderr)
            raise


if __name__ == "__main__":
    main()
