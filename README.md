# 🏀 NCAA Tournament Data-Driven Bracket Analysis

A Python analytics tool that scores all 68 NCAA Tournament teams against a historical champion profile using KenPom-derived efficiency metrics. Supports both the men's and women's tournaments, and is designed to be re-run each year by simply dropping in a new data file.

Built as part of a sports analytics portfolio project aimed at demonstrating data-driven thinking to professional sports organisations.

---

## What It Does

- Scores every tournament team against a **6-criteria historical champion profile** derived from 24 men's and 20 women's champions since 2001
- Computes **region difficulty** — quantifying the gauntlet each 1-seed faces
- Flags **genuine upset threats** in the Round of 64 using AdjEM gap thresholds
- Projects a **data-driven Final Four and champion**
- Identifies **Cinderella candidates** — lower seeds with surprisingly strong efficiency
- Outputs a **full text report** and a **5-chart visualisation suite**

---

## The 6 Metrics

| Metric | What It Measures | Source |
|--------|-----------------|--------|
| **AdjEM** | Adjusted Efficiency Margin — points per 100 possessions above average opponent | KenPom |
| **AdjO** | Adjusted Offensive Efficiency — points scored per 100 possessions vs avg defence | KenPom |
| **AdjD** | Adjusted Defensive Efficiency — points allowed per 100 possessions vs avg offence | KenPom |
| **AdjT** | Adjusted Tempo — possessions per 40 minutes | KenPom |
| **Q1W** | Quadrant 1 wins — wins against top-tier opponents on road/neutral sites | NCAA NET |
| **SimPct** | Simulation win % — how often the team wins the title across 100 bracket runs | Various |

### Historical Champion Thresholds

| Criterion | Men's | Women's |
|-----------|-------|---------|
| AdjO rank | Top 21 | Top 15 |
| AdjD rank | Top 31 | Top 20 |
| AdjEM rank | Top 25 | Top 20 |
| Sim% floor | ≥ 3.0% | ≥ 5.0% |
| Quad 1 wins | ≥ 7 | ≥ 8 |
| Seed | ≤ 4 | ≤ 3 |

A team's **ChampScore** (0–6) counts how many of these criteria they meet. Teams scoring 5–6 are the true contenders.

---

## Quickstart

### Requirements

```bash
pip install pandas numpy matplotlib seaborn scipy
```

### Run the analysis

```bash
# Men's tournament
python analysis.py --year 2026 --gender mens

# Women's tournament
python analysis.py --year 2026 --gender womens

# Both in one command
python analysis.py --year 2026 --gender both
```

### Output

```
data/
└── 2026/
    ├── mens/
    │   ├── analysis_report.txt        ← Full text report
    │   └── charts/
    │       └── analysis_2026_mens.png ← 5-chart visualisation
    └── womens/
        ├── analysis_report.txt
        └── charts/
            └── analysis_2026_womens.png
```

---

## Project Structure

```
ncaa-bracket-analysis/
│
├── analysis.py                  ← Main script
│
└── data/
    └── 2026/
        ├── mens/
        │   ├── efficiency.json  ← Team efficiency data (required)
        │   ├── bracket.json     ← Full bracket matchups
        │   ├── picks_claude.json
        │   ├── picks_data.json
        │   └── picks_mineth.json
        └── womens/
            ├── efficiency.json
            ├── bracket.json
            └── picks_*.json
```

---

## Adding a New Year

This is the entire process for adding 2027:

**1. Create the efficiency data file:**

```
data/2027/mens/efficiency.json
data/2027/womens/efficiency.json
```

**2. Use this JSON schema:**

```json
{
  "year": 2027,
  "gender": "mens",
  "teams": [
    {
      "team": "Duke",
      "seed": 1,
      "region": "east",
      "AdjO": 122.4,
      "AdjD": 88.9,
      "AdjEM": 33.5,
      "AdjT": 70.1,
      "Q1W": 12,
      "SimPct": 23.0
    }
  ]
}
```

All 68 teams required. Region keys must match across bracket.json and efficiency.json.

**3. Run:**

```bash
python analysis.py --year 2027 --gender both
```

That's it. No code changes required.

---

## Data Sources

| Data | Source |
|------|--------|
| AdjEM / AdjO / AdjD / AdjT | [KenPom.com](https://kenpom.com) (subscription) or [Bart Torvik](https://barttorvik.com) (free) |
| NET Rankings | [NCAA.com](https://www.ncaa.com/rankings/basketball-men/d1/ncaa-mens-basketball-net-rankings) |
| Quad 1 Wins | [Sports-Reference CBB](https://www.sports-reference.com/cbb/) |
| Simulation % | [RotoWire](https://www.rotowire.com) / [TeamRankings](https://www.teamrankings.com) |
| Historical champion profiles | Fox Sports Research / ESPN KenPom Trends |

---

## The Charts

| Chart | What It Shows |
|-------|--------------|
| **AdjO vs AdjD Scatter** | All 68 teams mapped by offensive and defensive efficiency. The top-left quadrant (high offence, elite defence) is where champions live |
| **Champion Profile Scores** | Bar chart of how many of the 6 historical criteria each top-16 team meets |
| **Region Difficulty** | Compares the gauntlet strength (avg AdjEM of seeds 2–4) against the 1-seed's dominance margin in each region |
| **Simulation % vs AdjEM** | Bubble chart showing title contenders — bubble size represents Quad 1 wins |
| **Upset Alert Flags** | All R64 matchups with an AdjEM gap under 8 pts/100 possessions flagged by risk level |

---

## Analytical Philosophy

Efficiency metrics tell you who *should* win. March tells you who wins *anyway*.

The script deliberately separates what the data predicts from what actually happens, creating the foundation for round-by-round deviation tracking — which is where the real analytical insight lives. Every upset is a data point. Every chalk win validates the model.

This is the engine behind the LinkedIn case study series: **pre-tournament prediction → round-by-round tracking → post-mortem**.

---

## LinkedIn Post Series

This analysis is published as a multi-part case study on LinkedIn:

1. **March Madness 101** — explaining the tournament structure and conferences
2. **The Data Bracket** — pre-tournament efficiency analysis and predictions *(this script)*
3. **Round-by-Round Deviation** — where the model got it right and where it didn't
4. **Post-Mortem** — what the champion's profile tells us about what actually wins in March

---

## Licence

MIT — free to use, fork, and build on.