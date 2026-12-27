"""只读本机摘要。桌宠的即时动作独立传输，不进入快照。"""
import json
import os
import re
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import unquote


def quota_windows(payload, now):
    limits = payload.get("rate_limits") or {}
    if limits.get("limit_id") != "codex":
        return None
    windows = {}
    for key in ("primary", "secondary"):
        w = limits.get(key) or {}
        minutes, used, end = (w.get(k) for k in ("window_minutes", "used_percent", "resets_at"))
        if minutes not in (300, 10080) or type(used) not in (float, int) or not 0 <= used <= 100:
            continue
        if type(end) not in (int, float) or not 0 < end <= now + minutes * 60 + 300:
            continue
        windows[str(int(minutes))] = {"left": int(f"{100 - used:.0f}"), "reset": int(end * 1000)}
    return windows or None


class Usage:
    """与 compact_status.py 同一口径，增量读取时同步提取额度，避免重复扫描。"""
    def __init__(self, root=None):
        self.root = Path(root or os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        self.files = {}
        self.cache = {}
        self.last = 0

    def sample(self, now):
        if self.cache and 0 <= now - self.last < 15:
            return self.cache
        cutoff = now - 86400
        files, latest, completed = {}, (0, {}), 0
        readable = (self.root / "sessions").is_dir()
        for folder in ("sessions", "archived_sessions"):
            for path in (self.root / folder).rglob("*.jsonl"):
                try:
                    st = path.stat()
                    key = (st.st_dev, st.st_ino)
                    if path.is_symlink() or key in files or st.st_mtime < cutoff:
                        continue
                    offset, prev, events, quota, done = self.files.get(key, (0, 0, [], (0, {}), 0))
                    if st.st_size < offset:
                        offset, prev, events, quota, done = 0, 0, [], (0, {}), 0
                    events = [(ts,n) for ts,n in events if ts >= cutoff]
                    if st.st_size > offset:
                        with path.open("rb") as stream:
                            stream.seek(offset)
                            for line in stream:
                                if not line.endswith(b"\n"):
                                    break
                                offset += len(line)
                                if b'"token_count"' not in line and b'"task_complete"' not in line:
                                    continue
                                try:
                                    row = json.loads(line)
                                    p = row["payload"]
                                    ts = datetime.fromisoformat(row["timestamp"].replace("Z","+00:00")).timestamp()
                                    if p["type"] == "task_complete" and p.get("error") is None and ts <= now:
                                        done = max(done, ts)
                                    if p["type"] != "token_count":
                                        continue
                                    if quota[0] <= ts <= now:
                                        windows = quota_windows(p, now)
                                        if windows:
                                            quota = ts, windows
                                    info = p["info"]
                                    total = int(info["total_token_usage"]["total_tokens"])
                                    n = int(info["last_token_usage"]["total_tokens"])
                                    if total != prev and ts >= cutoff:
                                        events.append((ts,n))
                                    prev = total
                                except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
                                    continue
                    files[key] = offset, prev, events, quota, done
                    if quota[0] > latest[0]:
                        latest = quota
                    completed = max(completed, done)
                except OSError:
                    readable = False
        self.files = files
        count = sum(n for _,_,ev,_,_ in files.values() for ts,n in ev if ts <= now)
        self.last = now
        self.cache = dict(tokens=count if readable else None, sampled=int(now*1000),
                          windows=latest[1], observed=int(latest[0]*1000), completed=int(completed*1000))
        return self.cache


def badge(label):
    if label is None or not str(label).strip():
        return ""
    raw = str(label).strip()
    if re.fullmatch(r"[0-9]{1,8}\+?", raw):
        n = int(raw.rstrip("+"))
        return ("99+" if n > 99 else raw) if n else ""
    return "•"


class Dock:
    names = {"WeChat.app":"wx", "Microsoft Teams.app":"teams", "Microsoft Teams classic.app":"teams"}

    def __init__(self):
        import ApplicationServices as ax
        from AppKit import NSRunningApplication
        self.ax, self.app = ax, NSRunningApplication
        self.items = {}
        self.next_scan = 0

    def attr(self, item, key):
        return self.ax.AXUIElementCopyAttributeValue(item, "AX"+key, None)

    def sample(self, now):
        if not self.ax.AXIsProcessTrusted():
            return {}
        if now >= self.next_scan:
            self.items.clear()
            self.next_scan = now + 60
            docks = self.app.runningApplicationsWithBundleIdentifier_("com.apple.dock")
            if not docks:
                return {}
            root = self.ax.AXUIElementCreateApplication(docks[0].processIdentifier())
            self.ax.AXUIElementSetMessagingTimeout(root, 0.25)
            for group in self.attr(root, "Children")[1] or []:
                if self.attr(group, "Role")[1] != "AXList":
                    continue
                for item in self.attr(group, "Children")[1] or []:
                    path = unquote(str(self.attr(item,"URL")[1])).rstrip("/").split("/")[-1]
                    if path in self.names:
                        self.items[self.names[path]] = item
        values = {}
        for name, item in self.items.items():
            err, value = self.attr(item,"StatusLabel")
            if err in (0, self.ax.kAXErrorNoValue):
                values[name] = badge(value)
            else:
                self.next_scan = 0
        return values


class Claude:
    """只在本机跟踪状态迁移，不发送目录、提示、会话标识或进程号。"""
    def __init__(self, folder=None, is_running=None):
        self.folder = folder or Path.home()/".claude/sessions"
        self.is_running = is_running
        self.previous = {}
        self.done = 0

    def sample(self, now):
        active = {}
        for file in self.folder.glob("*.json"):
            try:
                if file.is_symlink() or file.stat().st_size > 65536:
                    continue
                row = json.loads(file.read_bytes())
                pid = row.get("pid")
                if type(pid) is not int or pid <= 0:
                    continue
                if self.is_running:
                    if not self.is_running(pid):
                        continue
                elif os.name == "posix":
                    os.kill(pid, 0)
                else:
                    continue
                status = row.get("status")
                key = (pid, row.get("sessionId"))
                if status == "idle" and self.previous.get(key) in ("busy","shell"):
                    self.done = int(now*1000)
                active[key] = status
            except (OSError, ValueError, TypeError, AttributeError, OverflowError):
                continue
        self.previous = active
        return {"waiting":sum(v=="waiting" for v in active.values()), "completed":self.done}


class Calendar:
    def __init__(self, title):
        self.title, self.store = title, None
        self.next_scan, self.result = 0, None

    def sample(self, now):
        if not self.title or now < self.next_scan:
            return self.result
        import EventKit as ek
        from Foundation import NSDate
        self.next_scan, self.result = now + 120, None
        # 不请求权限。仅在已有完整读取权限且能唯一定位日历时查询。
        if ek.EKEventStore.authorizationStatusForEntityType_(ek.EKEntityTypeEvent) != ek.EKAuthorizationStatusAuthorized:
            return None
        if self.store is None:
            self.store = ek.EKEventStore.alloc().init()
        calendars = [c for c in self.store.calendarsForEntityType_(ek.EKEntityTypeEvent) if c.title()==self.title]
        if len(calendars) != 1:
            return None
        today = datetime.fromtimestamp(now).replace(hour=0,minute=0,second=0,microsecond=0)
        date = NSDate.dateWithTimeIntervalSince1970_
        query = self.store.predicateForEventsWithStartDate_endDate_calendars_(
            date(today.timestamp()),date((today+timedelta(days=8)).timestamp()),calendars)
        rows = []
        for item in self.store.eventsMatchingPredicate_(query):
            if item.status() == ek.EKEventStatusCanceled:
                continue
            rows.append(dict(start=round(item.startDate().timeIntervalSince1970()*1000),
                             end=round(item.endDate().timeIntervalSince1970()*1000),
                             title=str(item.title() or "重要安排")[:42], allDay=bool(item.isAllDay())))
        self.result = sorted(rows,key=lambda row:row["start"])[:80]
        return self.result


class Sources:
    def __init__(self, calendar=None):
        from Quartz import CGSessionCopyCurrentDictionary
        from objc import autorelease_pool
        self.lock_state = CGSessionCopyCurrentDictionary
        self.pool = autorelease_pool
        self.usage, self.dock, self.calendar, self.claude = Usage(), Dock(), Calendar(calendar), Claude()

    def locked(self):
        state = self.lock_state()
        return not state or state.get("CGSSessionScreenIsLocked") or not state.get("kCGSessionOnConsoleKey", True)

    def snapshot(self):
        with self.pool():
            now = time.time()
            if self.locked():
                return {"locked": True}
            data = {"locked": False}
            for name, source in (("usage",self.usage), ("badges",self.dock),
                                 ("events",self.calendar), ("claude",self.claude)):
                try:
                    data[name] = source.sample(now)
                except Exception as error:
                    print(f"{name} 暂不可用，{type(error).__name__}", flush=True)
            return data
