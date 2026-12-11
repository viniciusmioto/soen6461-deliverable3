#!/usr/bin/env python3
"""Descriptive statistics, tests and figures for one campaign.

Usage: python stats.py <campaign_dir> <out_dir>

Reads energy.csv (from energy.py) and writes summary.csv, tests.csv,
table_q1.tex and the figures. Main metric: scope_gen_J (SmartWatts energy of
the process over the generation window).
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

VARIANTS = ["original", "alternative"]
LABEL = {"original": "Original (reflective)", "alternative": "Alternative (instanceof)"}
COLOR = {"original": "#4C72B0", "alternative": "#DD8452"}
METRICS = [
    ("scope_gen_J", "Process energy, SmartWatts (J)"),
    ("share_gen_J", "Process share of RAPL (J)"),
    ("global_gen_J", "Global estimate (J)"),
    ("rapl_gen_J", "RAPL package (J)"),
    ("rapl_net_J", "RAPL minus idle baseline (J)"),
    ("gen_duration_s", "Generation time (s)"),
    ("scope_gen_mean_W", "Process mean power, SmartWatts (W)"),
]


def cliffs_delta(a, b):
    a, b = np.asarray(a), np.asarray(b)
    gt = sum((x > b).sum() for x in a)
    lt = sum((x < b).sum() for x in a)
    return (gt - lt) / (len(a) * len(b))


def baseline_power(camp):
    vals = []
    for label in ("before", "after"):
        p = os.path.join(camp, "power", f"baseline_{label}.csv")
        if os.path.exists(p):
            d = pd.read_csv(p)
            vals.append(d.loc[d.target == "rapl", "power_w"].mean())
    return float(np.mean(vals))


def main():
    camp, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    df = pd.read_csv(os.path.join(camp, "energy.csv"), dtype={"run_id": str})
    base_w = baseline_power(camp)
    df["rapl_net_J"] = df["rapl_gen_J"] - base_w * df["gen_duration_s"]
    df["order"] = df["run_id"].astype(int)
    df.to_csv(os.path.join(out, "per_run.csv"), index=False)

    # Data-quality summary
    q = {
        "runs": len(df),
        "all_same_output": df["output_sha256"].nunique() == 1,
        "all_first_point_before_gen": bool(df["first_point_before_gen"].all()),
        "max_pickup_delay_s": df["pickup_delay_s"].max(),
        "scope_ticks_missing_in_gen": int((df["scope_gen_ticks_expected"] - df["scope_gen_ticks_real"]).sum()),
        "global_ticks_missing_in_gen": int((df["global_gen_ticks_expected"] - df["global_gen_ticks_real"]).sum()),
        "idle_rapl_W": base_w,
    }
    pd.Series(q).to_csv(os.path.join(out, "quality.csv"), header=["value"])

    # Descriptive statistics
    rows = []
    for m, _ in METRICS:
        for v in VARIANTS:
            x = df.loc[df.variant == v, m].to_numpy(float)
            n = len(x)
            mean, sd = x.mean(), x.std(ddof=1)
            half = stats.t.ppf(0.975, n - 1) * sd / np.sqrt(n)
            rows.append(dict(metric=m, variant=v, n=n, min=x.min(), max=x.max(),
                             mean=mean, median=np.median(x), sd=sd, cv_pct=100 * sd / mean,
                             ci95_low=mean - half, ci95_high=mean + half,
                             shapiro_p=stats.shapiro(x).pvalue if n >= 3 else np.nan,
                             spearman_rho_vs_order=stats.spearmanr(
                                 df.loc[df.variant == v, "order"], x).statistic))
    summary = pd.DataFrame(rows)
    summary.to_csv(os.path.join(out, "summary.csv"), index=False)

    # Tests: alternative vs original
    trows = []
    for m, _ in METRICS:
        a = df.loc[df.variant == "original", m].to_numpy(float)
        b = df.loc[df.variant == "alternative", m].to_numpy(float)
        mw = stats.mannwhitneyu(a, b, alternative="two-sided", method="exact")
        wt = stats.ttest_ind(a, b, equal_var=False)
        trows.append(dict(metric=m, mean_original=a.mean(), mean_alternative=b.mean(),
                          diff_mean=b.mean() - a.mean(),
                          change_pct=100 * (b.mean() - a.mean()) / a.mean(),
                          ratio_medians=np.median(b) / np.median(a),
                          mannwhitney_U=mw.statistic, mannwhitney_p=mw.pvalue,
                          welch_t=wt.statistic, welch_p=wt.pvalue,
                          cliffs_delta_alt_vs_orig=cliffs_delta(b, a)))
    tests = pd.DataFrame(trows)
    tests.to_csv(os.path.join(out, "tests.csv"), index=False)

    # LaTeX table for Q1 (primary metric + secondary rows)
    def fmt(v):
        return f"{v:,.1f}".replace(",", "\\,")
    lines = [r"\begin{tabular}{llrrrrr}", r"\hline",
             r"Metric & Generator & Min & Max & Avg & Median & Std.\ Dev. \\", r"\hline"]
    for m, label in METRICS[:5]:
        for i, v in enumerate(VARIANTS):
            s = summary[(summary.metric == m) & (summary.variant == v)].iloc[0]
            name = label if i == 0 else ""
            lines.append(f"{name} & {v.capitalize()} & {fmt(s['min'])} & {fmt(s['max'])} & "
                         f"{fmt(s['mean'])} & {fmt(s['median'])} & {fmt(s['sd'])} \\\\")
        lines.append(r"\hline")
    lines.append(r"\end{tabular}")
    with open(os.path.join(out, "table_q1.tex"), "w") as f:
        f.write("\n".join(lines) + "\n")

    # Figure 1: box + strip per metric (primary and two secondary)
    plt.rcParams.update({"font.size": 11})
    fig, axes = plt.subplots(1, 3, figsize=(9, 3.4))
    for ax, (m, label) in zip(axes, [METRICS[0], METRICS[1], METRICS[3]]):
        data = [df.loc[df.variant == v, m] for v in VARIANTS]
        ax.boxplot(data, widths=0.5, showfliers=False)
        for i, v in enumerate(VARIANTS, start=1):
            y = df.loc[df.variant == v, m]
            ax.scatter(np.random.default_rng(0).normal(i, 0.05, len(y)), y, s=12,
                       color=COLOR[v], alpha=0.8, zorder=3)
        ax.set_xticks([1, 2], ["Original", "Alternative"])
        ax.set_title(label)
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(out, f"fig_energy_box.{ext}"), dpi=200)
    plt.close(fig)

    # Figure 2: per-run values in execution order (drift check)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.2))
    for ax, (m, label) in zip(axes, [METRICS[0], METRICS[1]]):
        for v in VARIANTS:
            d = df[df.variant == v]
            ax.plot(d.order, d[m], "o-", ms=4, lw=0.8, color=COLOR[v], label=LABEL[v])
        ax.set_xlabel("Run (execution order)")
        ax.set_ylabel(label)
        ax.set_ylim(bottom=0)
        ax.grid(alpha=0.3)
    axes[0].legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(out, f"fig_energy_order.{ext}"), dpi=200)
    plt.close(fig)

    # Figure 3: power time series of one run per variant (median scope energy)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    for ax, v in zip(axes, VARIANTS):
        d = df[df.variant == v].copy()
        r = d.iloc[(d["scope_gen_J"] - d["scope_gen_J"].median()).abs().argsort().iloc[0]]
        pts = pd.read_csv(os.path.join(camp, "power", f"run_{r.run_id}_{v}.csv"))
        props = dict(l.rstrip("\n").split("=", 1) for l in open(
            os.path.join(camp, "runs", f"{r.run_id}_{v}.properties")) if "=" in l)
        s0 = int(props["model_start_epoch_ns"])
        g0, g1 = int(props["gen_start_epoch_ns"]), int(props["gen_end_epoch_ns"])
        for tgt, name, col in (("rapl", "RAPL package", "#555555"),
                               ("global", "Global (SmartWatts)", "#2CA02C")):
            s = pts[pts.target == tgt]
            ax.plot((s.time_epoch_ns - s0) / 1e9, s.power_w, lw=0.9, color=col, label=name)
        s = pts[pts.target.str.startswith("/")]
        ax.plot((s.time_epoch_ns - s0) / 1e9, s.power_w, lw=1.2, color=COLOR[v],
                label="Ptidej process (SmartWatts)")
        ax.axvspan((g0 - s0) / 1e9, (g1 - s0) / 1e9, color=COLOR[v], alpha=0.08,
                   label="Generation window")
        ax.set_title(f"{LABEL[v]} — run {r.run_id}")
        ax.set_xlabel("Time since model creation started (s)")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("Power (W)")
    axes[1].legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(out, f"fig_power_timeseries.{ext}"), dpi=200)
    plt.close(fig)

    pd.set_option("display.width", 200)
    print(pd.Series(q).to_string())
    print(summary[["metric", "variant", "n", "min", "max", "mean", "median", "sd", "cv_pct",
                   "shapiro_p", "spearman_rho_vs_order"]].round(3).to_string(index=False))
    print(tests.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
