"""唯一有线设备的覆盖安装及一次性配对。"""
import base64
import os
import ssl
import subprocess
from host import PORT, PRIVATE

APP = "local.malin.phonebox.desk"


def adb(*params, executable="adb", **args):
    return subprocess.run([str(executable), "-d", *params], text=True, encoding="utf-8",
                          errors="replace", check=True, capture_output=True, timeout=120,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                          **args).stdout.strip()


def install(apk, executable="adb"):
    def device(*args):
        return adb(*args, executable=executable)
    if device("get-state") != "device":
        raise RuntimeError("请只连接一台安卓设备，并允许 USB 调试")
    if int(device("shell","getprop","ro.build.version.sdk")) < 26:
        raise RuntimeError("工作屏需要安卓 8 或以上")
    port = f"tcp:{PORT}"
    existing = [x.split()[-2:] for x in device("reverse","--list").splitlines() if x.strip()]
    if any(x[0]==port and x[1]!=port for x in existing):
        raise RuntimeError("设备端口正在使用，未替换")
    if "Success" not in device("install","-r",str(apk)):
        raise RuntimeError("安装未完成，请检查设备")
    if [port,port] not in existing:
        device("reverse","--no-rebind",port,port)


def setup_command(feed):
    cert = ssl.PEM_cert_to_DER_cert((PRIVATE/"cert.pem").read_text(encoding="ascii"))
    public = base64.b64encode(cert).decode("ascii")
    return f"am start -n {APP}/.Pair --es setup {feed.arm()} --es cert {public}\n"


def start_pairing(feed, executable="adb"):
    # 一次性口令和公钥证书只送入设备的标准输入，不放在电脑命令行。
    result = adb("shell", "sh", input=setup_command(feed), executable=executable)
    if "Error" in result or "Exception" in result:
        raise RuntimeError("未能启动安卓配对，请确认设备已解锁")
