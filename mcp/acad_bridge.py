"""Cầu nối tới AutoCAD đang mở: tìm cửa sổ, dò hộp thoại, gửi job LISP qua WM_COPYDATA."""

import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import threading
import time
import uuid
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

PROTOCOL_VERSION = 1  # phải khớp cc:*protocol* trong lisp/connector.lsp
REPO = Path(__file__).resolve().parent.parent
LISP_DIR = REPO / "lisp"
JOBS_DIR = Path(os.environ.get("CC_JOBS_DIR") or Path(os.environ["LOCALAPPDATA"]) / "autocad-connector" / "jobs")
AUTOCAD_EXES = ("acadlt.exe", "acad.exe")
MAX_RESULT_CHARS = 20_000
STALE_JOB_SECONDS = 3600
WM_COPYDATA = 0x004A
SMTO_ABORTIFHUNG = 0x0002
SEND_TIMEOUT_MS = 5000
_lock = threading.Lock()  # một job một lúc: LISP của AutoCAD không chạy lồng

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
GW_OWNER = 4
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class AcadError(ToolError):  # ToolError: SDK chuyển nguyên văn lỗi cho Claude
    def __init__(self, code: str, message: str, dwgname: str | None = None):
        super().__init__(f"{code}: {message}" + (f" [bản vẽ: {dwgname}]" if dwgname else ""))
        self.code, self.dwgname = code, dwgname


def _text(hwnd, fn) -> str:
    buf = ctypes.create_unicode_buffer(512)
    fn(hwnd, buf, 512)
    return buf.value


def _exe(pid: int) -> str:
    h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not h:
        return ""
    try:
        buf, n = ctypes.create_unicode_buffer(1024), wt.DWORD(1024)
        return buf.value if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        kernel32.CloseHandle(h)


def _enum(keep) -> list[dict]:
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            item = keep(hwnd)
            if item:
                found.append(item)
        return True

    user32.EnumWindows(cb, 0)
    return found


def top_windows() -> list[dict]:
    """Mọi cửa sổ top-level đang hiện, không có owner."""
    def keep(hwnd):
        if user32.GetWindow(hwnd, GW_OWNER):
            return None
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return {"hwnd": hwnd, "pid": pid.value, "exe": _exe(pid.value), "title": _text(hwnd, user32.GetWindowTextW)}
    return _enum(keep)


def owned_windows(hwnd: int) -> list[dict]:
    """Cửa sổ đang hiện có owner là hwnd (hộp thoại, palette)."""
    def keep(h):
        if user32.GetWindow(h, GW_OWNER) != hwnd:
            return None
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        return {"hwnd": h, "title": _text(h, user32.GetWindowTextW), "cls": _text(h, user32.GetClassNameW),
                "exe": _exe(pid.value)}
    return _enum(keep)


def is_enabled(hwnd: int) -> bool:
    return bool(user32.IsWindowEnabled(hwnd))


def is_minimized(hwnd: int) -> bool:
    return bool(user32.IsIconic(hwnd))


def busy_dialog(hwnd: int) -> str | None:
    """Tiêu đề hộp thoại đang chặn cửa sổ chính, None nếu rảnh.
    Hộp thoại modal vô hiệu cửa sổ chính (đo M4); palette có owner nhưng không chặn."""
    if is_enabled(hwnd):
        return None
    owned = owned_windows(hwnd)
    titles = [w["title"] for w in owned if w["title"]]
    if titles:
        return titles[0]
    # vd. hộp thoại trial của AdskLicensingAgent.exe: không tiêu đề, tiến trình khác, owner là AutoCAD
    others = [Path(w.get("exe", "")).name for w in owned if Path(w.get("exe", "")).name.lower() not in AUTOCAD_EXES]
    return f"(cửa sổ không tên của {others[0]})" if others else "(hộp thoại không tên)"


def list_instances() -> list[dict]:
    found = []
    for w in top_windows():
        if Path(w["exe"]).name.lower() in AUTOCAD_EXES:
            found.append({**w, "busy": busy_dialog(w["hwnd"]), "minimized": is_minimized(w["hwnd"])})
    return found


def describe(inst: dict) -> str:
    return f"pid {inst['pid']}: {inst['title']}"


def pick(instances: list[dict], pid: int | None) -> dict:
    if not instances:
        raise AcadError("NO_INSTANCE", "Chưa mở AutoCAD (không thấy cửa sổ acadlt.exe / acad.exe)")
    listing = "\n".join(describe(i) for i in instances)
    if pid is None:
        if len(instances) == 1:
            return instances[0]
        raise AcadError("PICK_PID", f"Đang mở nhiều AutoCAD, truyền pid:\n{listing}")
    chosen = next((i for i in instances if i["pid"] == pid), None)
    if chosen is None:
        raise AcadError("PICK_PID", f"Không có AutoCAD pid {pid}. Đang mở:\n{listing}")
    return chosen


def _lisp_str(s: str) -> str:
    s = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    return f'"{s}"'


def lisp_literal(value) -> str:
    """JSON → literal dữ liệu LISP (gọi chỗ dùng tự thêm dấu ')."""
    if value is True:
        return "T"
    if value is None or value is False or value == {} or value == []:
        return "nil"
    if isinstance(value, str):
        return _lisp_str(value)
    if isinstance(value, int) and -2**31 <= value <= 2**31 - 1:
        return str(value)  # số nguyên AutoLISP là 32 bit
    if isinstance(value, (int, float)):
        return repr(float(value))
    if isinstance(value, dict):
        def pair(k, v):  # ("k" . (a b)) viết gọn thành ("k" a b), LISP đọc ra cùng cấu trúc
            return f"({_lisp_str(str(k))} {lisp_literal(v)[1:-1]})" if isinstance(v, list) and v else f"({_lisp_str(str(k))} . {lisp_literal(v)})"
        return "(" + " ".join(pair(k, v) for k, v in value.items()) + ")"
    if isinstance(value, list):
        return "(" + " ".join(lisp_literal(v) for v in value) + ")"
    raise TypeError(f"không chuyển được {type(value).__name__} sang LISP")


def _slash(p) -> str:
    return str(p).replace("\\", "/")


def boot_command(base: str, undo: bool = True) -> str:
    """Chuỗi gõ vào dòng lệnh: nạp lại lisp/*.lsp (thư mục tin cậy) rồi chạy job <base>.lsp.
    undo=False: job chỉ đọc, không mở nhóm undo (nhóm rỗng vẫn bị U của chủ lùi trước)."""
    loads = "".join(f'(load "{_slash(p)}")' for p in sorted(LISP_DIR.glob("*.lsp")))
    return f'{loads}(cc:run "{_slash(base)}" {"T" if undo else "nil"})\n'


class COPYDATASTRUCT(ctypes.Structure):
    _fields_ = [("dwData", ctypes.c_size_t), ("cbData", wt.DWORD), ("lpData", ctypes.c_void_p)]


def send_text(hwnd: int, text: str) -> None:
    """Gõ text vào dòng lệnh AutoCAD (WM_COPYDATA, dwData=1, UTF-16 kết thúc bằng NUL)."""
    data = ctypes.create_unicode_buffer(text)
    cds = COPYDATASTRUCT(1, ctypes.sizeof(data), ctypes.cast(data, ctypes.c_void_p))
    res = ctypes.c_size_t()
    # SendMessageW không có thời hạn: AutoCAD treo thì tool treo theo, giữ luôn _lock
    if not user32.SendMessageTimeoutW(wt.HWND(hwnd), WM_COPYDATA, 0, ctypes.byref(cds),
                                      SMTO_ABORTIFHUNG, SEND_TIMEOUT_MS, ctypes.byref(res)) or not res.value:
        raise AcadError("SEND_FAILED", f"AutoCAD không nhận chuỗi lệnh trong {SEND_TIMEOUT_MS // 1000} s "
                        "(treo hoặc WM_COPYDATA trả 0)")


def _clean_stale_jobs() -> None:
    """Xoá file mồ côi (vd. .json của job TIMEOUT «đã nhận») cũ hơn STALE_JOB_SECONDS; job sống tối đa 300 s."""
    cutoff = time.time() - STALE_JOB_SECONDS
    for p in JOBS_DIR.iterdir():
        try:
            if p.stat().st_mtime < cutoff:
                p.unlink()
        except OSError:  # LT đang mở file: để lần sau
            pass


def cancel(job: Path) -> bool:
    """Huỷ job chưa được LT nhận. False nếu LT đã lấy job."""
    try:
        dead = job.with_suffix(".cancelled")
        os.replace(job, dead)
    except (FileNotFoundError, PermissionError):  # PermissionError: LT đang mở file job
        return False
    dead.unlink(missing_ok=True)
    return True


def run(code: str, pid: int | None = None, timeout: float = 30, undo: bool = True) -> dict:
    """Chạy code AutoLISP trong bản vẽ đang hoạt động, trả object kết quả của cc:run.
    undo=True: mọi thay đổi trong một nhóm undo (một U xoá trọn); False cho job chỉ đọc."""
    if re.search(r"\*error\*", code, re.IGNORECASE):
        raise AcadError("BAD_JOB", "Không đặt hay định nghĩa *error* trong job: connector dùng nó để lùi "
                        "bản vẽ khi lỗi và để trả kết quả. Bỏ *error* ra, connector đã tự xử lý lỗi")
    with _lock:
        inst = pick(list_instances(), pid)
        if inst["busy"]:
            raise AcadError("BUSY_DIALOG", f"AutoCAD đang mở hộp thoại «{inst['busy']}»; chờ chủ đóng rồi gọi lại")
        JOBS_DIR.mkdir(parents=True, exist_ok=True)
        _clean_stale_jobs()
        base = JOBS_DIR / uuid.uuid4().hex
        job, out = base.with_suffix(".lsp"), base.with_suffix(".json")
        job.write_bytes(code.encode("utf-8"))
        try:
            send_text(inst["hwnd"], boot_command(str(base), undo))
        except AcadError:
            cancel(job)
            raise
        deadline = time.monotonic() + timeout
        while not out.exists():
            if time.monotonic() > deadline:
                busy = busy_dialog(inst["hwnd"])
                note = f"; hộp thoại đang mở: «{busy}»" if busy else ""
                if cancel(job):
                    raise AcadError("TIMEOUT", f"Quá {timeout:g} s, job đã huỷ, chưa chạy{note}")
                raise AcadError("TIMEOUT", f"Quá {timeout:g} s: LT đã nhận job nhưng chưa xong; không gửi lại{note}")
            time.sleep(0.05)
        text = out.read_text(encoding="utf-8")
        out.unlink(missing_ok=True)
    try:
        resp = json.loads(text)
    except ValueError:
        raise AcadError("BAD_RESULT", f"Kết quả không phải JSON: {text[:200]}") from None
    if resp.get("protocol") != PROTOCOL_VERSION:
        raise AcadError("PROTOCOL_MISMATCH", f"connector.lsp dùng giao thức {resp.get('protocol')}, "
                        f"MCP server dùng {PROTOCOL_VERSION}: cập nhật lisp/ và mcp/ về cùng phiên bản")
    if not resp.get("ok"):
        err = resp.get("error") or {}
        raise AcadError(err.get("code", "LISP_ERROR"), err.get("message", ""), resp.get("dwgname"))
    for key in ("result", "logs"):  # cc:log trong vòng lặp cũng đổ được cả bản vẽ
        s = json.dumps(resp.get(key), ensure_ascii=False)
        if len(s) > MAX_RESULT_CHARS:
            resp[key] = {"truncated": True, "chars": len(s), "text": s[:MAX_RESULT_CHARS]}
    return resp
