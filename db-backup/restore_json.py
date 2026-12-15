#!/usr/bin/env python3
"""
WeCare HMS - DATABASE RESTORE (backup_json.py ki banayi .json.gz file se)

    export MONGO_URI='mongodb+srv://USER:PASS@HOST'
    python3 restore_json.py dumps/hms_db10-20261209-1430.json.gz

Default SAFE mode: purana data nahi hatata, duplicate _id skip karta hai.
Poora replace karna ho to:

    DROP=yes python3 restore_json.py <file>
"""

import gzip
import os
import sys

try:
    from pymongo import MongoClient
    from pymongo.errors import BulkWriteError
    from bson import json_util
except ImportError:
    sys.exit("ERROR: pymongo nahi mila.  pip install pymongo")

if len(sys.argv) < 2:
    sys.exit("Usage: MONGO_URI='...' python3 restore_json.py <file.json.gz>")

path = sys.argv[1]
if not os.path.isfile(path):
    sys.exit(f"ERROR: file nahi mili: {path}")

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
    sys.exit("ERROR: MONGO_URI set nahi hai.")

DROP = os.environ.get("DROP", "no").lower() == "yes"

opener = gzip.open if path.endswith(".gz") else open
with opener(path, "rt", encoding="utf-8") as fh:
    payload = json_util.loads(fh.read())

meta = payload.get("_meta", {})
collections = payload["collections"]
db_name = os.environ.get("DB_NAME") or meta.get("database", "hms_db10")
total = sum(len(v) for v in collections.values())

print("=" * 46)
print(f" File        : {path}")
print(f" Exported at : {meta.get('exported_at', 'unknown')}")
print(f" Database    : {db_name}")
print(f" Collections : {len(collections)}")
print(f" Documents   : {total}")
print(f" Mode        : {'DROP (purana data MIT jayega)' if DROP else 'SAFE (merge)'}")
print("=" * 46)
print()

if DROP:
    print("⚠️  DROP mode: maujooda collections DELETE ho jayenge.")
    if input("   Pakka? 'DELETE' type karein: ") != "DELETE":
        sys.exit("Cancel.")
    print()

client = MongoClient(URI, serverSelectionTimeoutMS=20000)
client.admin.command("ping")
db = client[db_name]

inserted = skipped = 0
for name, docs in sorted(collections.items()):
    if DROP:
        db[name].drop()

    if not docs:
        print(f"  {name:<36} {'0':>8} (khaali)")
        continue

    try:
        # ordered=False -> ek duplicate pure batch ko nahi rokta
        res = db[name].insert_many(docs, ordered=False)
        n = len(res.inserted_ids)
    except BulkWriteError as e:
        n = e.details.get("nInserted", 0)
        dupes = len(e.details.get("writeErrors", []))
        skipped += dupes
    inserted += n
    print(f"  {name:<36} {n:>8} inserted")

print()
print("=" * 46)
print(" ✅ RESTORE DONE")
print("=" * 46)
print(f" Inserted : {inserted}")
if skipped:
    print(f" Skipped  : {skipped}  (pehle se maujood the)")
