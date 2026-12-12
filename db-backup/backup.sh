#!/usr/bin/env bash
# =====================================================================
#  WeCare HMS - POORA DATABASE BACKUP (ek hi file me)
#
#  Ye script poore MongoDB database ka ek compressed archive banati hai
#  jise baad me restore.sh se wapas import kiya ja sakta hai.
#
#  Chalane ka tareeka:
#      export MONGO_URI='mongodb+srv://USER:PASS@HOST'
#      ./backup.sh
#
#  Ya seedha:
#      MONGO_URI='mongodb+srv://...' ./backup.sh
#
#  Output: hms_db10-YYYYMMDD-HHMM.archive.gz   (ek hi file)
# =====================================================================
set -euo pipefail

DB_NAME="${DB_NAME:-hms_db10}"
OUT_DIR="${OUT_DIR:-$PWD/dumps}"
STAMP="$(date +%Y%m%d-%H%M)"
OUT_FILE="$OUT_DIR/${DB_NAME}-${STAMP}.archive.gz"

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
  echo
  echo "  export MONGO_URI='mongodb+srv://USER:PASS@HOST'"
  echo "  ./backup.sh"
  echo
  echo "URI aapke backend ke core/database.py me hai."
  exit 1
fi

# ------------------------------------------------------- safety check
# Dump me patient records, Aadhaar documents aur phone numbers hote hain.
# Ye kabhi bhi git repo ke andar nahi jaana chahiye.
if git -C "$OUT_DIR" rev-parse --git-dir >/dev/null 2>&1; then
  echo "⚠️  WARNING: $OUT_DIR ek git repo ke andar hai."
  echo "   Database dump me patient data hota hai - ise kabhi commit na karein."
  read -r -p "   Phir bhi continue karein? (yes/no) " ok
  [ "$ok" = "yes" ] || exit 1
fi

# ------------------------------------------------------- tool present?
if ! command -v mongodump >/dev/null 2>&1; then
  cat <<'MSG'
ERROR: `mongodump` install nahi hai.

Do raaste hain:

  1) MongoDB Database Tools install karein:
       Ubuntu/Debian:
         wget https://fastdl.mongodb.org/tools/db/mongodb-database-tools-ubuntu2204-x86_64-100.10.0.deb
         sudo apt install ./mongodb-database-tools-*.deb
       macOS:
         brew install mongodb-database-tools

  2) Ya sirf Python wali script chalayein (kuch extra install nahi chahiye,
     backend ka pymongo hi kaafi hai):
       python3 backup_json.py
MSG
  exit 1
fi

mkdir -p "$OUT_DIR"

echo "=============================================="
echo " Database : $DB_NAME"
echo " Output   : $OUT_FILE"
echo "=============================================="
echo

# --archive=<file>  -> sab kuch EK file me
# --gzip            -> compressed
mongodump \
  --uri="$MONGO_URI" \
  --db="$DB_NAME" \
  --archive="$OUT_FILE" \
  --gzip \
  --readPreference=secondaryPreferred

# ----------------------------------------------------------- verify
if [ ! -s "$OUT_FILE" ]; then
  echo "❌ Backup file khaali hai - kuch galat hua."
  exit 1
fi

SIZE="$(du -h "$OUT_FILE" | cut -f1)"

echo
echo "=============================================="
echo " ✅ BACKUP DONE"
echo "=============================================="
echo " File : $OUT_FILE"
echo " Size : $SIZE"
echo
echo " Restore karne ke liye:"
echo "   MONGO_URI='...' ./restore.sh \"$OUT_FILE\""
echo
echo " ⚠️  Is file me patient data hai. Ise public jagah"
echo "    (GitHub, Google Drive public link) par mat daalein."
