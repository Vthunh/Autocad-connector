"""Cầu nối tới AutoCAD đang mở: tìm cửa sổ, dò hộp thoại, gửi job LISP qua WM_COPYDATA."""

import ctypes
import ctypes.wintypes as wt
import os
from pathlib import Path

from mcp.server.mcpserver.exceptions import ToolError

PROTOCOL_VERSION = 1  # phải khớp cc:*protocol* trong lisp/connector.lsp
REPO = Path(__file__).resolve().parent.parent
LISP_DIR = REPO / "lisp"
JOBS_DIR = Path(os.environ.get("CC_JOBS_DIR") or Path(os.environ["LOCALAPPDATA"]) / "autocad-connector" / "jobs")
AUTOCAD_EXES = ("acadlt.exe", "acad.exe")

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
GW_OWNER = 4
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class AcadError(ToolError):  # ToolError: SDK chuyển nguyên văn lỗi cho Claude
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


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
        return {"hwnd": h, "title": _text(h, user32.GetWindowTextW), "cls": _text(h, user32.GetClassNameW)}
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
    titles = [w["title"] for w in owned_windows(hwnd) if w["title"]]
    return titles[0] if titles else "(hộp thoại không tên)"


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
