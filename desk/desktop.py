"""本机和同一局域网共用的只读工作屏。"""
from http.server import BaseHTTPRequestHandler
from host import LocalHTTPServer
from ipaddress import ip_address, ip_network
import json
import subprocess
import threading

PORT = 18766
LOCAL = "127.0.0.1"
TYPES = {"js":"text/javascript", "css":"text/css", "html":"text/html", "json":"application/json",
         "webmanifest":"application/manifest+json", "ttf":"font/ttf", "svg":"image/svg+xml",
         "png":"image/png", "jpg":"image/jpeg", "webp":"image/webp", "txt":"text/plain", "md":"text/plain"}


class BrowserHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    timeout = 10

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Host") not in self.server.hosts:
            return self.send_error(403)
        feed = self.server.feed
        path = self.path.partition("?")[0]
        if path in ("/snapshot", "/motion"):
            if (self.headers.get("X-PhoneBox-Panel") != "1" or
                    self.headers.get("Sec-Fetch-Site","same-origin") != "same-origin"):
                return self.send_error(403)
            peer = self.client_address[0]
            if path == "/motion":
                return feed.stream_motion(self, browser=peer)
            data = feed.browser_snapshot(peer)
            version = None if data.get("locked") else feed.panel.latest()
            return self.reply("application/json",json.dumps(data,allow_nan=False).encode(),version=version)

        # 静态资源只能匹配面板发布清单，不能访问项目目录或手机配对接口。
        name = "index.html" if path=="/" else path[1:]
        if name=="favicon.ico":
            name = "icon-192.png"
        version = feed.panel.latest() if name=="index.html" else None
        item = feed.panel.resource(name)
        if not item:
            return self.send_error(404)
        mime = TYPES.get(name.rsplit(".",1)[-1],"application/octet-stream")
        etag = None if version else '"'+item.digest+'"'
        if etag and self.headers.get("If-None-Match")==etag:
            self.send_response(304)
            self.send_header("ETag",etag)
            self.end_headers()
            return
        try:
            body = item.read()
        except (OSError, ValueError):
            return self.send_error(503)
        if version:
            boot = f'<script>window.deskBrowser="{version}";window.Android={{}};</script>'
            body = body.replace(b"<title>PhoneBox</title>", ("<title>工作屏</title>"+boot).encode(), 1)
        self.reply(mime,body,etag)

    def reply(self, mime, body, etag=None, version=None):
        self.send_response(200)
        self.send_header("Content-Type",mime+("; charset=utf-8" if mime.startswith("text/") else ""))
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","private, no-cache" if etag else "no-store")
        self.send_header("Cross-Origin-Resource-Policy","same-origin")
        self.send_header("Content-Security-Policy","frame-ancestors 'none'; base-uri 'none'; object-src 'none'; connect-src 'self' blob:")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        if etag:
            self.send_header("ETag",etag)
        if version:
            self.send_header("X-Desk-Panel",version)
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            self.close_connection = True


class BrowserServer(LocalHTTPServer):
    request_queue_size = 32

    def __init__(self, feed, address):
        self.feed = feed
        self.hosts = {f"{address}:{PORT}"}
        if address == LOCAL:
            self.hosts.add(f"localhost:{PORT}")
            self.network = ip_network("127.0.0.0/8")
        else:
            mask = subprocess.check_output(["ipconfig","getoption","en0","subnet_mask"],text=True).strip()
            self.network = ip_network((address,mask),strict=False)
            if not self.network.is_private:
                raise ValueError("工作屏仅可使用局域网地址")
        self.url = f"http://{address}:{PORT}/"
        super().__init__((address,PORT),BrowserHandler)

    def verify_request(self, request, client_address):
        return ip_address(client_address[0]) in self.network

    def start(self):
        threading.Thread(target=self.serve_forever,daemon=True).start()
        self.feed.browser_url = self.url
        print("工作屏网页", self.url, flush=True)
