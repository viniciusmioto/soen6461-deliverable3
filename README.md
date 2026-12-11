# SOEN 6461 — Deliverable 3: energy of two Visitor variants in Ptidej

Energy consumption of the two Java code generators of [Ptidej PR 521](https://github.com/ptidejteam/ptidej-Ptidej/pull/521), measured with PowerAPI:

- **original** `padl.visitor.repository.JavaGenerator` (dispatch by reflection);
- **alternative** `padl.alternativeVisitor.JavaAlternativelyPatterenedGenerator` (dispatch by `instanceof`).

**Result** (20 runs per generator, 300 generations per run): the alternative uses **40 % less energy** (396 J instead of 665 J, SmartWatts process estimate) because it takes 43 % less time at about the same power. Mann–Whitney exact p = 1.5·10⁻¹¹. Report: [`report/main.pdf`](report/main.pdf).

Authors: Ali Maher, Timéo Klein, Vinicius Mioto.

## Contents

| Folder | What |
|---|---|
| `harness/` | Our two measurement tests (one per generator) and their base class. They are based on `AlternativelyPatternedVisitorTest` from Ptidej PR 521 and go into its `alternative-visitor` module |
| `experiment/` | Build of Ptidej at PR 521, CPU pinning, quiet mode, preflight, one run, campaign, InfluxDB export |
| `power-api/` | Course PowerAPI stack (`verbose: false`, `cpu-base-freq: 3200`), `.env.example` |
| `analysis/` | Energy integration (`energy.py`) and statistics/figures (`stats.py`) |
| `data/` | Raw data: `full1/` (campaign) and `pilot1/` (pilot) — schedule, per-run results, PowerAPI points |
| `results/full1/` | Summary tables, tests, LaTeX table, figures |
| `report/` | LaTeX source and PDF |

## Machine

Intel Core i5-6500 (Skylake, base 3.2 GHz), 7.2 GiB RAM, Linux Mint 22.3 (Ubuntu 24.04), kernel 7.0.0-44, cgroup v2, Temurin 25.0.5.1+2, Maven 3.9.16, Docker 29.10.2, hwpc-sensor 1.7.1, SmartWatts 2.4.1.

## Reproduce

Requirements: Intel CPU with RAPL, Linux on bare metal, Docker, JDK 25, Maven 3.9, Python 3. The scripts expect this repository at `~/soen6461-d3`, the JDK at `/usr/lib/jvm/temurin-25-jdk-amd64` and Maven at `~/opt/apache-maven-3.9.16` (edit the variables at the top of `experiment/run_one.sh` and `experiment/build_ptidej.sh` otherwise).

```bash
git clone https://github.com/viniciusmioto/soen6461-deliverable3.git ~/soen6461-d3
cd ~/soen6461-d3

# 1. Clone and build Ptidej at PR 521 (into ~/soen6461-d3/ptidej-Ptidej)
bash experiment/build_ptidej.sh

# 2. Add our measurement tests to Ptidej, compile them, write the run classpath
T=ptidej-Ptidej/alternative-visitor
mkdir -p $T/src/test/java/padl/alternativeVisitor/energy
cp harness/*.java $T/src/test/java/padl/alternativeVisitor/energy/
(cd $T && mvn -q test-compile && mvn -q dependency:build-classpath -Dmdep.outputFile=target/d3-deps.classpath -Dmdep.includeScope=test)
echo "$PWD/$T/target/test-classes:$PWD/$T/target/classes:$(cat $T/target/d3-deps.classpath)" > d3.classpath

# 3. Start PowerAPI (setup guide steps 3–9): fill power-api/.env from .env.example and the token in config-formula.json
(cd power-api && docker compose up -d && docker compose --profile power up -d)

# 4. Measure (needs sudo for pinning)
bash experiment/cpu_pin.sh on && bash experiment/quiet_mode.sh on
bash experiment/run_campaign.sh full1 20 20261211 30 60 --require-pinned
bash experiment/cpu_pin.sh off && bash experiment/quiet_mode.sh off

# 5. Export and analyse
python3 -I experiment/export_influx.py campaigns/full1 5
python3 -I analysis/energy.py campaigns/full1
python3 -m venv .venv && .venv/bin/pip install -r analysis/requirements.txt
.venv/bin/python analysis/stats.py campaigns/full1 results/full1
```

To re-run only the analysis on our data: `python3 -I analysis/energy.py data/full1` then `.venv/bin/python analysis/stats.py data/full1 results/full1`.
