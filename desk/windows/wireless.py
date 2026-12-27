"""只响应本应用的局域网发现消息。配对请求和授权结果始终走加密连接。"""
import base64
import hashlib
import json
import re
import secrets
import socket
import ssl
import threading
import time
from ipaddress import ip_address

from host import Handler, PRIVATE

DISCOVERY = 18767


class Wireless:
    def __init__(self, feed, network):
        self.feed, self.network = feed, network
        self.guard = threading.Lock()
        self.request = None
        self.next_request = 0
        self.done = threading.Event()
        self.cert = base64.b64encode(ssl.PEM_cert_to_DER_cert(
            (PRIVATE/"cert.pem").read_text(encoding="ascii"))).decode("ascii")
        self.name = socket.gethostname()[:40]
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.settimeout(1)
        self.sock.bind(("",DISCOVERY))
        threading.Thread(target=self.discover,daemon=True).start()

    def close(self):
        self.done.set()
        self.sock.close()

    def discover(self):
        # 只接收同一网段、固定格式的查询，回复目标为请求者的临时端口。
        recent = {}
        while not self.done.is_set():
            try:
                data, peer = self.sock.recvfrom(128)
                if (peer[1]<1024 or ip_address(peer[0]) not in self.network or
                        not re.fullmatch(rb"PhoneBoxDesk/1 [0-9a-f]{32}",data)):
                    continue
                now = time.monotonic()
                if now-recent.get(peer[0],-1)<.7:
                    continue
                recent = {p:t for p,t in recent.items() if now-t<2}
                recent[peer[0]]=now
                body = dict(query=data.decode("ascii"),name=self.name,cert=self.cert)
                self.sock.sendto(json.dumps(body,separators=(",",":")).encode(),peer)
            except OSError:
                if not self.done.is_set():
                    self.done.wait(.1)

    def begin(self, peer, model):
        with self.guard:
            now = time.monotonic()
            if now<self.next_request or (self.request and now<self.request["until"]):
                return {"state":"busy"}
            ticket = secrets.token_urlsafe(32)
            ref = secrets.token_hex(8)
            # 两端分别从本次请求与实际使用的证书计算核对码，不在发现消息中传输。
            code = hashlib.sha256((self.cert+ticket).encode("ascii")).hexdigest()[:8].upper()
            self.request = dict(ticket=ticket,ref=ref,peer=peer,until=now+60,state="waiting")
            self.next_request = now+5
            model = re.sub(r"[^a-zA-Z0-9 ._-]", "", model[:40]).strip() or "Android"
            print(f"wifi_request {ref} {code} {peer} {model}")
            return {"state":"waiting","ticket":ticket}

    def decide(self, ref, allow):
        with self.guard:
            item = self.request
            if not item or ref!=item["ref"] or item["state"]!="waiting":
                return
            if allow and time.monotonic()<item["until"] and not self.feed.sources.locked():
                item["state"]="approved"
            else:
                self.request=None

    def result(self, peer, auth):
        with self.guard:
            item = self.request
            if (not item or peer!=item["peer"] or not auth.isascii() or
                    not secrets.compare_digest(auth,"Bearer "+item["ticket"]) or
                    time.monotonic()>=item["until"]):
                return {"state":"denied"}
            if item["state"]=="waiting":
                return {"state":"waiting"}
            self.request=None
            print("已确认安卓设备无线配对")
            return {"state":"paired","token":self.feed.token}

    def forget(self):
        with self.guard, self.feed.lock:
            self.request = None
            token = secrets.token_urlsafe(32)
            temp = PRIVATE/"access.new"
            temp.write_text(token,encoding="ascii")
            temp.replace(PRIVATE/"access")
            self.feed.token = token
            self.feed.last_phone = 0
            self.feed.last_route = None
            self.feed.nonce = ""
            print("已解除安卓设备配对")


class WirelessHandler(Handler):
    def do_POST(self):
        wireless = self.server.feed.wireless
        peer = self.client_address[0]
        if (self.server.route!="wifi" or ip_address(peer) not in wireless.network or
                self.headers.get("X-Desk-Protocol")!="1" or self.headers.get("Origin") or
                self.headers.get("Transfer-Encoding") or self.headers.get("Content-Length","0")!="0"):
            return self.send_error(403)
        if wireless.feed.sources.locked():
            result = {"state":"locked"}
        elif self.path=="/link/request":
            result = wireless.begin(peer,self.headers.get("X-Desk-Model",""))
        elif self.path=="/link/result":
            result = wireless.result(peer,self.headers.get("Authorization",""))
        else:
            return self.send_error(404)
        self.reply("application/json",json.dumps(result).encode())
