"""本机只读信息源。仅显示终端发起请求时采集。"""
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from pathlib import Path
import json
import os
import secrets
import ssl
import struct
import threading
import time
import motion
from webfiles import Publisher

HERE = Path(__file__).resolve().parent
PRIVATE = HERE / ".private"
PORT = 18765
USB = "127.0.0.1"


def prepare(lan=None):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    pem, keyfile = PRIVATE/"cert.pem", PRIVATE/"key.pem"
    if lan and (not ip_address(lan).is_private or ip_address(lan).is_unspecified or ip_address(lan).is_loopback):
        raise ValueError("仅可选择本机局域网地址")
    ips = {ip_address(USB)}
    if lan:
        ips.add(ip_address(lan))
    now = datetime.now(timezone.utc)
    if pem.exists() and keyfile.exists():
        cert = x509.load_pem_x509_certificate(pem.read_bytes())
        names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        if ips.issubset(names.get_values_for_type(x509.IPAddress)) and cert.not_valid_after_utc > now + timedelta(days=1):
            return
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "PhoneBox Desk")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip) for ip in ips]),False)
            .add_extension(x509.BasicConstraints(ca=False,path_length=None),True)
            .sign(key,hashes.SHA256()))
    keyfile.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption()))
    keyfile.chmod(0o600)
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def access_key():
    file = PRIVATE/"access"
    if not file.exists():
        with file.open("x") as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(secrets.token_urlsafe(32))
    token = file.read_text().strip()
    if len(token)<40:
        raise ValueError("配对文件异常")
    return token


class Feed:
    def __init__(self, sources, token, lan=None):
        self.sources, self.token, self.lan = sources, token, lan
        self.lock = threading.Lock()
        self.viewers = threading.BoundedSemaphore(2)
        self.panel = Publisher()
        self.nonce, self.deadline = "", 0
        self.last, self.data = 0, None
        self.requests = {"usb":0, "wifi":0}
        self.last_route = None

    def arm(self):
        with self.lock:
            self.nonce, self.deadline = secrets.token_urlsafe(24), time.monotonic()+90
            return self.nonce

    def authorized(self, header):
        return header.isascii() and secrets.compare_digest(header, "Bearer "+self.token)

    def read(self, route, path, header):
        with self.lock:
            now = time.monotonic()
            if not header.isascii():
                return None
            if route == "usb" and path == "/pair" and self.nonce and now < self.deadline:
                if secrets.compare_digest(header, "Bearer "+self.nonce):
                    self.nonce = ""
                    return {"token":self.token, "lan":self.lan or ""}
            if path != "/snapshot" or not self.authorized(header):
                return None
            if self.data is None or now-self.last >= 2:
                self.data, self.last = self.sources.snapshot(), now
            self.requests[route] += 1
            if route != self.last_route:
                self.last_route = route
                print("工作屏已连接，当前使用 " + ("Wi-Fi" if route == "wifi" else "USB"), flush=True)
            return dict(self.data,route=route)


class Handler(BaseHTTPRequestHandler):
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def stream_motion(self, header):
        feed = self.server.feed
        if not feed.authorized(header) or not feed.data or feed.data.get("locked"):
            self.send_error(403)
            return
        if not feed.viewers.acquire(blocking=False):
            self.send_error(503)
            return
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            for mask, x, y in motion.frames(feed.sources):
                # 即使手机没有正常关闭连接，快照停止后也要停采。
                if time.monotonic() - feed.last > 16:
                    break
                if mask == motion.LOCKED:
                    with feed.lock:
                        feed.data, feed.last = {"locked":True}, time.monotonic()
                self.wfile.write(struct.pack(">qbb", mask, x, y))
        except OSError:
            pass  # 翻页或退到后台。
        finally:
            feed.viewers.release()

    def do_GET(self):
        header = self.headers.get("Authorization","")
        if self.path == "/motion":
            return self.stream_motion(header)
        feed = self.server.feed
        if self.path.startswith("/panel/"):
            if not feed.authorized(header):
                return self.send_error(403)
            try:
                mime, body = feed.panel.fetch(self.path)
            except (OSError, ValueError):
                return self.send_error(409)
            return self.reply(mime, body)
        data = feed.read(self.server.route,self.path,header)
        if data is None:
            self.send_error(403)
            return
        version = feed.panel.latest() if self.path == "/snapshot" and not data.get("locked") else None
        body = json.dumps(data, separators=(",",":"),allow_nan=False).encode()
        self.reply("application/json", body, version)

    def reply(self, mime, body, version=None):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        if version:
            self.send_header("X-Desk-Panel", version)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        if mime == "application/zip":
            self.connection.settimeout(15)
        try:
            self.wfile.write(body)
        except OSError:
            pass  # 手机切网或退出，后续请求可继续使用已校验文件。


class Server(ThreadingHTTPServer):
    def __init__(self, ip, feed, port=PORT):
        self.route = "usb" if ip == USB else "wifi"
        self.feed = feed
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_2
        self.tls.load_cert_chain(PRIVATE/"cert.pem",PRIVATE/"key.pem")
        super().__init__((ip,port),Handler)

    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(2)
        return self.tls.wrap_socket(conn,server_side=True), addr

    def start(self):
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval":1},daemon=True).start()
