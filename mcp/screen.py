"""Chụp cửa sổ AutoCAD thành PNG để Claude nhìn được bản vẽ."""

import ctypes
import ctypes.wintypes as wt
import io

from PIL import Image

import acad_bridge as b

PW_RENDERFULLCONTENT = 2  # cờ 0 ra vùng vẽ trống với viewport tăng tốc phần cứng (đo M2)
MAX_WIDTH = 2048

user32, gdi32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
for fn in (user32.GetWindowDC, gdi32.CreateCompatibleDC, gdi32.CreateCompatibleBitmap, gdi32.SelectObject):
    fn.restype = ctypes.c_void_p  # handle 64 bit, mặc định c_int sẽ cắt mất
user32.ReleaseDC.argtypes = (wt.HWND, ctypes.c_void_p)
gdi32.CreateCompatibleDC.argtypes = (ctypes.c_void_p,)
gdi32.CreateCompatibleBitmap.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_int)
gdi32.SelectObject.argtypes = (ctypes.c_void_p, ctypes.c_void_p)
gdi32.DeleteObject.argtypes = (ctypes.c_void_p,)
gdi32.DeleteDC.argtypes = (ctypes.c_void_p,)
gdi32.GetDIBits.argtypes = (ctypes.c_void_p, ctypes.c_void_p, wt.UINT, wt.UINT, ctypes.c_void_p, ctypes.c_void_p, wt.UINT)
user32.PrintWindow.argtypes = (wt.HWND, ctypes.c_void_p, wt.UINT)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", ctypes.c_long), ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


def capture(hwnd: int, width: int = 1024) -> bytes:
    """PNG của cả cửa sổ (chạy được cả khi bị cửa sổ khác che), thu về `width` px, giữ tỉ lệ."""
    if b.is_minimized(hwnd):
        raise b.AcadError("MINIMIZED", "AutoCAD đang thu nhỏ; mở cửa sổ lên rồi gọi lại")
    r = wt.RECT()
    user32.GetWindowRect(wt.HWND(hwnd), ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc = user32.GetWindowDC(wt.HWND(hwnd))
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    try:
        gdi32.SelectObject(mdc, bmp)
        if not user32.PrintWindow(wt.HWND(hwnd), mdc, PW_RENDERFULLCONTENT):
            raise b.AcadError("CAPTURE_FAILED", "PrintWindow không chụp được cửa sổ AutoCAD")
        buf = ctypes.create_string_buffer(w * h * 4)
        info = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(info), 0)
    finally:
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(wt.HWND(hwnd), hdc)
    img = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)
    width = max(1, min(width, MAX_WIDTH))
    if w > width:
        img = img.resize((width, max(1, round(h * width / w))), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()
