# WeCare HMS — Database Backup & Restore

Poore database ka backup **ek hi file** me, jise baad me import kiya ja sake.

Database: **MongoDB Atlas**, db name **`hms_db10`**
(connection string backend ke `core/database.py` me hai)

---

## 🚨 Pehle ye padhein — credentials leak ho chuke hain

`Mr-argha-das/fcm_hms` **public repo** hai, aur usme ye committed hai:

| File | Kya leak hua |
|---|---|
| `core/database.py` | **MongoDB Atlas ka full username + password** (plain text) |
| `.env` | `EMAIL_PASS`, `DIGIKEY_CLIENT_SECRET`, `ADHAR_KEY`, `ADHAR_SECRECT` |
| `core/config.py` | `DEFAULT_ADMIN_PASSWORD` |

`.gitignore` me `env/` aur `venv/` hai, par **`.env` nahi** — isi wajah se wo commit ho gaya.

**Matlab:** internet par kisi ko bhi aapke poore patient database ka
read + write + **delete** access hai. Ye healthcare data hai — patient records,
Aadhaar documents, phone numbers.

**Backup lena sabse pehla kaam hai (neeche steps), aur uske turant baad:**

1. MongoDB Atlas → Database Access → `infozodex_db_user` ka **password badlein**
2. Atlas → Network Access → IP allowlist me **sirf server ka IP** rakhein (`0.0.0.0/0` hataayein)
3. Naya password `.env` me daalein, code me **kabhi nahi**:
   ```python
   # core/database.py
   import os
   from mongoengine import connect

   def init_db():
       connect(host=os.environ["MONGO_URI"])
   ```
4. `.gitignore` me `.env` add karein, phir:
   ```bash
   git rm --cached .env
   git commit -m "Remove committed secrets"
   ```
5. Email password, DigiKey secret aur Aadhaar API keys bhi **rotate** karein
6. Repo ko **private** kar dein

> ⚠️ Git history se purane secrets tab bhi padhe ja sakte hain. Isliye
> har key ko badalna zaroori hai — sirf file delete karna kaafi nahi.

---

---

## Server par ye scripts kaise laayein

SSH karke server par jayein, phir **copy-paste**:

```bash
mkdir -p ~/db-backup && cd ~/db-backup

BASE="https://raw.githubusercontent.com/Mr-argha-das/wecare-app/arena/ed1f36ce-wecare-app/db-backup"
for f in backup.sh restore.sh backup_json.py restore_json.py README.md; do
  curl -fsSL "$BASE/$f" -o "$f"
done

chmod +x backup.sh restore.sh
ls -la
```

Repo public hai, isliye koi login/token nahi chahiye.

### Credentials ko history se bachayein

Password seedha command me likhne par wo `~/.bash_history` me save ho jaata hai.
Isliye ek file bana lein:

```bash
cd ~/db-backup
printf 'MONGO_URI=mongodb+srv://USER:PASS@data.yycywiw.mongodb.net\n' > mongo.env
chmod 600 mongo.env
```

Scripts isse apne aap padh leti hain — ab bas:

```bash
./backup.sh
```

File ban jayegi: `~/db-backup/dumps/hms_db10-YYYYMMDD-HHMM.archive.gz`

### File ko apne laptop par laana

Server se nikaalne ke liye, **apne laptop** se chalayein (server par nahi):

```bash
scp user@YOUR_SERVER_IP:~/db-backup/dumps/hms_db10-*.archive.gz .
```

---

## Backup lena

### Tareeka 1 — `mongodump` (recommended, sabse pakka)

```bash
cd db-backup
chmod +x backup.sh restore.sh

# ya to mongo.env banayein (upar dekhein), ya:
export MONGO_URI='mongodb+srv://USER:PASS@data.yycywiw.mongodb.net'
./backup.sh
```

Output:
```
dumps/hms_db10-20261209-1430.archive.gz
```

Ye **ek hi file** hai — isi ko sambhaal kar rakhein.

`mongodump` na ho to:
```bash
# Ubuntu / Debian
wget https://fastdl.mongodb.org/tools/db/mongodb-database-tools-ubuntu2204-x86_64-100.10.0.deb
sudo apt install ./mongodb-database-tools-*.deb

# macOS
brew install mongodb-database-tools
```

### Tareeka 2 — sirf Python (kuch install nahi karna)

Backend ke server par `pymongo` pehle se hai, to seedha:

```bash
export MONGO_URI='mongodb+srv://USER:PASS@data.yycywiw.mongodb.net'
python3 backup_json.py
```

Output:
```
dumps/hms_db10-20261209-1430.json.gz
```

Ye script har collection ka count print karti hai, aur file likhne ke baad
**dobara padh kar verify** bhi karti hai.

---

## Restore karna

### `mongodump` wali file se

```bash
export MONGO_URI='mongodb+srv://USER:PASS@NEW-HOST'

# SAFE - purana data nahi hatta, sirf missing documents aate hain
./restore.sh dumps/hms_db10-20261209-1430.archive.gz

# POORA REPLACE - purana data delete ho jayega (confirmation maangta hai)
DROP=yes ./restore.sh dumps/hms_db10-20261209-1430.archive.gz
```

### Python wali file se

```bash
export MONGO_URI='mongodb+srv://USER:PASS@NEW-HOST'

python3 restore_json.py dumps/hms_db10-20261209-1430.json.gz
DROP=yes python3 restore_json.py dumps/hms_db10-20261209-1430.json.gz
```

---

## Dono me farak

| | `mongodump` (.archive.gz) | Python (.json.gz) |
|---|---|---|
| Install chahiye | MongoDB Database Tools | kuch nahi (pymongo) |
| Indexes bhi aate hain | ✅ haan | ❌ nahi (sirf data) |
| File size | chhoti | thodi badi |
| Padhne layak | ❌ binary | ✅ JSON (unzip karke dekh sakte hain) |
| Data types safe | ✅ | ✅ (Extended JSON) |

Dono se poora data wapas aata hai. Agar confusion ho to **`mongodump` wala**
use karein — wo official tool hai aur indexes bhi laata hai.

---

## ⚠️ Backup file ko kahan NA rakhein

Is file me patient medical records, Aadhaar documents aur phone numbers hain.

- ❌ GitHub par commit **mat** karein (ye repo public hai)
- ❌ Public Google Drive / Dropbox link par mat daalein
- ❌ WhatsApp par mat bhejein
- ✅ Encrypted drive, ya private cloud storage (restricted access)
- ✅ Chahein to pehle encrypt kar lein:
  ```bash
  gpg -c dumps/hms_db10-20261209-1430.archive.gz
  # password maangega -> .gpg file bante hi original delete kar dein
  ```

---

## Roz apne aap backup (optional)

Server par cron laga dein:

```bash
crontab -e
```

```cron
# Roz raat 2 baje backup, 14 din se purane delete
0 2 * * * cd /path/to/db-backup && MONGO_URI='mongodb+srv://...' ./backup.sh >> backup.log 2>&1
0 3 * * * find /path/to/db-backup/dumps -name '*.gz' -mtime +14 -delete
```

> `MONGO_URI` ko crontab me likhne ke bajaye ek file me rakhein jiske
> permissions `chmod 600` hon, aur script me usse source karein.
