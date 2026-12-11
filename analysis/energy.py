#!/usr/bin/env python3
"""Energy of each run from the exported PowerAPI points.

Usage: python3 energy.py <campaign_dir> [out_csv]

- A value at time t is the mean power over (t - 0.5 s, t].
- The `rapl` timestamps (one every 0.5 s) define the time grid; a missing value
  of another target is interpolated linearly and counted.
- Energy over [a, b] = sum of P_t * |(t - 0.5 s, t] ∩ [a, b]|.

For the run's scope, `global` and `rapl`: energy over the generation window
and over the whole scope, plus data-quality counters. Output: energy.csv.
"""
import csv
import glob
import os
import sys

T_NS = 500_000_000


def read_props(path):
    props = {}
    with open(path) as f:
        for line in f:
            if "=" in line:
                k, v = line.rstrip("\n").split("=", 1)
                props[k] = v
    return props


def load_points(path):
    series = {}
    with open(path) as f:
        for r in csv.DictReader(f):
            t = int(r["time_epoch_ns"])
            p = float(r["power_w"])
            name = r["target"]
            key = "scope" if name.startswith("/") else name
            # If two model series (different `formula` hash) share a tick, keep the mean.
            series.setdefault(key, {}).setdefault(t, []).append(p)
    return {k: {t: sum(v) / len(v) for t, v in d.items()} for k, d in series.items()}


def filled_series(points, grid, lo, hi):
    """Values on every grid tick in [lo, hi]; missing ticks linearly interpolated."""
    known = sorted(t for t in points if lo <= t <= hi)
    out, filled = {}, 0
    if not known:
        return out, filled
    j = 0
    for t in grid:
        if t < lo or t > hi:
            continue
        if t in points:
            out[t] = points[t]
            continue
        while j + 1 < len(known) and known[j + 1] < t:
            j += 1
        a = known[j] if known[j] <= t else None
        b = next((k for k in known[j:] if k > t), None)
        if a is not None and b is not None:
            out[t] = points[a] + (points[b] - points[a]) * (t - a) / (b - a)
            filled += 1
    return out, filled


def energy(values, a, b):
    e = 0.0
    for t, p in values.items():
        lo, hi = max(t - T_NS, a), min(t, b)
        if hi > lo:
            e += p * (hi - lo) / 1e9
    return e


def ticks_covering(values, a, b):
    return sum(1 for t in values if t > a and t - T_NS < b)


def main():
    camp = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(camp, "energy.csv")
    with open(os.path.join(camp, "schedule.csv")) as f:
        schedule = list(csv.DictReader(f))

    rows = []
    for r in schedule:
        run, var = r["run_id"], r["variant"]
        props = read_props(os.path.join(camp, "runs", f"{run}_{var}.properties"))
        g0, g1 = int(props["gen_start_epoch_ns"]), int(props["gen_end_epoch_ns"])
        s0, s1 = int(r["scope_start_epoch_ns"]), int(r["scope_end_epoch_ns"])
        pts = load_points(os.path.join(camp, "power", f"run_{run}_{var}.csv"))
        grid = sorted(pts["rapl"])

        scope_pts = pts.get("scope", {})
        first_scope = min(scope_pts) if scope_pts else None
        row = {
            "run_id": run, "variant": var,
            "gen_duration_s": (g1 - g0) / 1e9,
            "scope_duration_s": (s1 - s0) / 1e9,
            "pickup_delay_s": (first_scope - s0) / 1e9 if first_scope else "",
            "first_point_before_gen": bool(first_scope and first_scope - T_NS <= g0),
            "output_sha256": props["output_sha256"][:12],
            "temp_c_before": int(r["temp_mc_before"]) / 1000,
            "temp_c_after": int(r["temp_mc_after"]) / 1000,
        }
        filled_vals = {}
        for key in ("scope", "global", "rapl"):
            p = pts.get(key, {})
            if not p:
                continue
            span_lo, span_hi = min(p), max(p)
            vals, filled = filled_series(p, grid, span_lo, span_hi)
            filled_vals[key] = vals
            exp_ticks = sum(1 for t in grid if t > g0 and t - T_NS < g1)
            row[f"{key}_gen_J"] = energy(vals, g0, g1)
            row[f"{key}_gen_mean_W"] = row[f"{key}_gen_J"] / ((g1 - g0) / 1e9)
            row[f"{key}_scope_J"] = energy(vals, s0, s1)
            row[f"{key}_gen_ticks_expected"] = exp_ticks
            row[f"{key}_gen_ticks_real"] = ticks_covering(
                {t: v for t, v in p.items()}, g0, g1)
            row[f"{key}_filled_ticks_total"] = filled
        # Process share of the measured RAPL power, per tick: scope_t / global_t * rapl_t.
        if all(k in filled_vals for k in ("scope", "global", "rapl")):
            sv, gv, rv = filled_vals["scope"], filled_vals["global"], filled_vals["rapl"]
            share = {t: (sv[t] / gv[t]) * rv[t]
                     for t in sv if t in gv and t in rv and gv[t] > 0}
            row["share_gen_J"] = energy(share, g0, g1)
            row["share_gen_mean_W"] = row["share_gen_J"] / ((g1 - g0) / 1e9)
        rows.append(row)

    keys = list(rows[0].keys())
    for r in rows[1:]:
        keys += [k for k in r if k not in keys]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out}")
    for r in rows:
        print(f"{r['run_id']} {r['variant']:<11} gen={r['gen_duration_s']:6.2f}s "
              f"pickup={r['pickup_delay_s'] if r['pickup_delay_s']=='' else round(r['pickup_delay_s'],2)}s "
              f"ok={r['first_point_before_gen']} "
              f"scope={r.get('scope_gen_J', float('nan')):7.1f}J ({r.get('scope_gen_mean_W', 0):5.2f}W) "
              f"global={r.get('global_gen_J', float('nan')):7.1f}J rapl={r.get('rapl_gen_J', float('nan')):7.1f}J "
              f"ticks scope {r.get('scope_gen_ticks_real')}/{r.get('scope_gen_ticks_expected')} "
              f"T {r['temp_c_before']:.0f}->{r['temp_c_after']:.0f}C sha={r['output_sha256']}")


if __name__ == "__main__":
    main()
