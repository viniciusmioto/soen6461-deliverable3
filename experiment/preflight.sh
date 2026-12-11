#!/usr/bin/env bash
# Check the measurement conditions; exit 1 if one is not met.
# Usage: preflight.sh [--require-pinned]
P=/sys/devices/system/cpu; FAIL=0
ok(){ echo "  OK    $*"; }; warn(){ echo "  WARN  $*"; }; bad(){ echo "  FAIL  $*"; FAIL=1; }
echo "preflight $(date -Is)"
for c in mongo_destination influxdb2 grafana sensor formula; do
  s=$(docker inspect -f '{{.State.Status}}' $c 2>/dev/null); [ "$s" = running ] && ok "container $c running" || bad "container $c: ${s:-missing}"; done
GOV=$(cat $P/cpu*/cpufreq/scaling_governor | sort -u | xargs); NT=$(cat $P/intel_pstate/no_turbo)
if [ "${1:-}" = --require-pinned ]; then
  [ "$GOV" = performance ] && ok "governor=$GOV" || bad "governor=$GOV (expected performance)"
  [ "$NT" = 1 ] && ok "no_turbo=1" || bad "no_turbo=$NT (expected 1)"
else echo "  INFO  governor=$GOV no_turbo=$NT (pinning not required)"; fi
pgrep -f '^/usr/lib/firefox/' >/dev/null && bad "firefox is running (close it)" || ok "firefox not running"
pgrep -f 'JUnitCore' >/dev/null && bad "another JUnitCore JVM is running" || ok "no other measured JVM"
L=$(cut -d' ' -f1 /proc/loadavg); awk "BEGIN{exit !($L < 0.5)}" && ok "load1=$L" || warn "load1=$L (>= 0.5)"
M=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [ $M -gt 3000 ] && ok "MemAvailable=${M} MiB" || bad "MemAvailable=${M} MiB (<3000)"
echo "  INFO  top CPU users:"; ps -eo pcpu,comm --sort=-pcpu | sed -n 2,6p | sed 's/^/          /'
exit $FAIL
