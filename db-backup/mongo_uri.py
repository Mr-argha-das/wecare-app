#!/usr/bin/env python3
"""
Current database ka URI dhoondhne wala shared helper.

Priority:
  1. MONGO_URI environment variable
  2. db-backup/mongo.env file
  3. Backend ke core/database.py se APNE AAP nikaal lo  <-- "current database"

(3) isliye hai taki aapko kahin bhi password type na karna pade - script
wahi URI use karti hai jo abhi live backend use kar raha hai.

Akela bhi chala sakte hain (sirf check karne ke liye, password chhupa kar):
    python3 mongo_uri.py
"""

import os
import re
import sys

# Backend ki common jagah. Pehla jo mil jaye, wahi use hoga.
CANDIDATE_PATHS = [
    "core/database.py",
    "../core/database.py",
    "~/fcm_hms/core/database.py",
    "~/hms/core/database.py",
    "~/backend/core/database.py",
    "/var/www/fcm_hms/core/database.py",
    "/opt/fcm_hms/core/database.py",
    "/root/fcm_hms/core/database.py",
    "/home/ubuntu/fcm_hms/core/database.py",
]

# connect(... host="mongodb+srv://..." ...)
# (?!\#) -> commented-out lines ko skip karo, warna purana/dead URL uth jayega.
# VERBOSE mode use NAHI kar rahe: usme '#' comment shuru kar deta hai.
_HOST_RE = re.compile(
    r'^\s*(?!\#).*?host\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)
_DB_RE = re.compile(
    r'^\s*(?!\#).*?\bdb\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)


def _load_env_file():
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "mongo.env")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _search_backend_paths():
    """core/database.py dhoondho aur usme se host + db nikaalo."""
    extra = os.environ.get("BACKEND_DIR")
    paths = list(CANDIDATE_PATHS)
    if extra:
        paths.insert(0, os.path.join(extra, "core/database.py"))

    for raw in paths:
        path = os.path.expanduser(raw)
        if not os.path.isfile(path):
            continue
        try:
            text = open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        host = _HOST_RE.search(text)
        if not host:
            continue
        db = _DB_RE.search(text)
        return host.group(1).strip(), (db.group(1).strip() if db else None), path
    return None, None, None


def resolve(default_db="hms_db10"):
    """(uri, db_name, source) lautata hai. Na mile to SystemExit."""
    _load_env_file()

    uri = os.environ.get("MONGO_URI")
    db = os.environ.get("DB_NAME")
    if uri:
        source = "MONGO_URI env / mongo.env"
    else:
        uri, found_db, path = _search_backend_paths()
        if not uri:
            sys.exit(
                "ERROR: database URI nahi mila.\n\n"
                "Teen me se koi ek karein:\n"
                "  1) export MONGO_URI='mongodb+srv://USER:PASS@HOST'\n"
                "  2) mongo.env file banayein (chmod 600)\n"
                "  3) BACKEND_DIR set karein, jaise:\n"
                "       BACKEND_DIR=/path/to/fcm_hms python3 " +
                os.path.basename(sys.argv[0] or "script") + "\n"
            )
        db = db or found_db
        source = path

    # URI me /dbname ho to wahi default
    if not db:
        tail = uri.split("/")[-1].split("?")[0]
        db = tail if tail and "." not in tail else default_db

    return uri, db or default_db, source


def masked(uri):
    """Password chhupa kar URI dikhao (logs me leak na ho)."""
    return re.sub(r"://([^:/@]+):([^@]+)@", r"://\1:*****@", uri)


if __name__ == "__main__":
    u, d, src = resolve()
    print(f"URI    : {masked(u)}")
    print(f"DB     : {d}")
    print(f"Source : {src}")
