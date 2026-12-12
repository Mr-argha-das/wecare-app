#!/usr/bin/env bash
# =====================================================================
#  WeCare HMS - DATABASE RESTORE (backup.sh ki banayi file se)
#
#      MONGO_URI='mongodb+srv://USER:PASS@HOST' ./restore.sh <file.archive.gz>
#
#  ⚠️ DHYAN DEIN: default me ye SAFE mode me chalta hai (purana data
#     nahi hatata, sirf missing documents daalta hai).
#     Poora replace karna ho to:  DROP=yes ./restore.sh <file>
# =====================================================================
set -euo pipefail

ARCHIVE="${1:-}"
DB_NAME="${DB_NAME:-hms_db10}"
DROP="${DROP:-no}"

if [ -z "$ARCHIVE" ]; then
  echo "Usage: MONGO_URI='...' ./restore.sh <file.archive.gz>"
  exit 1
fi
if [ ! -f "$ARCHIVE" ]; then
  echo "ERROR: file nahi mili: $ARCHIVE"
  exit 1
fi
# ---------------------------------------------------------------- URI
# Password ko command line par likhne se wo ~/.bash_history me save ho
# jaata hai. Behtar: ek file banayein jise sirf aap padh sakein.
#
#     printf 'MONGO_URI=mongodb+srv://USER:PASS@HOST\n' > mongo.env
#     chmod 600 mongo.env
#
# Script usse apne aap utha legi.
if [ -z "${MONGO_URI:-}" ] && [ -f "$(dirname "$0")/mongo.env" ]; then
  # shellcheck disable=SC1090
  set -a; . "$(dirname "$0")/mongo.env"; set +a
fi

if [ -z "${MONGO_URI:-}" ]; then
  echo "ERROR: MONGO_URI set nahi hai."
  exit 1
fi
if ! command -v mongorestore >/dev/null 2>&1; then
  echo "ERROR: mongorestore install nahi hai (MongoDB Database Tools)."
  echo "Python wala backup use kiya tha to: python3 restore_json.py $ARCHIVE"
  exit 1
fi

echo "=============================================="
echo " Archive : $ARCHIVE"
echo " Database: $DB_NAME"
echo " Mode    : $([ "$DROP" = "yes" ] && echo 'DROP (purana data MIT jayega)' || echo 'SAFE (merge)')"
echo "=============================================="
echo

if [ "$DROP" = "yes" ]; then
  echo "⚠️  DROP mode: '$DB_NAME' ka maujooda data DELETE ho jayega."
  read -r -p "   Pakka? 'DELETE' type karein: " ok
  [ "$ok" = "DELETE" ] || { echo "Cancel."; exit 1; }
fi

ARGS=(--uri="$MONGO_URI" --archive="$ARCHIVE" --gzip)
[ "$DROP" = "yes" ] && ARGS+=(--drop)

mongorestore "${ARGS[@]}"

echo
echo "✅ RESTORE DONE"
