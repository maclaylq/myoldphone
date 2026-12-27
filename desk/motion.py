"""仅在工作屏显示桌宠时采样。手机和浏览器共享当前画面，不保存动作历史。"""
import ctypes
import threading
import time


# 位序与 pilot.js 的实体键帽一致。未映射的键只触发一次普通拍击。
CAPS = (
    18, 19, 20, 21, 23, 22, 26, 28, 25, 29,  # 1234567890
    12, 13, 14, 15, 17, 16, 32, 34, 31, 35,  # QWERTYUIOP
    0, 1, 2, 3, 5, 4, 38, 40, 37,            # ASDFGHJKL
    6, 7, 8, 9, 11, 45, 46,                  # ZXCVBNM
    49, 36, 51, 48, 123, 125, 126, 124,      # 空格、回车、退格、制表、左下上右
)
LOCKED, SECURE = -1, -2


class Poses:
    def __init__(self, sources):
        self.frames = getattr(sources, "frames", lambda: frames(sources))
        self.changed = threading.Condition()
        self.viewers = self.revision = 0
        self.worker = self.latest = None

    def _publish(self):
        worker = threading.current_thread()
        try:
            for pose in self.frames():
                with self.changed:
                    if self.worker is not worker:
                        return
                    self.latest = pose
                    self.revision += 1
                    self.changed.notify_all()
        finally:
            with self.changed:
                if self.worker is worker:
                    self.worker = None
                    self.changed.notify_all()

    def watch(self):
        with self.changed:
            self.viewers += 1
            if self.worker is None:
                self.latest = None
                self.worker = threading.Thread(target=self._publish,daemon=True)
                self.worker.start()
            seen = self.revision if self.latest is None else -1
        try:
            while True:
                with self.changed:
                    self.changed.wait_for(lambda: self.revision!=seen or self.worker is None)
                    if self.revision == seen or self.latest is None:
                        return
                    seen, pose = self.revision, self.latest
                # 慢设备直接跟上最新姿势，不积压帧，也不阻塞其他设备。
                yield pose
                if pose[0] == LOCKED:
                    return
        finally:
            with self.changed:
                self.viewers -= 1
                if not self.viewers:
                    self.worker = self.latest = None


def frames(sources):
    import Quartz as q
    from AppKit import NSEvent

    secure = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Frameworks/HIToolbox.framework/HIToolbox").IsSecureEventInputEnabled
    secure.argtypes, secure.restype = (), ctypes.c_bool
    session = q.kCGEventSourceStateCombinedSessionState
    counters = cursor = previous = None
    deadline = held = next_mouse = active_until = 0
    dx = dy = 0
    while True:
        now = time.monotonic()
        with sources.pool():
            if secure():
                pose = (SECURE, 0, 0)
                counters = cursor = None
                next_mouse = 0
            else:
                # 只在按下、松开或心跳时更新键帽。没有文本转换、事件队列或落盘。
                counts = (q.CGEventSourceCounterForEventType(session, q.kCGEventKeyDown),
                          q.CGEventSourceCounterForEventType(session, q.kCGEventKeyUp))
                tap = 0
                if counts != counters or now >= deadline:
                    if counters and counts != counters:
                        active_until = now + .45
                    mask = sum(1 << i for i, key in enumerate(CAPS) if q.CGEventSourceKeyState(session, key))
                    if counters and counts[0] != counters[0] and not (mask & ~held):
                        tap = 1 << len(CAPS)
                    held, counters = mask, counts
                if now >= next_mouse:
                    point = NSEvent.mouseLocation()
                    x, y = (point.x - cursor.x, cursor.y - point.y) if cursor else (0, 0)
                    cursor, next_mouse = point, now + .016
                    # 鼠标保持原采样频率，只发送八方向。
                    threshold = max(abs(x), abs(y)) * .4
                    dx = int(x > threshold) - int(x < -threshold)
                    dy = int(y > threshold) - int(y < -threshold)
                pose = (held | tap, dx, dy)
            if pose != previous or now >= deadline:
                if sources.locked():
                    yield LOCKED, 0, 0
                    return
                if secure():
                    pose = (SECURE, 0, 0)
                    counters = cursor = None
                    next_mouse = 0
                previous, deadline = pose, now + .8
                yield pose
        # 连打时加快检测，不额外发送未变化的姿势。
        time.sleep(.15 if pose[0] == SECURE else .004 if now < active_until else .008)
