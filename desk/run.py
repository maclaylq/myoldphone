"""前台运行的个人工作屏。默认仅本机监听，按需部署和启用无线。"""
import argparse
import contextlib
import hashlib
import os
import signal
import subprocess
import time
from build import APK, OUT, build
from desktop import BrowserServer
from host import Feed, PORT, PRIVATE, Server, USB, access_key, prepare
from sources import Sources

APP = 'local.malin.phonebox.desk'


def adb(*params, **args):
    return subprocess.run(['adb','-d',*params], text=True,check=True, capture_output=True,
                           timeout=120, **args).stdout.strip()


def install():
    model = adb("shell","getprop","ro.product.model")
    print("已连接",model,flush=True)
    if int(adb("shell","getprop","ro.build.version.sdk")) < 26:
        raise RuntimeError("测试版需要 Android 8 或以上")
    port = f"tcp:{PORT}"
    existing = [x.split()[-2:] for x in adb('reverse','--list').splitlines() if x.strip()]
    if any(x[0]==port and x[1]!=port for x in existing):
        raise RuntimeError("设备端口正在使用，未替换")
    # 不卸载、不改权限。已有同名包必须由当前测试签名签署才能更新。
    if 'Success' not in adb('install','-r',str(APK)):
        raise RuntimeError("安装未完成，请检查设备")
    if [port,port] not in existing:
        adb('reverse','--no-rebind',port,port)


def start_app(feed):
    setup = feed.arm()
    command = f"am start -n {APP}/.Desk --es setup {setup}\n"
    adb("shell","sh",input=command)
    for _ in range(25):
        time.sleep(1)
        if any(feed.requests.values()):
            print("已收到工作屏请求",feed.requests,flush=True)
            return
    print("尚未收到请求，请检查手机是否允许本次安装并已打开工作屏",flush=True)


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument('--install',action='store_true',help='重新打包并通过数据线安装到唯一一台 USB 手机')
    parser.add_argument('--wifi',action='store_true',help='同时允许通过 en0 局域网连接')
    parser.add_argument('--calendar',metavar='名称',help='仅读取已授权的同名日历')
    parser.add_argument('--build',action='store_true',help='仅打包')
    args = parser.parse_args()
    os.umask(0o077)
    lan = subprocess.check_output(['ipconfig','getifaddr','en0'],text=True).strip() if args.wifi else None
    if args.install:
        adb('get-state')
    if not (args.install or args.build) and not (PRIVATE/'cert.pem').exists():
        parser.error("需要先使用 --install 配对")
    if args.install or args.build:
        prepare(lan)
        build()
        (OUT/'certificate.sha256').write_text(hashlib.sha256((PRIVATE/'cert.pem').read_bytes()).hexdigest())
        if args.build:
            return
    elif lan:
        import ipaddress
        from cryptography import x509
        cert = x509.load_pem_x509_certificate((PRIVATE/'cert.pem').read_bytes())
        names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        if ipaddress.ip_address(lan) not in names.get_values_for_type(x509.IPAddress):
            parser.error("本机地址已改变或未启用无线，请连接手机并用 --install --wifi 重新配对")
    sources = Sources()
    feed = Feed(sources,access_key(),lan)
    with contextlib.ExitStack() as stack:
        servers = [stack.enter_context(Server(ip,feed)) for ip in [USB,lan] if ip]
        if args.install:
            install()
        for server in servers:
            server.start()
            stack.callback(server.shutdown)
        for ip in [USB,lan] if lan else [USB]:
            try:
                browser = stack.enter_context(BrowserServer(feed,ip))
            except (OSError, ValueError, subprocess.CalledProcessError) as exc:
                print("网页入口未启动，手机服务继续运行",ip,exc,flush=True)
                continue
            browser.start()
            stack.callback(browser.shutdown)
        print(f"前台工作屏已启动，进程 {os.getpid()}，"+("无线和 USB" if lan else "仅 USB")+"，按 Ctrl+C 退出",flush=True)
        if args.install:
            start_app(feed)
        try:
            signal.pause()
        finally:
            print("读取次数",feed.requests,flush=True)


if __name__=='__main__':
    try:
        run()
    except KeyboardInterrupt:
        pass
    except subprocess.CalledProcessError as exc:
        raise SystemExit((exc.stderr or exc.stdout or "工具调用失败").strip())
