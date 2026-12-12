#!/usr/bin/env python3
"""
WeCare HMS - POORA DATABASE BACKUP (sirf Python, mongodump ki zaroorat nahi)

Backend ke server par pymongo pehle se installed hai, isliye ye script
bina kuch extra install kiye chal jati hai.

Chalayein:
    export MONGO_URI='mongodb+srv://USER:PASS@HOST'
    python3 backup_json.py

Output: dumps/hms_db10-YYYYMMDD-HHMM.json.gz   (ek hi file)

Ye "Extended JSON" format use karta hai (bson.json_util), isliye
ObjectId / datetime / Decimal jaise MongoDB types bilkul waise ke waise
wapas restore hote hain - normal json.dumps me ye kharab ho jaate hain.
"""

import gzip
import json
import os
import sys
from datetime import datetime

try:
    from pymongo import MongoClient
    from bson import json_util
except ImportError:
    sys.exit(
        "ERROR: pymongo nahi mila.\n"
        "       pip install pymongo\n"
        "       (backend ke virtualenv me chalayein, wahan pehle se hoga)"
    )

DB_NAME = os.environ.get("DB_NAME", "hms_db10")
OUT_DIR = os.environ.get("OUT_DIR", os.path.join(os.getcwd(), "dumps"))
def _load_env_file():
    """mongo.env se MONGO_URI utha lo, taki password shell history me na jaye."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mongo.env")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env_file()

URI = os.environ.get("MONGO_URI")

if not URI:
    sys.exit(
        "ERROR: MONGO_URI set nahi hai.\n\n"
        "  export MONGO_URI='mongodb+srv://USER:PASS@HOST'\n"
        "  python3 backup_json.py\n\n"
        "URI backend ke core/database.py me hai."
    )

os.makedirs(OUT_DIR, exist_ok=True)
stamp = datetime.now().strftime("%Y%m%d-%H%M")
out_path = os.path.join(OUT_DIR, f"{DB_NAME}-{stamp}.json.gz")

print("=" * 46)
print(f" Database : {DB_NAME}")
print(f" Output   : {out_path}")
print("=" * 46)
print()

client = MongoClient(URI, serverSelectionTimeoutMS=20000)
client.admin.command("ping")          # fail fast agar URI galat ho
db = client[DB_NAME]

collections = sorted(db.list_collection_names())
if not collections:
    sys.exit(f"ERROR: '{DB_NAME}' me koi collection nahi mila. DB name check karein.")

payload = {
    "_meta": {
        "database": DB_NAME,
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "format": "mongodb-extended-json-v2",
        "tool": "backup_json.py",
    },
    "collections": {},
}

total = 0
for name in collections:
    docs = list(db[name].find({}))
    payload["collections"][name] = docs
    total += len(docs)
    print(f"  {name:<36} {len(docs):>8} documents")

print()
print(f"  {'TOTAL':<36} {total:>8} documents")
print()

# json_util.dumps -> Extended JSON (types safe rehte hain)
text = json_util.dumps(payload, indent=None)

with gzip.open(out_path, "wt", encoding="utf-8") as fh:
    fh.write(text)

size_mb = os.path.getsize(out_path) / (1024 * 1024)

# -------- verify: dobara padh kar check karo ki file sahi hai --------
with gzip.open(out_path, "rt", encoding="utf-8") as fh:
    check = json_util.loads(fh.read())
assert sum(len(v) for v in check["collections"].values()) == total, "verify FAIL"

print("=" * 46)
print(" ✅ BACKUP DONE (verified)")
print("=" * 46)
print(f" File        : {out_path}")
print(f" Size        : {size_mb:.2f} MB")
print(f" Collections : {len(collections)}")
print(f" Documents   : {total}")
print()
print(" Restore karne ke liye:")
print(f"   MONGO_URI='...' python3 restore_json.py \"{out_path}\"")
print()
print(" ⚠️  Is file me patient data hai. Public jagah par mat daalein.")
