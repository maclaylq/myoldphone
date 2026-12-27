"""在已有安卓构建的工作区执行，仅导出 Windows 打包所需文件。"""
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

DESK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(DESK))
from webfiles import PANEL, UP, WWW, inputs

OUT = DESK/"out"


def stage():
    target = OUT/"windows-source.zip"
    with ZipFile(target,"w",compression=ZIP_DEFLATED,compresslevel=3) as bundle:
        for name in ("host.py","sources.py","motion.py","webfiles.py","desktop.py"):
            bundle.write(DESK/name, name)
        for path in (DESK/"windows").iterdir():
            if path.is_file() and path.suffix in {".py",".ps1",".csproj",".cs",".xaml",".html",".iss",".txt"}:
                bundle.write(path, "windows/"+path.name)
        for _, path in inputs():
            if path.is_relative_to(PANEL):
                bundle.write(path, "panel/"+path.relative_to(PANEL).as_posix())
            else:
                bundle.write(path, "www/"+path.relative_to(WWW).as_posix())
        bundle.write(UP/"LICENSE","notices/PhoneBox-LICENSE.txt")
        bundle.write(UP/"agent/PhoneBox.Agent/THIRD-PARTY-NOTICES.txt","notices/THIRD-PARTY-NOTICES.txt")
        bundle.write(OUT/"desk.apk","desk.apk")
    print(target)


if __name__=="__main__":
    stage()
