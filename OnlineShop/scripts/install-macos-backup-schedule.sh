#!/bin/bash
# Schedule automatic database backups on macOS (LaunchAgent).
#
# Usage (from the repository root):
#   bash OnlineShop/scripts/install-macos-backup-schedule.sh                  # every day at 02:30, keep 14
#   bash OnlineShop/scripts/install-macos-backup-schedule.sh --time 23:15     # every day at 23:15
#   bash OnlineShop/scripts/install-macos-backup-schedule.sh --time 03:00 --keep 30
#   bash OnlineShop/scripts/install-macos-backup-schedule.sh --time 09:00,21:00   # twice a day
#   bash OnlineShop/scripts/install-macos-backup-schedule.sh --status         # show the current schedule
#   bash OnlineShop/scripts/install-macos-backup-schedule.sh --remove         # turn scheduled backups off
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND_DIR="$PROJECT_ROOT/configdrf"
PYTHON_BIN="$(command -v python3)"
LABEL="com.onlineshop.backup"
PLIST_PATH="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG_DIR="$HOME/Library/Logs"

TIMES="02:30"
KEEP="14"
ACTION="install"

usage() {
  sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --time) TIMES="${2:-}"; shift 2 ;;
    --keep) KEEP="${2:-}"; shift 2 ;;
    --remove) ACTION="remove"; shift ;;
    --status) ACTION="status"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ "$ACTION" == "remove" ]]; then
  launchctl bootout "gui/$UID/$LABEL" >/dev/null 2>&1 || true
  rm -f "$PLIST_PATH"
  echo "Scheduled backups are turned off."
  exit 0
fi

if [[ "$ACTION" == "status" ]]; then
  if [[ ! -f "$PLIST_PATH" ]]; then
    echo "No backup schedule is installed."
    exit 0
  fi
  PLIST_PATH="$PLIST_PATH" python3 - <<'PY'
import os, plistlib
job = plistlib.loads(open(os.environ["PLIST_PATH"], "rb").read())
slots = job.get("StartCalendarInterval", [])
slots = slots if isinstance(slots, list) else [slots]
args = job.get("ProgramArguments", [])
keep = args[args.index("--keep") + 1] if "--keep" in args else "all"
times = ", ".join(f'{s["Hour"]:02d}:{s["Minute"]:02d}' for s in slots)
print(f"Backups run every day at {times} (local time); newest {keep} kept.")
PY
  exit 0
fi

# Validate --time (HH:MM, several separated by commas) and --keep (whole number >= 1).
IFS=',' read -r -a TIME_LIST <<< "$TIMES"
for value in "${TIME_LIST[@]}"; do
  if [[ ! "$value" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]]; then
    echo "Invalid time '$value'. Use 24-hour HH:MM, for example 02:30 or 23:15." >&2
    exit 2
  fi
done
if [[ ! "$KEEP" =~ ^[1-9][0-9]*$ ]]; then
  echo "Invalid --keep '$KEEP'. Use a whole number of backups to keep, for example 14." >&2
  exit 2
fi

if [[ ! -f "$BACKEND_DIR/.env" ]] || ! grep -Eq '^[[:space:]]*(export[[:space:]]+)?DJANGO_SECRET_KEY[[:space:]]*=[[:space:]]*[^[:space:]]' "$BACKEND_DIR/.env"; then
  echo "Set DJANGO_SECRET_KEY in configdrf/.env before installing the backup schedule." >&2
  exit 1
fi

if ! (
  cd "$BACKEND_DIR"
  "$PYTHON_BIN" manage.py shell -c \
    "from django.db import connection; connection.ensure_connection(); print('Backup database is reachable.')"
); then
  echo "Backup schedule not installed. Start PostgreSQL and verify configdrf/.env, then retry." >&2
  exit 1
fi

mkdir -p "$HOME/Library/LaunchAgents" "$LOG_DIR"

PYTHON_BIN="$PYTHON_BIN" BACKEND_DIR="$BACKEND_DIR" LOG_DIR="$LOG_DIR" PLIST_PATH="$PLIST_PATH" \
LABEL="$LABEL" TIMES="$TIMES" KEEP="$KEEP" \
  python3 - <<'PY'
import os
import plistlib
from pathlib import Path

backend_dir = Path(os.environ["BACKEND_DIR"])
log_dir = Path(os.environ["LOG_DIR"])
slots = []
for value in os.environ["TIMES"].split(","):
    hour, minute = value.split(":")
    slots.append({"Hour": int(hour), "Minute": int(minute)})

job = {
    "Label": os.environ["LABEL"],
    "ProgramArguments": [
        os.environ["PYTHON_BIN"],
        str(backend_dir / "manage.py"),
        "backup_db",
        "--label",
        "scheduled",
        "--keep",
        os.environ["KEEP"],
    ],
    "WorkingDirectory": str(backend_dir),
    "StartCalendarInterval": slots if len(slots) > 1 else slots[0],
    "StandardOutPath": str(log_dir / "onlineshop-backup.log"),
    "StandardErrorPath": str(log_dir / "onlineshop-backup-error.log"),
}
Path(os.environ["PLIST_PATH"]).write_bytes(plistlib.dumps(job))
PY

if launchctl print "gui/$UID/$LABEL" >/dev/null 2>&1; then
  launchctl bootout "gui/$UID/$LABEL"
fi
launchctl bootstrap "gui/$UID" "$PLIST_PATH"

echo "Backups scheduled every day at ${TIMES//,/, } (local time); the newest $KEEP are kept."
echo "Logs: $LOG_DIR/onlineshop-backup*.log   Change the time: run this script again with --time HH:MM."
