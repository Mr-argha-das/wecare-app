#!/usr/bin/env python3
"""
download_backup.py  --  backup file ko laptop par laane ka helper.

Ye script SERVER par chalti hai.

  python3 download_backup.py              # latest backup ki info + scp command
  python3 download_backup.py --list       # saare backups
  python3 download_backup.py --diag       # link kyun nahi khul raha - jaanch
  python3 download_backup.py --serve      # browser se download ka temporary link
  python3 download_backup.py --tunnel     # firewall band hai? SSH tunnel tareeka

Options:
  --file PATH      kisi khaas file ke liye (default: sabse nayi)
  --port N         default 8899
  --minutes N      link kitni der zinda rahe, default 15
  --host-ip IP     link me ye IP use karo (auto-detect galat ho to)
  --no-lookup      public IP dhoondhne ke liye internet call mat karo
"""

import argparse
import hashlib
import http.client
import ipaddress
import os
import re
import secrets
import shutil
import socket
import subprocess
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


# --------------------------------------------------------------------------
# chhote helpers
# --------------------------------------------------------------------------
def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.2f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024.0


def run(cmd, timeout=6):
    """Command chalao, (ok, output) wapas do. Fail ho to crash mat karo."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode == 0, (p.stdout or "") + (p.stderr or "")
    except Exception as exc:
        return False, str(exc)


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


def whoami():
    try:
        import getpass
        return getpass.getuser()
    except Exception:
        return "USER"


def is_public(ip):
    try:
        a = ipaddress.ip_address(ip)
        return not (a.is_private or a.is_loopback or a.is_link_local
                    or a.is_multicast or a.is_reserved)
    except Exception:
        return False


def iface_ips():
    """Machine ke saare IPv4 addresses."""
    ips = []
    ok, out = run(["ip", "-4", "-o", "addr", "show"])
    if ok:
        for m in re.finditer(r"inet\s+(\d+\.\d+\.\d+\.\d+)", out):
            ips.append(m.group(1))
    if not ips:
        ok, out = run(["hostname", "-I"])
        if ok:
            ips = out.split()
    return [i for i in ips if not i.startswith("127.")]


def routed_ip():
    """Bahar jaane wale interface ka IP (internet ki zarurat nahi)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return None


def public_ip(lookup=True):
    """Server ka asli internet-facing IP."""
    for ip in iface_ips():                      # pehle interface par dekho
        if is_public(ip):
            return ip, "interface"
    if not lookup:
        return None, None
    import urllib.request
    for url in ("https://api.ipify.org", "https://ifconfig.me/ip",
                "https://icanhazip.com"):
        try:
            with urllib.request.urlopen(url, timeout=4) as r:
                ip = r.read().decode().strip()
                if is_public(ip):
                    return ip, url.split("/")[2]
        except Exception:
            continue
    return None, None


def port_free(port):
    try:
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", port))
        s.close()
        return True
    except OSError:
        return False


def who_has_port(port):
    ok, out = run(["ss", "-ltnp"])
    if not ok:
        return None
    for line in out.splitlines():
        if f":{port} " in line:
            return line.strip()
    return None


def firewall_report(port):
    """(lines, blocked_guess) - ufw / firewalld / iptables ki haalat."""
    lines, blocked = [], False

    if shutil.which("ufw"):
        ok, out = run(["ufw", "status"])
        if not ok or "permission" in out.lower() or "root" in out.lower():
            lines.append("  ufw       : status dekhne ke liye sudo chahiye")
            lines.append(f"              chalayein: sudo ufw status")
        elif "inactive" in out.lower():
            lines.append("  ufw       : inactive (ye block nahi kar raha)")
        else:
            allowed = str(port) in out
            lines.append(f"  ufw       : ACTIVE, port {port} "
                         f"{'ALLOW mila ✅' if allowed else 'ki entry NAHI mili ❌'}")
            blocked = blocked or not allowed
    else:
        lines.append("  ufw       : installed nahi")

    if shutil.which("firewall-cmd"):
        ok, out = run(["firewall-cmd", "--state"])
        if ok and "running" in out:
            ok2, out2 = run(["firewall-cmd", "--list-ports"])
            allowed = ok2 and f"{port}/tcp" in out2
            lines.append(f"  firewalld : RUNNING, port {port} "
                         f"{'khula ✅' if allowed else 'band ❌'}")
            blocked = blocked or not allowed

    ok, out = run(["iptables", "-S"])
    if ok and re.search(r"-P INPUT DROP|-j DROP", out):
        lines.append("  iptables  : DROP rules mile - ye bhi block kar sakta hai")

    return lines, blocked


# --------------------------------------------------------------------------
# info mode
# --------------------------------------------------------------------------
def show_info(path):
    size = os.path.getsize(path)
    user = whoami()
    pub, _ = public_ip()
    ip = pub or routed_ip() or "SERVER_IP"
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
    print(" ⚠️  Is file me patient data hai. Email/WhatsApp par mat bhejein.")
    print("     Kahin bhar bhejna ho to pehle encrypt karein:")
    print(f"       gpg -c {path}")
    print()


# --------------------------------------------------------------------------
# diag mode  --  "link open hi nahi ho raha" ka jawab
# --------------------------------------------------------------------------
def diagnose(port, lookup=True):
    print()
    print("=" * 66)
    print(" 🩺 JAANCH — link kyun nahi khul raha")
    print("=" * 66)
    print()

    # 1. backup file hai ya nahi
    dumps = find_dumps()
    print(" 1. Backup file")
    if dumps:
        print(f"    ✅ {len(dumps)} file mili, latest: {os.path.basename(dumps[0])}")
    else:
        print(f"    ❌ {OUT_DIR} me koi backup nahi hai!")
        print("       Isi wajah se script turant band ho jaati hai.")
        print("       Pehle chalayein: python3 server_backup.py")
        print()
        return
    print()

    # 2. IP addresses
    print(" 2. Server ka IP")
    all_ips = iface_ips()
    r_ip = routed_ip()
    for i in all_ips:
        tag = "PUBLIC ✅" if is_public(i) else "private (internet se nahi khulega) ⚠️"
        star = "  <- default route" if i == r_ip else ""
        print(f"    {i:<18} {tag}{star}")
    pub, src = public_ip(lookup=lookup)
    if pub and not any(is_public(i) for i in all_ips):
        print(f"    {pub:<18} PUBLIC ✅  (NAT ke peeche, {src} se pata chala)")
        print("    ⚠️  Machine par private IP hai par bahar public IP dikhta hai.")
        print("        Browser me PUBLIC wala IP daalein, private wala kabhi nahi.")
    elif not pub:
        print("    ⚠️  Public IP pata nahi chala. Apne hosting panel")
        print("        (Hostinger/AWS/DigitalOcean) me jo IP likha hai wahi use karein.")
    print()

    # 3. port khaali hai ya nahi
    print(f" 3. Port {port}")
    if port_free(port):
        print(f"    ✅ khaali hai, script bind kar sakti hai")
    else:
        holder = who_has_port(port) or "(koi process pehle se baitha hai)"
        print(f"    ❌ pehle se use me hai -> {holder}")
        print(f"       doosra port lein: python3 download_backup.py --serve --port 9123")
    print()

    # 4. firewall
    print(" 4. Firewall (server ke andar ka)")
    lines, blocked = firewall_report(port)
    for l in lines:
        print(l)
    if blocked:
        print()
        print(f"    👉 kholein : sudo ufw allow {port}/tcp")
        print(f"       baad me : sudo ufw delete allow {port}/tcp")
    print()

    # 5. cloud firewall - ye script check nahi kar sakti
    print(" 5. Hosting ka firewall (SABSE COMMON WAJAH)")
    print("    Ye script check NAHI kar sakti. Server ke andar port khula ho")
    print("    phir bhi hosting company bahar se block karti hai:")
    print("      • AWS            -> EC2 > Security Groups > Inbound rules")
    print("      • DigitalOcean   -> Networking > Firewalls")
    print("      • Hostinger VPS  -> panel me Firewall section")
    print("      • Oracle Cloud   -> VCN > Security Lists > Ingress")
    print(f"    Wahan TCP {port} ko allow karna padega.")
    print()

    # 6. hamesha kaam karne wala raasta
    print(" 6. Kuch bhi na chale to — ye 100% kaam karega")
    print("    Firewall se ladne ki zarurat hi nahi, sirf SSH (port 22) chahiye:")
    print("      python3 download_backup.py --tunnel")
    print("    Ya seedha scp:")
    print("      python3 download_backup.py")
    print()


# --------------------------------------------------------------------------
# tunnel mode
# --------------------------------------------------------------------------
def show_tunnel(path, port):
    user = whoami()
    pub, _ = public_ip()
    ip = pub or routed_ip() or "SERVER_IP"
    name = os.path.basename(path)

    print()
    print("=" * 66)
    print(" 🔐 SSH TUNNEL — firewall band ho tab bhi chalega")
    print("=" * 66)
    print()
    print(" Isme koi naya port kholna nahi padta. Sirf SSH (22) chahiye,")
    print(" jo aapke paas already chal raha hai.")
    print()
    print(" STEP 1 — server par (isi terminal me):")
    print(f"     python3 download_backup.py --serve --port {port}")
    print()
    print(" STEP 2 — laptop par NAYA terminal kholein aur ye chalayein:")
    print(f"     ssh -N -L {port}:127.0.0.1:{port} {user}@{ip}")
    print("     (kuch print nahi hoga, bas chalta rahega - yahi sahi hai)")
    print()
    print(" STEP 3 — laptop ke browser me server wala link kholein, par")
    print(f"     usme IP ki jagah 127.0.0.1 likhein:")
    print(f"     http://127.0.0.1:{port}/<token>/{name}")
    print()
    print(" Download hote hi dono terminal Ctrl+C se band kar dein.")
    print()
    print(" Itna karne ke bajaye seedha ye bhi ho sakta hai 😊 :")
    print(f"     scp {user}@{ip}:{path} .")
    print()


# --------------------------------------------------------------------------
# serve mode -- ek baar ka temporary link
# --------------------------------------------------------------------------
class OneShot(BaseHTTPRequestHandler):
    file_path = None
    token = None
    done = threading.Event()
    hits = 0

    def log_message(self, fmt, *args):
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
        OneShot.hits += 1
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Length", str(os.path.getsize(OneShot.file_path)))
        self.end_headers()

    def do_GET(self):
        if not self._ok_path():
            return self._deny()
        OneShot.hits += 1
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


def self_test(port, token, name):
    """Andar se hi ek HEAD maar kar dekho server sach me chal raha hai."""
    try:
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        c.request("HEAD", f"/{token}/{name}")
        code = c.getresponse().status
        c.close()
        OneShot.hits = 0           # self-test ko count mat karo
        return code == 200
    except Exception:
        return False


def serve(path, port, minutes, forced_ip=None, lookup=True):
    token = secrets.token_urlsafe(16)
    OneShot.file_path = path
    OneShot.token = token
    OneShot.done.clear()
    OneShot.hits = 0

    name = os.path.basename(path)
    user = whoami()

    if not port_free(port):
        holder = who_has_port(port) or "(koi process pehle se baitha hai)"
        sys.exit(f"❌ port {port} pehle se use me hai -> {holder}\n"
                 f"   doosra port lein: --port 9123")

    try:
        httpd = HTTPServer(("0.0.0.0", port), OneShot)
    except OSError as exc:
        sys.exit(f"❌ port {port} par server nahi chala: {exc}\n"
                 f"   doosra port try karein: --port 9123")

    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    time.sleep(0.3)

    local_ok = self_test(port, token, name)

    if forced_ip:
        ip, how = forced_ip, "aapne diya"
    else:
        pub, src = public_ip(lookup=lookup)
        if pub:
            ip, how = pub, f"public, {src}"
        else:
            ip, how = (routed_ip() or "SERVER_IP"), "private ⚠️"

    url = f"http://{ip}:{port}/{token}/{name}"

    print()
    print("=" * 66)
    print(" 🔗 TEMPORARY DOWNLOAD LINK")
    print("=" * 66)
    print(f" File  : {name}  ({human(os.path.getsize(path))})")
    print()
    print(f"   {url}")
    print()
    print(f" IP    : {ip}  ({how})")
    print(f" Server: {'✅ andar se chal raha hai (self-test 200 OK)' if local_ok else '❌ andar se bhi nahi chala - script ki problem'}")
    print()

    if not forced_ip and not is_public(ip):
        print(" ⚠️  Ye PRIVATE IP hai — internet se ye link kabhi nahi khulega.")
        print("     Apne hosting panel wala PUBLIC IP use karein:")
        print(f"       python3 download_backup.py --serve --host-ip <PUBLIC_IP>")
        print()

    if local_ok:
        print(" ℹ️  Server theek chal raha hai. Ab bhi link na khule to problem")
        print("     NETWORK/FIREWALL ki hai, script ki nahi. Ye karein:")
        print(f"       sudo ufw allow {port}/tcp          # server ka firewall")
        print("       + hosting panel (AWS Security Group / DigitalOcean /")
        print(f"         Hostinger Firewall) me bhi TCP {port} allow karein")
        print()
        print(" 🔐 Firewall nahi khol sakte? SSH tunnel — 100% chalega.")
        print("     Laptop par NAYA terminal kholein:")
        print(f"       ssh -N -L {port}:127.0.0.1:{port} {user}@{ip}")
        print("     Phir laptop ke browser me:")
        print(f"       http://127.0.0.1:{port}/{token}/{name}")
        print()

    print(" • Poori file download hote hi link apne aap BAND")
    print(f" • Warna {minutes} minute baad band (--minutes 30 se badhayein)")
    print(" • Link me random secret hai, guess nahi ho sakta")
    print()
    print(" Test karne ke liye isi server par doosra terminal:")
    print(f"   curl -I \"http://127.0.0.1:{port}/{token}/{name}\"")
    print()
    print(" ⚠️  Plain HTTP hai aur file me patient data hai - kaam hote hi Ctrl+C.")
    print()
    print(" Intezaar kar raha hoon... (Ctrl+C se band karein)")
    print()

    deadline = time.time() + minutes * 60
    warned = False
    try:
        while not OneShot.done.is_set():
            left = deadline - time.time()
            if left <= 0:
                print(f"   ⏰ {minutes} minute ho gaye - link band kar raha hoon")
                if OneShot.hits == 0:
                    print("   ⚠️  Is dauraan ek bhi request nahi aayi matlab traffic")
                    print("       server tak pahunch hi nahi raha => FIREWALL.")
                    print("       Chalayein: python3 download_backup.py --diag")
                break
            if not warned and left < minutes * 60 - 60 and OneShot.hits == 0:
                print("   ⏳ 1 minute me koi request nahi aayi. Agar aapne link")
                print("      kholne ki koshish ki hai to wo server tak nahi pahunch")
                print("      rahi - firewall ya galat IP. --diag chalayein.")
                warned = True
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
    ap.add_argument("--diag", action="store_true")
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--tunnel", action="store_true")
    ap.add_argument("--port", type=int, default=8899)
    ap.add_argument("--minutes", type=int, default=15)
    ap.add_argument("--host-ip", dest="host_ip")
    ap.add_argument("--no-lookup", action="store_true")
    args = ap.parse_args()

    lookup = not args.no_lookup
    dumps = find_dumps()

    if args.diag:
        diagnose(args.port, lookup=lookup)
        return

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

    if args.tunnel:
        show_tunnel(path, args.port)
    elif args.serve:
        serve(path, args.port, args.minutes, forced_ip=args.host_ip, lookup=lookup)
    else:
        show_info(path)


if __name__ == "__main__":
    main()
