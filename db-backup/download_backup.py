#!/usr/bin/env python3
"""
download_backup.py  --  backup file ko laptop par laane ka helper.

Ye script SERVER par chalti hai. Ye khud kuch download nahi karti -
ye aapko batati hai ki kaunsi file latest hai, uska size/sha256 kya hai,
aur copy-paste karne layak EXACT command deti hai.

Use:
  python3 download_backup.py              # latest backup ki info + scp command
  python3 download_backup.py --list       # saare backups dikhao
  python3 download_backup.py --serve      # browser se download karne ke liye
                                          # ek baar ka temporary link banao
  python3 download_backup.py --serve --port 8899 --minutes 15

Options:
  --file PATH     kisi khaas file ke liye (default: sabse nayi)
  --list          dumps/ folder ki saari files
  --serve         temporary one-time HTTP link (port khula hona chahiye)
  --port N        default 8899
  --minutes N     link kitni der zinda rahe, default 15
"""

import argparse
import hashlib
import os
import secrets
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

try:                       # nohup / log file me bhi turant output dikhe
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.environ.get("OUT_DIR") or os.path.join(HERE, "dumps")

EXTS = (".json.gz", ".archive.gz", ".gz", ".gpg")


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.2f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024.0


def find_dumps():
    if not os.path.isdir(OUT_DIR):
        return []
    files = [
        os.path.join(OUT_DIR, f)
        for f in os.listdir(OUT_DIR)
        if f.endswith(EXTS) and os.path.isfile(os.path.join(OUT_DIR, f))
    ]
    files.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return files


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def local_ip():
    """Server ka bahar dikhne wala IP guess karo (internet ki zarurat nahi)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return None


def whoami():
    try:
        import getpass
        return getpass.getuser()
    except Exception:
        return "USER"


# --------------------------------------------------------------------------
# info mode
# --------------------------------------------------------------------------
def show_info(path):
    size = os.path.getsize(path)
    user = whoami()
    ip = local_ip() or "SERVER_IP"
    name = os.path.basename(path)

    print()
    print("=" * 66)
    print(" 📦 BACKUP FILE")
    print("=" * 66)
    print(f" Path   : {path}")
    print(f" Size   : {human(size)}")
    print(f" Banayi : {time.strftime('%d %b %Y, %I:%M %p', time.localtime(os.path.getmtime(path)))}")
    print(" sha256 : (gin raha hoon...)", end="\r", flush=True)
    digest = sha256(path)
    print(f" sha256 : {digest}")
    print()
    print("-" * 66)
    print(" 1️⃣  LAPTOP SE ye command chalayein (server par nahi!)")
    print("-" * 66)
    print()
    print("   Mac / Linux / Windows PowerShell:")
    print(f"     scp {user}@{ip}:{path} .")
    print()
    print("   Windows (purana, PuTTY wala pscp):")
    print(f"     pscp {user}@{ip}:{path} .")
    print()
    print("   Bada file / net kat jaata ho (resume ho jaata hai):")
    print(f"     rsync -avP {user}@{ip}:{path} .")
    print()
    print("-" * 66)
    print(" 2️⃣  Download ke baad laptop par verify karein")
    print("-" * 66)
    print(f"     Mac/Linux : shasum -a 256 {name}")
    print(f"     Windows   : certutil -hashfile {name} SHA256")
    print(f"     Dono jagah ye aana chahiye: {digest[:32]}...")
    print()
    print("-" * 66)
    print(" 3️⃣  SSH nahi aata? GUI use karein")
    print("-" * 66)
    print("     WinSCP ya FileZilla kholein ->")
    print("       Protocol : SFTP      Port : 22")
    print(f"       Host     : {ip}")
    print(f"       Username : {user}")
    print(f"     Phir folder {OUT_DIR} me jaakar file drag kar lein.")
    print()
    print("     SSH bilkul possible hi nahi? To:")
    print("       python3 download_backup.py --serve")
    print()
    print(" ⚠️  Is file me patient data hai. Email/WhatsApp par mat bhejein.")
    print("     Kahin bhar bhejna ho to pehle encrypt karein:")
    print(f"       gpg -c {path}        # .gpg file bhejein, password alag se")
    print()


# --------------------------------------------------------------------------
# serve mode -- ek baar ka temporary link
# --------------------------------------------------------------------------
class OneShot(BaseHTTPRequestHandler):
    file_path = None
    token = None
    done = threading.Event()

    def log_message(self, fmt, *args):      # default noisy logging band
        pass

    def _deny(self):
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()
        print(f"   ⛔ galat link try hua ({self.client_address[0]}) - ignore kiya")

    def _ok_path(self):
        want = "/" + OneShot.token + "/" + os.path.basename(OneShot.file_path)
        return self.path == want

    def do_HEAD(self):
        if not self._ok_path():
            return self._deny()
        size = os.path.getsize(OneShot.file_path)
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size))
        self.end_headers()

    def do_GET(self):
        if not self._ok_path():
            return self._deny()
        size = os.path.getsize(OneShot.file_path)
        name = os.path.basename(OneShot.file_path)
        print(f"   ⬇️  download shuru ({self.client_address[0]}) ...")
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(size))
        self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.end_headers()
        sent = 0
        try:
            with open(OneShot.file_path, "rb") as fh:
                while True:
                    chunk = fh.read(256 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    sent += len(chunk)
        except Exception as exc:
            print(f"   ⚠️  download beech me ruk gaya ({exc}) - link abhi bhi zinda hai")
            return
        if sent == size:
            print(f"   ✅ poori file chali gayi ({human(size)}) - link ab band kar raha hoon")
            OneShot.done.set()


def serve(path, port, minutes):
    token = secrets.token_urlsafe(16)
    OneShot.file_path = path
    OneShot.token = token
    OneShot.done.clear()

    ip = local_ip() or "SERVER_IP"
    name = os.path.basename(path)
    url = f"http://{ip}:{port}/{token}/{name}"

    try:
        httpd = HTTPServer(("0.0.0.0", port), OneShot)
    except OSError as exc:
        sys.exit(f"❌ port {port} par server nahi chala: {exc}\n"
                 f"   doosra port try karein: --port 9123")

    print()
    print("=" * 66)
    print(" 🔗 TEMPORARY DOWNLOAD LINK")
    print("=" * 66)
    print(f" File  : {name}  ({human(os.path.getsize(path))})")
    print()
    print(f"   {url}")
    print()
    print(f" • Ek baar poori download hote hi link apne aap BAND ho jayega")
    print(f" • Warna {minutes} minute baad band ho jayega")
    print(" • Link me random secret hai, guess nahi ho sakta")
    print()
    print(" Laptop par: ye link browser me paste karein, ya ->")
    print(f"   curl -O \"{url}\"")
    print()
    print(" Port band hai to pehle khol lein:")
    print(f"   sudo ufw allow {port}/tcp        # baad me: sudo ufw delete allow {port}/tcp")
    print()
    print(" ⚠️  Ye plain HTTP hai aur file me patient data hai. Download hote hi")
    print("     ye window band kar dein (Ctrl+C). Public wifi par gpg -c karke bhejein.")
    print()
    print(" Intezaar kar raha hoon... (Ctrl+C se band karein)")
    print()

    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()

    deadline = time.time() + minutes * 60
    try:
        while not OneShot.done.is_set():
            if time.time() > deadline:
                print(f"   ⏰ {minutes} minute ho gaye - link band kar raha hoon")
                break
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n   🛑 aapne band kiya")
    httpd.shutdown()
    print("   link ab dead hai.\n")


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(add_help=True)
    ap.add_argument("--file")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--port", type=int, default=8899)
    ap.add_argument("--minutes", type=int, default=15)
    args = ap.parse_args()

    dumps = find_dumps()

    if args.list:
        if not dumps:
            sys.exit(f"❌ {OUT_DIR} me koi backup nahi mila.\n"
                     f"   pehle chalayein: python3 server_backup.py")
        print(f"\n {OUT_DIR}\n")
        for i, p in enumerate(dumps):
            tag = "  <-- latest" if i == 0 else ""
            when = time.strftime("%d %b %Y %H:%M", time.localtime(os.path.getmtime(p)))
            print(f"   {human(os.path.getsize(p)):>10}   {when}   {os.path.basename(p)}{tag}")
        print()
        return

    if args.file:
        path = os.path.abspath(args.file)
        if not os.path.isfile(path):
            sys.exit(f"❌ file nahi mili: {path}")
    else:
        if not dumps:
            sys.exit(f"❌ {OUT_DIR} me koi backup nahi mila.\n"
                     f"   pehle chalayein: python3 server_backup.py")
        path = dumps[0]

    if args.serve:
        serve(path, args.port, args.minutes)
    else:
        show_info(path)


if __name__ == "__main__":
    main()
