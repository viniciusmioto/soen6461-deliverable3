#!/usr/bin/env bash
# One run: run_one.sh <campaign_dir> <original|alternative> <run_id>
# Runs one generator test in its own JVM inside a systemd scope, so that PowerAPI reports
# its power as a separate target (.../app.slice/<unit>.scope). Adds a line to schedule.csv.
set -uo pipefail
DIR=$1; VARIANT=$2; RUN=$3
K=${D3_K:-300}; PAUSE_MS=${D3_PAUSE_MS:-2000}; HEAP=${D3_HEAP:-2g}
JAVA=/usr/lib/jvm/temurin-25-jdk-amd64/bin/java
CP=$(cat ~/soen6461-d3/d3.classpath)
case $VARIANT in
  original)    CLASS=padl.alternativeVisitor.energy.OriginalGeneratorEnergyTest ;;
  alternative) CLASS=padl.alternativeVisitor.energy.AlternativeGeneratorEnergyTest ;;
  *) echo "bad variant $VARIANT" >&2; exit 2 ;;
esac
TAG=$(basename "$DIR")
UNIT="ptidej-${TAG}-${VARIANT}-${RUN}"
RES="$DIR/runs/${RUN}_${VARIANT}.properties"
LOG="$DIR/runs/${RUN}_${VARIANT}.log"
mkdir -p "$DIR/runs"
FREQ_BEFORE=$(cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq | xargs | tr ' ' '/')
TEMP_BEFORE=$(cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null | sort -n | tail -1)
cd ~/soen6461-d3/ptidej-Ptidej/alternative-visitor     # the test reads the model from a path relative to this folder
START=$(date +%s%N)
systemd-run --user --scope --quiet --unit="$UNIT" \
  "$JAVA" -Xms$HEAP -Xmx$HEAP -cp "$CP" \
    -Dd3.iterations=$K -Dd3.pauseMs=$PAUSE_MS -Dd3.out="$RES" \
    org.junit.runner.JUnitCore "$CLASS" > "$LOG" 2>&1
RC=$?
END=$(date +%s%N)
TEMP_AFTER=$(cat /sys/class/thermal/thermal_zone*/temp 2>/dev/null | sort -n | tail -1)
[ -f "$DIR/schedule.csv" ] || echo "run_id,variant,unit,scope_start_epoch_ns,scope_end_epoch_ns,exit_code,k,pause_ms,heap,freq_khz_before,temp_mc_before,temp_mc_after" > "$DIR/schedule.csv"
echo "$RUN,$VARIANT,$UNIT,$START,$END,$RC,$K,$PAUSE_MS,$HEAP,$FREQ_BEFORE,$TEMP_BEFORE,$TEMP_AFTER" >> "$DIR/schedule.csv"
printf '[%s] run %s %-11s rc=%s wall=%.1fs gen=%sms\n' "$(date +%T)" "$RUN" "$VARIANT" "$RC" \
  "$(awk "BEGIN{print ($END-$START)/1e9}")" "$(grep -s '^gen_duration_ms=' "$RES" | cut -d= -f2 | cut -d. -f1)"
exit $RC
