#!/usr/bin/env python3
"""Export the raw PowerAPI points of a campaign from InfluxDB (run on the measurement machine).

Usage: python3 -I export_influx.py <campaign_dir> [margin_s]

For each run in schedule.csv: all `power` points of the run's scope, `global` and
`rapl` in [scope start - margin, scope end + margin]; for each idle baseline in
baselines.csv: `global` and `rapl`. Output: <campaign_dir>/power/<label>.csv
(time_epoch_ns, target, power_w, socket, sensor, formula). The InfluxDB token is
read from power-api/.env.
"""
import csv
import io
import os
import sys
import urllib.request

HOME = os.path.expanduser("~/soen6461-d3")
ENV = os.path.join(HOME, "power-api", ".env")
URL = "http://127.0.0.1:8086/api/v2/query?org={org}"


def load_env(path):
    env = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k] = v
    return env


def query(env, flux):
    req = urllib.request.Request(
        URL.format(org=env["INFLUX_ORG"]),
        data=flux.encode(),
        headers={
            "Authorization": "Token " + env["INFLUX_TOKEN"],
            "Content-Type": "application/vnd.flux",
            "Accept": "application/csv",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode()


def export(env, start_ns, end_ns, target_regex, out_path):
    flux = f'''
from(bucket: "power_consumption")
  |> range(start: time(v: {start_ns}), stop: time(v: {end_ns}))
  |> filter(fn: (r) => r._measurement == "power_consumption" and r._field == "power")
  |> filter(fn: (r) => r.target == "global" or r.target == "rapl" or r.target =~ /{target_regex}/)
  |> map(fn: (r) => ({{r with t_ns: int(v: r._time)}}))
  |> group()
  |> sort(columns: ["_time", "target"])
  |> keep(columns: ["t_ns", "target", "_value", "socket", "sensor", "formula"])
'''
    text = query(env, flux)
    rows = 0
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["time_epoch_ns", "target", "power_w", "socket", "sensor", "formula"])
        for rec in csv.DictReader(io.StringIO(text)):
            if not rec.get("t_ns"):
                continue
            w.writerow([rec["t_ns"], rec["target"], rec["_value"],
                        rec.get("socket", ""), rec.get("sensor", ""), rec.get("formula", "")])
            rows += 1
    return rows


def main():
    camp = sys.argv[1]
    margin = int(float(sys.argv[2]) * 1e9) if len(sys.argv) > 2 else 5_000_000_000
    env = load_env(ENV)
    out = os.path.join(camp, "power")
    os.makedirs(out, exist_ok=True)

    with open(os.path.join(camp, "schedule.csv")) as f:
        for r in csv.DictReader(f):
            s, e = int(r["scope_start_epoch_ns"]), int(r["scope_end_epoch_ns"])
            regex = r["unit"].replace(".", r"\.") + r"\.scope$"
            n = export(env, s - margin, e + margin, regex,
                       os.path.join(out, f"run_{r['run_id']}_{r['variant']}.csv"))
            print(f"run {r['run_id']} {r['variant']:<11} {n} points")

    bpath = os.path.join(camp, "baselines.csv")
    if os.path.exists(bpath):
        with open(bpath) as f:
            for r in csv.DictReader(f):
                n = export(env, int(r["start_epoch_ns"]), int(r["end_epoch_ns"]),
                           "^$", os.path.join(out, f"baseline_{r['label']}.csv"))
                print(f"baseline {r['label']:<6} {n} points")


if __name__ == "__main__":
    main()
