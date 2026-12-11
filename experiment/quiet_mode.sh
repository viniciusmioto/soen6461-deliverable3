#!/usr/bin/env bash
# Stop the periodic system jobs (apt, man-db, fwupd, plocate) during the measurements.
# Usage: quiet_mode.sh on|off|status   (on and off need sudo; the timers also restart at reboot)
set -uo pipefail
T="apt-daily.timer apt-daily-upgrade.timer man-db.timer fwupd-refresh.timer plocate-updatedb.timer"
case "${1:-status}" in
  on)  sudo systemctl stop $T ;;
  off) sudo systemctl start $T ;;
  status) ;;
  *) echo "usage: $0 on|off|status" >&2; exit 2 ;;
esac
for t in $T; do printf '%-26s %s\n' "$t" "$(systemctl is-active $t)"; done
echo "flatpak workers: $(pgrep -c -f 'flatpak-update-worker|flatpak-system-helper' || true)"
