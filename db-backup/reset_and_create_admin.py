#!/usr/bin/env python3
"""
WeCare HMS - POORA DATABASE CLEAR + DEFAULT ADMIN BANAO

⚠️⚠️  YE SAB KUCH DELETE KAR DETA HAI  ⚠️⚠️
      Patients, nurses, visits, billing, attendance - sab.
      Wapas laane ka ek hi raasta hai: backup file.

Isliye ye script chalne se PEHLE apne aap ek backup leti hai, aur
backup fail hone par kuch delete nahi karti.

Chalayein:
    python3 reset_and_create_admin.py

Admin details (chahein to badal sakte hain):
    ADMIN_PHONE=9876543210 ADMIN_PASSWORD='MeraPass123' \
    ADMIN_EMAIL=admin@wecare.in python3 reset_and_create_admin.py

Kuch na dein to backend ke core/config.py se default utha liye jaate hain.
"""

import os
import re
import runpy
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mongo_uri import resolve, masked  # noqa: E402

try:
    from pymongo import MongoClient
except ImportError:
    sys.exit("ERROR: pymongo nahi mila.  pip install pymongo")

HERE = os.path.dirname(os.path.abspath(__file__))
URI, DB_NAME, SOURCE = resolve()


def log(m=""):
    print(m, flush=True)


# ===================================================================
#  Admin details - env se, warna backend ke config.py se
# ===================================================================
def _from_backend_config():
    out = {}
    for raw in ("core/config.py", "../core/config.py",
                os.path.join(os.environ.get("BACKEND_DIR", ""), "core/config.py"),
                "~/fcm_hms/core/config.py", "/var/www/fcm_hms/core/config.py",
                "/opt/fcm_hms/core/config.py", "/root/fcm_hms/core/config.py"):
        if not raw:
            continue
        p = os.path.expanduser(raw)
        if not os.path.isfile(p):
            continue
        text = open(p, encoding="utf-8", errors="replace").read()
        for key, field in (("DEFAULT_ADMIN_PHONE", "phone"),
                           ("DEFAULT_ADMIN_EMAIL", "email"),
                           ("DEFAULT_ADMIN_PASSWORD", "password")):
            m = re.search(rf'^\s*{key}\s*=\s*["\']([^"\']+)["\']', text, re.M)
            if m:
                out[field] = m.group(1)
        if out:
            return out
    return out


def normalize_phone(phone):
    """Backend ke auth.py jaisa hi - warna login match nahi karega."""
    return phone.strip().replace("+91", "").replace(" ", "").replace("-", "")


defaults = _from_backend_config()
ADMIN_PHONE = normalize_phone(
    os.environ.get("ADMIN_PHONE") or defaults.get("phone") or "9876543210")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL") or defaults.get("email") or "admin@wecare.in"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD") or defaults.get("password")

if not ADMIN_PASSWORD:
    sys.exit("ERROR: ADMIN_PASSWORD nahi mila.\n"
             "  ADMIN_PASSWORD='MeraPass123' python3 reset_and_create_admin.py")

# ===================================================================
#  Connect + abhi ka data dikhao
# ===================================================================
client = MongoClient(URI, serverSelectionTimeoutMS=20000)
client.admin.command("ping")
db = client[DB_NAME]

names = sorted(db.list_collection_names())
counts = {n: db[n].count_documents({}) for n in names}
total = sum(counts.values())


def detect_user_collection():
    """User collection ka naam wipe se PEHLE pata karo.

    mongoengine default 'user' rakhta hai, par meta={'collection': ...}
    se badla ja sakta hai. Isliye guess karne ke bajaye dhoondh lete hain:
    jis collection me 'role' + 'phone' wale documents hain, wahi hai.
    """
    if "user" in names:
        return "user"
    for n in names:
        doc = db[n].find_one({"role": {"$exists": True}, "phone": {"$exists": True}})
        if doc and str(doc.get("role", "")).upper() in {
                "ADMIN", "NURSE", "DOCTOR", "PATIENT", "RELATIVE", "STAFF"}:
            return n
    return "user"   # khaali DB - mongoengine ka default


USER_COLLECTION = detect_user_collection()

log("=" * 58)
log(" ⚠️  DATABASE RESET + DEFAULT ADMIN")
log("=" * 58)
log(f" URI    : {masked(URI)}")
log(f" DB     : {DB_NAME}")
log(f" Source : {SOURCE}")
log("=" * 58)
log()
log(" ABHI DATABASE ME YE HAI (sab DELETE hoga):")
log()
for n in names:
    log(f"   {n:<38} {counts[n]:>8}")
log(f"   {'-' * 46}")
log(f"   {'TOTAL':<38} {total:>8} documents")
log()

if total == 0:
    log(" (database pehle se khaali hai)")
log()

# ===================================================================
#  STEP 1 - BACKUP (fail hua to kuch delete nahi hoga)
# ===================================================================
log("=" * 58)
log(" STEP 1 / 3 : BACKUP")
log("=" * 58)

if os.environ.get("SKIP_BACKUP", "").lower() == "yes":
    log(" ⚠️  SKIP_BACKUP=yes - backup nahi liya ja raha!")
    if input("    Bina backup ke aage badhein? 'I ACCEPT DATA LOSS' likhein: ") \
            != "I ACCEPT DATA LOSS":
        sys.exit("Cancel.")
    backup_file = None
else:
    before = set(os.listdir(os.path.join(HERE, "dumps"))) \
        if os.path.isdir(os.path.join(HERE, "dumps")) else set()
    try:
        os.environ.setdefault("MONGO_URI", URI)
        os.environ.setdefault("DB_NAME", DB_NAME)
        runpy.run_path(os.path.join(HERE, "server_backup.py"), run_name="__main__")
    except SystemExit as e:
        if e.code not in (0, None):
            sys.exit(f"\n❌ BACKUP FAIL hua (exit {e.code}). Kuch delete NAHI kiya gaya.")
    except Exception as e:  # noqa: BLE001
        sys.exit(f"\n❌ BACKUP FAIL hua: {e}\n   Kuch delete NAHI kiya gaya.")

    after = set(os.listdir(os.path.join(HERE, "dumps")))
    new = sorted(after - before)
    if not new:
        sys.exit("\n❌ Backup file nahi bani. Kuch delete NAHI kiya gaya.")
    backup_file = os.path.join(HERE, "dumps", new[-1])
    log(f"\n ✅ Backup safe hai: {backup_file}")

# ===================================================================
#  STEP 2 - CONFIRM + WIPE
# ===================================================================
log()
log("=" * 58)
log(" STEP 2 / 3 : DATABASE CLEAR")
log("=" * 58)
log()
log(f" {total} documents, {len(names)} collections DELETE honge.")
log(" Ye UNDO nahi ho sakta (sirf backup se restore).")
log()
log(f" Confirm karne ke liye database ka naam likhein: {DB_NAME}")
if input(" > ").strip() != DB_NAME:
    sys.exit("Naam match nahi hua. Cancel - kuch delete nahi kiya gaya.")

log()
dropped = 0
for n in names:
    db[n].drop()
    dropped += 1
    log(f"   dropped  {n}")
log()
log(f" ✅ {dropped} collections clear ho gaye.")

# ===================================================================
#  STEP 3 - DEFAULT ADMIN
# ===================================================================
log()
log("=" * 58)
log(" STEP 3 / 3 : DEFAULT ADMIN")
log("=" * 58)

# NOTE: backend ka login (routes/auth/auth.py -> /auth/login-password)
# abhi PLAIN comparison karta hai:
#       if data.password != user.password_hash:
# hash_password(...) wali line commented hai. Isliye admin tabhi login
# kar payega jab password_hash me plain password ho. Agar aap backend me
# hashing wapas on karein, to is script me bhi hash lagana padega
# (neeche HASH_PASSWORD=yes se ho jayega).
password_value = ADMIN_PASSWORD
hashed = False
if os.environ.get("HASH_PASSWORD", "").lower() == "yes":
    try:
        from passlib.context import CryptContext
        password_value = CryptContext(
            schemes=["pbkdf2_sha256"], deprecated="auto").hash(ADMIN_PASSWORD)
        hashed = True
    except ImportError:
        sys.exit("ERROR: HASH_PASSWORD=yes ke liye passlib chahiye.  pip install passlib")

admin_doc = {
    "token_version": 0,
    "role": "ADMIN",
    "name": os.environ.get("ADMIN_NAME", "Super Admin"),
    "phone": ADMIN_PHONE,
    "email": ADMIN_EMAIL,
    "password_hash": password_value,
    "otp_verified": True,
    "is_active": True,
    "token": "No_token",          # model me required hai
    "created_at": datetime.utcnow(),
    # ⚠️ permissions.is_super_admin() ka rule:
    #     role == "ADMIN"  AND  admin_permissions KHAALI
    # yaani khaali list = FULL ACCESS. Kuch bhara to limited admin ban jayega.
    "admin_permissions": [],
}

db[USER_COLLECTION].insert_one(dict(admin_doc))

log()
log(f"   collection : {USER_COLLECTION}")
log(f"   role       : ADMIN  (super admin - full access)")
log(f"   phone      : {ADMIN_PHONE}")
log(f"   email      : {ADMIN_EMAIL}")
log(f"   password   : {'<hashed>' if hashed else ADMIN_PASSWORD}")
log()

# verify
check = db[USER_COLLECTION].find_one({"phone": ADMIN_PHONE, "role": "ADMIN"})
if not check:
    sys.exit("❌ Admin create nahi hua - check karein.")
log(" ✅ Admin verify ho gaya (database se dobara padh kar).")

log()
log("=" * 58)
log(" ✅ SAB DONE")
log("=" * 58)
if backup_file:
    log(f" Backup : {backup_file}")
log(f" Login  : phone {ADMIN_PHONE} / password {ADMIN_PASSWORD}")
log()
log(" Ab backend restart kar dein:")
log("   sudo systemctl restart <service-name>     # ya: pm2 restart <app>")
log()
if not hashed:
    log(" ⚠️  Password database me PLAIN TEXT me hai, kyunki backend ka")
    log("    login abhi plain comparison karta hai. Baad me jab hashing")
    log("    wapas on karein, to is script ko HASH_PASSWORD=yes ke saath")
    log("    chalayein.")
