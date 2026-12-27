"""使用已有 Android 工具打包个人测试版，不执行上游安装器。"""
import json
import os
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path
from host import HERE, PRIVATE, prepare

UP = HERE.parent/"phonebox"
OUT = HERE/"out"
APK = OUT/"desk.apk"
ANDROID = HERE/"android"
SDK = Path(os.environ.get("ANDROID_HOME") or Path.home()/"Library/Android/sdk")
TOOLS = SDK/"build-tools/35.0.0"
JAR = SDK/"platforms/android-35/android.jar"


def assets(folder):
    source = UP/"android/app/src/main/assets/www"
    target = folder/"panel"
    shutil.copytree(source, target)
    for name in ("desk.js","feed.js","desk.css","instrument.js","wallpaper.js","photos.js",
                 "pet.js","pilot.js","legion.js","fluent.js","pet.css"):
        shutil.copyfile(HERE/"panel"/name,target/name)
    shutil.copytree(HERE/"panel/media",target/"desk-media")
    shutil.copyfile(UP/"LICENSE",folder/"PhoneBox-LICENSE.txt")
    shutil.copyfile(UP/"agent/PhoneBox.Agent/THIRD-PARTY-NOTICES.txt",folder/"THIRD-PARTY-NOTICES.txt")
    layout = json.loads((HERE/"panel/layout.json").read_text())
    script = '<script type="module" src="main.js"></script>'
    index = target/"index.html"
    s = index.read_text()
    if s.count(script)!=1:
        raise RuntimeError("上游面板入口变更，需先复核")
    (target/"layout.js").write_text("window.deskLayout="+json.dumps(layout)+";\n")
    index.write_text(s.replace(script, '<link rel="stylesheet" href="desk.css">\n'
            '<link rel="stylesheet" href="pet.css">\n'
            '<script src="layout.js"></script>\n<script type="module" src="desk.js"></script>\n'+script))


def build():
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="workscreen-") as tmp:
        base = Path(tmp)
        def run(*args, **kw):
            subprocess.run([str(arg) for arg in args],cwd=base,check=True,**kw)
        assets(base/"assets")
        for part in ("raw","xml","drawable"):
            (base/"res"/part).mkdir(parents=True)
        shutil.copyfile(PRIVATE/"cert.pem",base/"res/raw/desk.pem")
        shutil.copyfile(ANDROID/"network.xml",base/"res/xml/network.xml")
        shutil.copyfile(ANDROID/"icon.xml",base/"res/drawable/icon.xml")
        run(TOOLS/"aapt","package","-f","-M",ANDROID/"AndroidManifest.xml","-S","res","-A","assets",
            "-I",JAR,"-F","unsigned.apk")
        run("javac","--release","8","-encoding","UTF-8","-classpath",JAR,"-d",".",ANDROID/"Desk.java")
        run(TOOLS/"d8","--lib",JAR,"--min-api","26","--output",".",*base.rglob("*.class"))
        run(TOOLS/"aapt","add","unsigned.apk","classes.dex")
        run(TOOLS/"zipalign","-f","4","unsigned.apk","aligned.apk")
        store, password = PRIVATE/"android.p12",PRIVATE/"password"
        if not store.exists():
            password.write_text(secrets.token_hex(24))
            password.chmod(0o600)
            run("keytool","-genkeypair","-storetype","PKCS12","-keystore",store,"-storepass:file",password,
                "-alias","desk","-keyalg","RSA","-keysize",2048,"-validity",3650,"-dname","CN=Desk Local")
            store.chmod(0o600)
        run(TOOLS/"apksigner","sign","--ks",store,"--ks-pass","file:"+str(password),
            "--v4-signing-enabled","false","--out",APK,"aligned.apk")
        run(TOOLS/"apksigner","verify",APK)
        print("签名校验通过", APK,flush=True)


if __name__ == "__main__":
    prepare()
    build()
