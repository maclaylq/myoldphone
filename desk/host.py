"""本机只读信息源。仅显示终端发起请求时采集。"""
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import ip_address
from pathlib import Path
from socketserver import TCPServer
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
PRIVATE = (Path(os.environ["LOCALAPPDATA"]) / "PhoneBoxDesk" / ".private"
           if os.name == "nt" else HERE / ".private")
PORT = 18765
USB = "127.0.0.1"


def prepare(lan=None):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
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
    # 无线主机更换网络地址后，重新签发带新地址的证书并保留已配对的公钥身份。
    if os.name=="nt" and keyfile.exists():
        key = serialization.load_pem_private_key(keyfile.read_bytes(),password=None)
    else:
        key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "PhoneBox Desk")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=365))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip) for ip in ips]),False)
            .add_extension(x509.BasicConstraints(ca=False,path_length=None),True)
            .sign(key,hashes.SHA256()))
    if os.name!="nt" or not keyfile.exists():
        keyfile.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption()))
        keyfile.chmod(0o600)
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def access_key():
    file = PRIVATE/"access"
    if not file.exists():
        with file.open("x") as f:
            if os.name != "nt":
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
        self.poses = motion.Poses(sources)
        self.panel = Publisher()
        self.nonce, self.deadline = "", 0
        self.last, self.data = 0, None
        self.last_phone = 0
        self.browser_url = None
        self.browsers = {}
        self.requests = {"usb":0, "wifi":0}
        self.last_route = None

    def arm(self):
        with self.lock:
            self.nonce, self.deadline = secrets.token_urlsafe(24), time.monotonic()+90
            return self.nonce

    def authorized(self, header):
        return header.isascii() and secrets.compare_digest(header, "Bearer "+self.token)

    def _snapshot(self, now):
        if self.data is None or now-self.last >= 2:
            self.data, self.last = self.sources.snapshot(), now
        return self.data

    def browser_snapshot(self, peer):
        with self.lock:
            now = time.monotonic()
            data = self._snapshot(now)
            self.browsers = {p:t for p,t in self.browsers.items() if now-t < 16}
            if peer not in self.browsers:
                print("浏览器已连接工作屏",peer,flush=True)
            self.browsers[peer] = now
            return data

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
            data = self._snapshot(now)
            self.last_phone = now
            self.requests[route] += 1
            if route != self.last_route:
                self.last_route = route
                print("工作屏已连接，当前使用 " + ("Wi-Fi" if route == "wifi" else "USB"), flush=True)
            return dict(data,route=route)

    def stream_motion(self, handler, *, browser=None):
        # 各端独立检查最近一次快照，其他设备在线不能替本端延长采集时间。
        def fresh():
            last = self.browsers.get(browser,0) if browser else self.last_phone
            return last and time.monotonic()-last < 16

        if not fresh() or not self.data or self.data.get("locked"):
            return handler.send_error(403)
        try:
            handler.send_response(200)
            handler.send_header("Content-Type", "application/octet-stream")
            handler.send_header("Cache-Control", "no-store")
            handler.send_header("Cross-Origin-Resource-Policy", "same-origin")
            handler.send_header("X-Content-Type-Options", "nosniff")
            handler.send_header("Connection", "close")
            if browser:
                handler.send_header("Transfer-Encoding", "chunked")
            handler.end_headers()
            with closing(self.poses.watch()) as poses:
                for i,(mask,x,y) in enumerate(poses):
                    if not fresh():
                        break
                    if mask == motion.LOCKED:
                        with self.lock:
                            self.data, self.last = {"locked":True}, time.monotonic()
                    frame = struct.pack(">qbb",mask,x,y)
                    handler.wfile.write(b"a\r\n"+frame+b"\r\n" if browser else frame)
                    if not i and browser:
                        print("网页桌宠已连接",browser,flush=True)
            if browser:
                handler.wfile.write(b"0\r\n\r\n")
        except OSError:
            pass  # 翻页或退到后台。


class Handler(BaseHTTPRequestHandler):
    disable_nagle_algorithm = True

    def log_message(self, *args):
        pass

    def stream_motion(self, header):
        if not self.server.feed.authorized(header):
            self.send_error(403)
            return
        self.server.feed.stream_motion(self)

    def do_GET(self):
        header = self.headers.get("Authorization","")
        if self.path == "/motion":
            return self.stream_motion(header)
        feed = self.server.feed
        if self.path == "/" and feed.browser_url and "text/html" in self.headers.get("Accept",""):
            self.send_response(302)
            self.send_header("Location",feed.browser_url)
            self.send_header("Cache-Control","no-store")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Length","0")
            self.end_headers()
            return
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


class LocalHTTPServer(ThreadingHTTPServer):
    # 全部监听地址均为数字地址，无需等待反向域名解析。
    def server_bind(self):
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class Server(LocalHTTPServer):
    def __init__(self, ip, feed, port=PORT, handler=Handler):
        self.route = "usb" if ip == USB else "wifi"
        self.feed = feed
        self.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.tls.minimum_version = ssl.TLSVersion.TLSv1_2
        self.tls.load_cert_chain(PRIVATE/"cert.pem",PRIVATE/"key.pem")
        super().__init__((ip,port),handler)

    def get_request(self):
        conn, addr = super().get_request()
        conn.settimeout(2)
        return self.tls.wrap_socket(conn,server_side=True), addr

    def start(self):
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval":1},daemon=True).start()
