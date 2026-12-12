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

---

## ⚡ Sabse aasaan tareeka (zero config)

Ye do scripts backend ke `core/database.py` se **current database ka URL apne
aap** nikaal leti hain — aapko password kahin likhna hi nahi padta.

### 1. Backup — server par save

```bash
cd ~/db-backup
python3 server_backup.py
```

→ `~/db-backup/dumps/hms_db10-YYYYMMDD-HHMMSS.json.gz` (file permissions `600`)

Script backend ko in jagah dhoondhti hai: `~/fcm_hms`, `/var/www/fcm_hms`,
`/opt/fcm_hms`, `/root/fcm_hms`, `/home/ubuntu/fcm_hms`, ya current folder.
Kahin aur ho to:

```bash
BACKEND_DIR=/path/to/fcm_hms python3 server_backup.py
```

`mongodump` installed ho aur indexes bhi chahiye:
```bash
USE_MONGODUMP=yes python3 server_backup.py
```

### 2. Database clear + default admin

> ⚠️ **Ye sab kuch delete kar deta hai.** Patients, nurses, visits, billing — sab.

```bash
ADMIN_PHONE=9876543210 ADMIN_PASSWORD='MeraPass@123' \
  python3 reset_and_create_admin.py
```

Teen step chalte hain:

| Step | Kya hota hai |
|---|---|
| 1 | **Backup** apne aap liya jaata hai. Fail hua to **kuch delete nahi hota**. |
| 2 | Abhi ka data dikhaya jaata hai, phir aapko database ka naam (`hms_db10`) type karna padta hai |
| 3 | Saare collections drop, phir ek **super admin** banta hai |

Kuch na dein to admin details backend ke `core/config.py` se utha li jaati hain.

Reset ke baad backend restart karein:
```bash
sudo systemctl restart <service-name>     # ya: pm2 restart <app>
```

### Admin ke baare me do zaroori baatein

**1. Super admin = `admin_permissions` KHAALI.** Ye backend ka rule hai:
```python
def is_super_admin(user):
    return user.role == "ADMIN" and not user.admin_permissions
```
Khaali list = **full access**. Agar usme kuch bhar diya, to admin *limited* ho
jayega. Script khaali hi rakhti hai.

**2. Password abhi PLAIN TEXT me save hota hai.** Kyunki backend ka login
plain comparison karta hai:
```python
# routes/auth/auth.py
if data.password != user.password_hash:      # <- hashing commented hai
```
`startup.py` me bhi `hash_password(...)` commented hai. Script isi ke hisaab se
chalti hai, warna admin login hi nahi kar payega.

Jab backend me hashing wapas on karein, tab:
```bash
HASH_PASSWORD=yes python3 reset_and_create_admin.py
```

---

## Server par ye scripts kaise laayein

SSH karke server par jayein, phir **copy-paste**:

```bash
mkdir -p ~/db-backup && cd ~/db-backup

BASE="https://raw.githubusercontent.com/Mr-argha-das/wecare-app/arena/ed1f36ce-wecare-app/db-backup"
for f in backup.sh restore.sh backup_json.py restore_json.py \
         mongo_uri.py server_backup.py reset_and_create_admin.py \
         download_backup.py README.md; do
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

---

## 📥 Backup ko laptop par download kaise karein

Backup file **server par** banti hai. Use apne laptop par laane ke 3 tareeke hain.
Pehle server par ye chalayein — ye khud bata dega ki file kahan hai aur exact
command kya hai:

```bash
cd ~/db-backup
python3 download_backup.py
```

Output me aapko ye sab mil jayega — path, size, sha256, aur copy-paste command:

```
 📦 BACKUP FILE
 Path   : /home/ubuntu/db-backup/dumps/hms_db10-20261005-113000.json.gz
 Size   : 14.82 MB
 sha256 : 999d7de162a7d1a9...

 1️⃣  LAPTOP SE ye command chalayein (server par nahi!)
     scp ubuntu@31.97.x.x:/home/ubuntu/db-backup/dumps/hms_db10-...json.gz .
```

Saari backups dekhni hain to: `python3 download_backup.py --list`

---

### Tareeka 1 — `scp` (sabse aasaan, kuch install nahi karna)

Ye command **apne laptop** par chalayein, server par nahi. Laptop ka terminal
kholein (Windows me PowerShell, Mac me Terminal):

```bash
scp ubuntu@YOUR_SERVER_IP:~/db-backup/dumps/hms_db10-*.json.gz .
```

File jis folder me aap khade hain wahin aa jayegi (`.` ka matlab "yahin").
Desktop par chahiye to:

```bash
cd Desktop
scp ubuntu@YOUR_SERVER_IP:~/db-backup/dumps/hms_db10-*.json.gz .
```

> Windows 10/11 me `scp` pehle se hota hai. Purana PuTTY use karte hain to
> `scp` ki jagah `pscp` likh dein.

File badi hai ya net beech me kat jaata hai? `rsync` use karein — ye ruk kar
wahin se resume karta hai:

```bash
rsync -avP ubuntu@YOUR_SERVER_IP:~/db-backup/dumps/hms_db10-20261005-113000.json.gz .
```

---

### Tareeka 2 — WinSCP / FileZilla (mouse se, command nahi)

Agar terminal se comfortable nahi hain:

| Setting | Value |
|---|---|
| Protocol | **SFTP** |
| Host | aapka server IP |
| Port | **22** |
| Username | `ubuntu` / `root` (jo SSH me use karte hain) |
| Password / Key | wahi jo SSH me lagta hai |

Connect hone ke baad `~/db-backup/dumps/` folder me jaayein aur file ko drag
karke apne laptop me daal lein. **Koi alag setup nahi chahiye** — SFTP wahi
SSH port use karta hai jo already khula hai.

---

### Tareeka 3 — browser se, temporary link

SSH se file nahi nikal pa rahi (jaise aap mobile par hain)? Server par:

```bash
cd ~/db-backup
python3 download_backup.py --serve
```

Ye ek link deta hai:

```
   http://31.97.x.x:8899/S016DMCHjdm2cvE7aEvU4Q/hms_db10-20261005-113000.json.gz
```

Is link ko browser me kholein — download shuru. Safety ke liye:

* Link me **random secret** hai, koi guess nahi kar sakta
* **Ek baar poori file download hote hi link apne aap band** ho jaata hai
* Warna 15 minute baad khud band (`--minutes 30` se badha sakte hain)
* Galat link try karne par sirf 404 milta hai

Port block hai to pehle khol lein, aur **kaam ke baad band kar dein**:

```bash
sudo ufw allow 8899/tcp
# download ke baad:
sudo ufw delete allow 8899/tcp
```

> ⚠️ Ye plain HTTP hai. Patient data ke liye Tareeka 1 ya 2 behtar hai.
> Majboori me ye use karein to pehle `gpg -c` se encrypt kar lein (neeche).

---

### 🚑 `--serve` ka link khul hi nahi raha?

Ek command sab jaanch leti hai:

```bash
python3 download_backup.py --diag
```

Wo batayegi backup file hai ya nahi, server ka IP public hai ya private,
port khaali hai ya nahi, aur ufw/firewalld ki haalat kya hai.

Wajah lagbhag hamesha in 3 me se ek hoti hai:

**1. Link me private IP aa gaya** — `10.x`, `172.16–31.x`, `192.168.x`,
`169.254.x` se shuru hone wala IP internet se **kabhi** nahi khulta. Ye tab
hota hai jab server NAT ke peeche ho (AWS, GCP, kai VPS). Hosting panel me
jo IP likha hai wahi daalein:

```bash
python3 download_backup.py --serve --host-ip 31.97.x.x
```

Script khud bhi warning deti hai: `⚠️ Ye PRIVATE IP hai`.

**2. Hosting ka firewall** — server ke andar `ufw allow` kar dene se kaam
nahi chalta, hosting company alag se bahar block karti hai:

| Hosting | Kahan allow karein |
|---|---|
| AWS | EC2 → Security Groups → Inbound rules |
| DigitalOcean | Networking → Firewalls |
| Hostinger VPS | panel → Firewall |
| Oracle Cloud | VCN → Security Lists → Ingress |

Script ka output dekhein — agar `Server: ✅ andar se chal raha hai` likha hai
to script bilkul theek hai, sirf traffic bahar se andar nahi aa pa raha.
Ye bhi likha aayega agar 1 minute tak koi request hi nahi pahunchi.

**3. Port pehle se use me hai** — script khud bata degi kaun baitha hai.
Doosra port le lein: `--port 9123`

---

### 🔐 Firewall nahi khol sakte? SSH tunnel (ye hamesha chalta hai)

Koi naya port kholna hi nahi padta — sirf SSH (port 22) chahiye, jo already
khula hai.

```bash
python3 download_backup.py --tunnel     # poora tareeka print karegi
```

Chhota version:

```bash
# server par
python3 download_backup.py --serve

# laptop par NAYA terminal (chalta chhod dein, kuch print nahi hoga)
ssh -N -L 8899:127.0.0.1:8899 ubuntu@SERVER_IP
```

Ab laptop ke browser me wahi link kholein, bas IP ki jagah `127.0.0.1`:

```
http://127.0.0.1:8899/<token>/hms_db10-20261005-113000.json.gz
```

> Agar SSH chal raha hai to `scp` (Tareeka 1) bhi chal jayega — wo isse
> aasaan hai. Tunnel sirf tab chahiye jab browser se hi download karna ho.

---

### Download ke baad verify zaroor karein

File beech me kat jaaye to pata nahi chalta — restore ke waqt pata chalta hai.
Server par `download_backup.py` jo sha256 dikhata hai, wahi laptop par bhi
aana chahiye:

```bash
# Mac / Linux
shasum -a 256 hms_db10-20261005-113000.json.gz

# Windows
certutil -hashfile hms_db10-20261005-113000.json.gz SHA256
```

Aur file sahi-salaamat hai ya nahi, ye bhi check ho sakta hai:

```bash
gzip -t hms_db10-20261005-113000.json.gz && echo "file theek hai"
```

---

### File bahut badi ho to

```bash
# server par 100 MB ke tukde karein
cd ~/db-backup/dumps
split -b 100M hms_db10-20261005-113000.json.gz part-

# laptop par sab download karke jod dein
cat part-* > hms_db10-20261005-113000.json.gz
```

---

### Kahin aur bhejna ho to pehle encrypt karein

Email, WhatsApp, Google Drive — kahin bhi bhejne se pehle:

```bash
gpg -c hms_db10-20261005-113000.json.gz      # password maangega
# ab sirf .gpg file bhejein, password alag channel se batayein

# kholne ke liye:
gpg -d hms_db10-20261005-113000.json.gz.gpg > hms_db10-20261005-113000.json.gz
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
