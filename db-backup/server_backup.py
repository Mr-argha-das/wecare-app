#!/usr/bin/env python3
"""
WeCare HMS - CURRENT DATABASE KA BACKUP, SERVER PAR SAVE

URI apne aap mil jaata hai (backend ke core/database.py se), isliye
server par bas itna chalayein:

    python3 server_backup.py

Output: ./dumps/hms_db10-YYYYMMDD-HHMM.json.gz   (ek hi file)

Agar `mongodump` installed ho to wo bhi use kar sakte hain (indexes bhi
aate hain):

    USE_MONGODUMP=yes python3 server_backup.py
"""

import gzip
import os
import subprocess
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mongo_uri import resolve, masked  # noqa: E402

try:
    from pymongo import MongoClient
    from bson import json_util
except ImportError:
    sys.exit("ERROR: pymongo nahi mila.  pip install pymongo\n"
             "(backend ke virtualenv me chalayein - wahan pehle se hoga)")

URI, DB_NAME, SOURCE = resolve()
OUT_DIR = os.environ.get("OUT_DIR") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "dumps")
os.makedirs(OUT_DIR, exist_ok=True)
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S")


def log(msg=""):
    print(msg, flush=True)


log("=" * 58)
log(" WeCare HMS - DATABASE BACKUP")
log("=" * 58)
log(f" URI    : {masked(URI)}")
log(f" DB     : {DB_NAME}")
log(f" Source : {SOURCE}")
log(f" Out    : {OUT_DIR}")
log("=" * 58)
log()


def backup_with_mongodump():
    out = os.path.join(OUT_DIR, f"{DB_NAME}-{STAMP}.archive.gz")
    cmd = ["mongodump", f"--uri={URI}", f"--db={DB_NAME}",
           f"--archive={out}", "--gzip"]
    log("mongodump chal raha hai...")
    subprocess.run(cmd, check=True)
    return out


def backup_with_python():
    client = MongoClient(URI, serverSelectionTimeoutMS=20000)
    client.admin.command("ping")
    db = client[DB_NAME]

    names = sorted(db.list_collection_names())
    if not names:
        sys.exit(f"ERROR: '{DB_NAME}' me koi collection nahi mila.")

    payload = {
        "_meta": {
            "database": DB_NAME,
            "exported_at": datetime.utcnow().isoformat() + "Z",
            "format": "mongodb-extended-json-v2",
            "tool": "server_backup.py",
        },
        "collections": {},
    }

    total = 0
    for name in names:
        docs = list(db[name].find({}))
        payload["collections"][name] = docs
        total += len(docs)
        log(f"  {name:<38} {len(docs):>8} documents")

    log()
    log(f"  {'TOTAL':<38} {total:>8} documents")
    log()

    out = os.path.join(OUT_DIR, f"{DB_NAME}-{STAMP}.json.gz")
    with gzip.open(out, "wt", encoding="utf-8") as fh:
        fh.write(json_util.dumps(payload))

    # verify: dobara padh kar count milao
    with gzip.open(out, "rt", encoding="utf-8") as fh:
        back = json_util.loads(fh.read())
    got = sum(len(v) for v in back["collections"].values())
    if got != total:
        sys.exit(f"❌ VERIFY FAIL: likha {total}, padha {got}")
    log("  verify: OK (file dobara padh kar count milaya)")
    return out


if os.environ.get("USE_MONGODUMP", "").lower() == "yes":
    out_file = backup_with_mongodump()
else:
    out_file = backup_with_python()

size_mb = os.path.getsize(out_file) / (1024 * 1024)
os.chmod(out_file, 0o600)          # sirf owner padh sake

log()
log("=" * 58)
log(" ✅ BACKUP DONE")
log("=" * 58)
log(f" File : {out_file}")
log(f" Size : {size_mb:.2f} MB")
log()
log(" Laptop par laane ke liye (apne laptop se chalayein):")
log(f"   scp USER@SERVER_IP:{out_file} .")
log()
log(" ⚠️  Is file me patient data hai - public jagah par mat daalein.")
