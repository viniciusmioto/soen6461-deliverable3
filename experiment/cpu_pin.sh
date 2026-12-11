#!/usr/bin/env bash
# Fix the CPU frequency for the measurements: performance governor, Turbo Boost off.
# Usage: cpu_pin.sh on|off|status   (on and off need sudo; off restores powersave and Turbo Boost)
set -euo pipefail
P=/sys/devices/system/cpu
status() {
  echo "governor:  $(cat $P/cpu*/cpufreq/scaling_governor | sort | uniq -c | xargs)"
  echo "epp:       $(cat $P/cpu*/cpufreq/energy_performance_preference | sort | uniq -c | xargs)"
  echo "no_turbo:  $(cat $P/intel_pstate/no_turbo)"
  echo "perf_pct:  min=$(cat $P/intel_pstate/min_perf_pct) max=$(cat $P/intel_pstate/max_perf_pct)"
  echo "cur_khz:   $(cat $P/cpu*/cpufreq/scaling_cur_freq | xargs)"
  echo "ppd:       $(powerprofilesctl get 2>/dev/null || echo n/a)"
}
case "${1:-status}" in
  on)  echo performance | sudo tee $P/cpu*/cpufreq/scaling_governor >/dev/null
       echo 1 | sudo tee $P/intel_pstate/no_turbo >/dev/null; status ;;
  off) echo powersave | sudo tee $P/cpu*/cpufreq/scaling_governor >/dev/null
       echo 0 | sudo tee $P/intel_pstate/no_turbo >/dev/null; status ;;
  status) status ;;
  *) echo "usage: $0 on|off|status" >&2; exit 2 ;;
esac
