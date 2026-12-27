"""工作屏的 Windows 数据进程，只与启动它的桌面程序共用标准输入输出。"""
import contextlib
import ctypes
from ctypes import wintypes as w
from ipaddress import IPv4Address, IPv4Network
import os
import socket
import sys
import threading
import time

import psutil
from desktop import BrowserServer
from host import Feed, Server, USB, access_key, prepare
from motion import LOCKED
from wireless import Wireless, WirelessHandler
from sources import Claude, Usage

USER = ctypes.WinDLL("user32")
KERNEL = ctypes.WinDLL("kernel32")
USER.OpenInputDesktop.restype = w.HANDLE
USER.CloseDesktop.argtypes = [w.HANDLE]
USER.GetUserObjectInformationW.argtypes = [w.HANDLE,w.INT,w.LPVOID,w.DWORD,ctypes.POINTER(w.DWORD)]
KERNEL.WTSGetActiveConsoleSessionId.restype = w.DWORD
SESSION = w.DWORD()
KERNEL.ProcessIdToSessionId(os.getpid(),ctypes.byref(SESSION))


def address():
    # 只选择已连接的局域网，优先无线和有线物理接口，避开虚拟网卡。
    nets = [IPv4Network(n) for n in ("192.168.0.0/16","172.16.0.0/12","10.0.0.0/8")]
    stats = psutil.net_if_stats()
    choices = []
    for name, entries in psutil.net_if_addrs().items():
        if name not in stats or not stats[name].isup:
            continue
        label = name.lower()
        if any(k in label for k in ("virtual","vpn","vethernet","vmware","tailscale","loopback","tun","meta","wsl","蓝牙")):
            continue
        rank = 0 if label.startswith(("wi-fi","wlan","无线")) else 1 if label.startswith(("ethernet","以太网")) else 2
        for item in entries:
            if item.family == socket.AF_INET and any(IPv4Address(item.address) in n for n in nets):
                choices.append((rank, item.address, item.netmask or '255.255.255.0'))
    return min(choices)[1:] if choices else (None,None)


def locked():
    if SESSION.value != KERNEL.WTSGetActiveConsoleSessionId():
        return True
    desktop = USER.OpenInputDesktop(0, False, 1)  # DESKTOP_READOBJECTS
    if not desktop:
        return True
    try:
        name, needed = ctypes.create_unicode_buffer(128), w.DWORD()
        ok = USER.GetUserObjectInformationW(desktop, 2, name, ctypes.sizeof(name), ctypes.byref(needed))
        return not ok or name.value.lower() != "default"
    finally:
        USER.CloseDesktop(desktop)


class LastInput(ctypes.Structure):
    _fields_ = [("size",w.UINT), ("stamp",w.DWORD)]


class WindowsSources:
    locked = staticmethod(locked)

    def __init__(self):
        self.usage = Usage()
        self.claude = Claude(is_running=psutil.pid_exists)

    def snapshot(self):
        if locked():
            return {"locked":True}
        now = time.time()
        data = {"locked":False,"host":"Windows","badges":{},"events":None}
        for name, source in (("usage",self.usage), ("claude",self.claude)):
            try:
                data[name] = source.sample(now)
            except Exception as exc:
                print(name, "暂不可用", type(exc).__name__)
        return {"locked":True} if locked() else data

    def frames(self):
        # 只取最近活动时间和鼠标方向。静止时的输入触发普通拍击，不读取任何键值。
        last = LastInput(ctypes.sizeof(LastInput),0)
        cursor = w.POINT()
        previous = point = stamp = None
        deadline = check = 0
        while True:
            now = time.monotonic()
            if now >= check:
                if locked():
                    yield LOCKED,0,0
                    return
                check = now+.20
            if not USER.GetCursorPos(ctypes.byref(cursor)) or not USER.GetLastInputInfo(ctypes.byref(last)):
                yield LOCKED,0,0
                return
            x, y = (cursor.x-point[0], cursor.y-point[1]) if point else (0,0)
            tap = stamp is not None and stamp!=last.stamp and not x and not y
            point, stamp = (cursor.x,cursor.y), last.stamp
            threshold = max(abs(x),abs(y))*.4
            pose = (1<<44 if tap else 0, int(x>threshold)-int(x<-threshold), int(y>threshold)-int(y<-threshold))
            if pose!=previous or now>=deadline:
                previous, deadline = pose, now+.8
                yield pose
            time.sleep(.018)


def desktop_pet(feed, enabled):
    while True:
        enabled.wait()
        with contextlib.closing(feed.poses.watch()) as frames:
            for pose in frames:
                if not enabled.is_set():
                    break
                print(f"pose {pose[0]} {pose[1]} {pose[2]}")
                if pose[0]==LOCKED:
                    time.sleep(1)
                    break


def run():
    sys.stdout.reconfigure(encoding="utf-8",line_buffering=True)
    prepare(address()[0])
    feed = Feed(WindowsSources(),access_key())
    if not feed.panel.latest():
        raise RuntimeError("面板文件缺失，请重新安装")
    with contextlib.ExitStack() as stack:
        listeners = stack.enter_context(contextlib.ExitStack())
        current = None
        feed.wireless = None

        def refresh():
            nonlocal current
            target = address()
            if target == current:
                return
            listeners.close()
            feed.wireless = None
            feed.last_phone, feed.last_route = 0, None
            lan, mask = target
            if lan:
                try:
                    prepare(lan)
                    feed.lan = lan
                    server = listeners.enter_context(Server(lan,feed,handler=WirelessHandler))
                    feed.wireless = Wireless(feed,IPv4Network((lan,mask),strict=False))
                    listeners.callback(feed.wireless.close)
                    server.start()
                    listeners.callback(server.shutdown)
                except OSError as error:
                    listeners.close()
                    print("unavailable",getattr(error,"winerror",None))
                    current = None
                    return
            current = target
            print("ready",lan or "等待局域网")
        refresh()
        try:
            browser = stack.enter_context(BrowserServer(feed,USB))
            browser.start()
            stack.callback(browser.shutdown)
            print("local_browser")
        except OSError:
            print("本机网页端口已占用")
        pet = threading.Event()
        threading.Thread(target=desktop_pet,args=(feed,pet),daemon=True).start()
        for line in sys.stdin:
            action = line.strip()
            if action=="show":
                pet.set()
            elif action=="hide":
                pet.clear()
            elif action=="forget" and feed.wireless:
                feed.wireless.forget()
            elif action.startswith(("allow ","deny ")) and feed.wireless:
                feed.wireless.decide(action.split(" ",1)[1], action.startswith("allow "))
            elif action=="status":
                refresh()
                if feed.wireless:
                    active = feed.last_phone and time.monotonic()-feed.last_phone < 16
                    print("route",feed.last_route if active else "offline")
            elif action=="exit":
                break


if __name__=="__main__":
    try:
        run()
    except Exception as error:
        print("fatal",type(error).__name__,getattr(error,"winerror",None) or "")
        raise SystemExit(1)
