"""从固定的面板目录发布只读资源，预览也使用同一份入口和布局。"""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from stat import S_ISREG
from threading import Lock
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile
import json
import os
import re
import sys
import time

HERE = Path(__file__).resolve().parent
UP = HERE.parent/"phonebox"
WWW = HERE/"www" if getattr(sys, "frozen", False) else UP/"android/app/src/main/assets/www"
PANEL = HERE/"panel"
STATIC = {".html", ".js", ".css", ".json", ".webmanifest", ".ttf", ".png", ".txt"}
MEDIA = {".jpg", ".png", ".webp", ".svg", ".ttf", ".txt", ".md"}
ENTRY = '<script type="module" src="main.js"></script>'
INJECT = ('<link rel="stylesheet" href="desk.css">\n'
          '<link rel="stylesheet" href="pet.css">\n'
          '<script src="layout.js"></script>\n<script type="module" src="desk.js"></script>\n')


def tree(root, suffixes, prefix="", recursive=False):
    # 只索引公开资源，排除符号链接、隐藏文件以及编辑器临时文件。
    if root.is_symlink():
        raise ValueError("面板资源目录不可用")
    with os.scandir(root) as entries:
        for item in entries:
            if not re.fullmatch(r"[\w-]+[\w.-]*", item.name, re.ASCII):
                continue
            path = Path(item.path)
            if recursive and item.is_dir(follow_symlinks=False):
                yield from tree(path, suffixes, prefix+item.name+"/", True)
            elif path.suffix in suffixes and item.is_file(follow_symlinks=False):
                yield prefix+item.name, path


def local_inputs():
    yield from tree(PANEL, {".js", ".css"})
    yield from tree(PANEL/"media", MEDIA, "desk-media/")
    yield "layout.js", PANEL/"layout.json"


def inputs():
    yield from tree(WWW, STATIC, recursive=True)
    yield from local_inputs()


def content(name, path):
    if name == "layout.js":
        layout = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(layout, dict) or not layout.get("pages") or not isinstance(layout["pages"], list):
            raise ValueError("布局缺少页面")
        return ("window.deskLayout=" + json.dumps(layout, allow_nan=False) + ";\n").encode()
    if name == "index.html":
        page = path.read_text(encoding="utf-8")
        if page.count(ENTRY) != 1:
            raise ValueError("上游面板入口变更，需先复核")
        return page.replace(ENTRY, INJECT + ENTRY).encode()
    return path.read_bytes()


@dataclass(frozen=True)
class Resource:
    name: str
    path: Path
    stamp: tuple
    digest: str
    size: int

    def read(self):
        data = content(self.name, self.path)
        if sha256(data).hexdigest() != self.digest:
            raise ValueError("面板文件正在更新")
        return data


class Publisher:
    def __init__(self):
        self.lock = Lock()
        self.upstream = None
        self.files = {}
        self.version = None
        self.checked = -2

    def latest(self):
        with self.lock:
            now = time.monotonic()
            if now - self.checked >= 2:
                self.checked = now
                try:
                    self._refresh()
                except (OSError, ValueError) as exc:
                    print("面板资源暂不可用，保留原版本", type(exc).__name__, flush=True)
            return self.version

    def _refresh(self):
        # 上游版本固定，进程内只索引一次。日常只检查 desk/panel 下的文件。
        files = dict(self.upstream or {})
        sources = inputs() if self.upstream is None else local_inputs()
        for name, path in sources:
            stat = path.stat(follow_symlinks=False)
            if not S_ISREG(stat.st_mode) or name in files or stat.st_size > 16*1024*1024:
                raise ValueError("面板资源不合法")
            stamp = (stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size)
            item = self.files.get(name)
            if item is None or item.stamp != stamp:
                data = content(name, path)
                if not data or len(data) > 16*1024*1024:
                    raise ValueError("面板资源大小异常")
                item = Resource(name, path, stamp, sha256(data).hexdigest(), len(data))
            files[name] = item
        if files == self.files:
            return
        files = dict(sorted(files.items()))
        if not {"index.html", "main.js", "layout.js", "feed.js", "desk.js", "desk.css",
                "pet.css", "desk-media/CREDITS.md"} <= files.keys():
            raise ValueError("面板缺少必要文件")
        if len(files) > 1024 or sum(f.size for f in files.values()) > 64*1024*1024:
            raise ValueError("面板超过手机缓存上限")
        manifest = json.dumps([[f.name, f.digest, f.size] for f in files.values()],
                              separators=(",", ":")).encode()
        if len(manifest) > 256*1024:
            raise ValueError("面板清单过大")
        version = sha256(manifest).hexdigest()
        if version != self.version:
            print("面板已发布", version[:12], len(files), "个文件", flush=True)
        self.files, self.manifest, self.version = files, manifest, version
        if self.upstream is None:
            self.upstream = {name: f for name, f in files.items() if f.path.is_relative_to(WWW)}

    def fetch(self, path):
        # 请求只包含清单版本和行号，不能指定本机路径。
        match = re.fullmatch(r"/panel/([0-9a-f]{64})/(manifest|[0-9,]{1,4096})", path)
        if not match:
            raise ValueError("无效请求")
        version, part = match.groups()
        with self.lock:
            if version != self.version:
                raise ValueError("面板已更新")
            if part == "manifest":
                return "application/json", self.manifest
            files = list(self.files.values())
        indexes = [int(i) for i in part.split(",")]
        if indexes != sorted(set(indexes)) or indexes[-1] >= len(files):
            raise ValueError("无效清单行号")
        out = BytesIO()
        with ZipFile(out, "w") as archive:
            for i in indexes:
                item = files[i]
                method = ZIP_STORED if item.path.suffix in {".jpg", ".png", ".webp"} else ZIP_DEFLATED
                archive.writestr(item.digest, item.read(), compress_type=method, compresslevel=3)
        body = out.getvalue()
        print("发送面板", version[:12], len(indexes), "个文件", len(body), "字节", flush=True)
        return "application/zip", body

    def resource(self, name):
        with self.lock:
            return self.files.get(name)
