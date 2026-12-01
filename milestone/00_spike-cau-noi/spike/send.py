# Spike ném đi: gửi chuỗi vào dòng lệnh AutoCAD LT qua WM_COPYDATA.
import ctypes, ctypes.wintypes as wt, sys, time, os

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi")

WM_COPYDATA = 0x004A

class COPYDATASTRUCT(ctypes.Structure):
    _fields_ = [("dwData", ctypes.c_size_t), ("cbData", wt.DWORD), ("lpData", ctypes.c_void_p)]

def exe_of(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    h = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    buf = ctypes.create_unicode_buffer(260); n = wt.DWORD(260)
    kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)); kernel32.CloseHandle(h)
    return buf.value

def find_windows():
    found = []
    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd) and not user32.GetWindow(hwnd, 4):  # top-level, no owner
            exe = exe_of(hwnd)
            if exe.lower().endswith(("acadlt.exe", "acad.exe")):
                t = ctypes.create_unicode_buffer(512); user32.GetWindowTextW(hwnd, t, 512)
                found.append((hwnd, exe, t.value))
        return True
    user32.EnumWindows(cb, 0)
    return found

def send(hwnd, text):
    data = ctypes.create_unicode_buffer(text)
    cds = COPYDATASTRUCT(1, ctypes.sizeof(data), ctypes.cast(data, ctypes.c_void_p))
    return user32.SendMessageW(hwnd, WM_COPYDATA, 0, ctypes.byref(cds))

if __name__ == "__main__":
    wins = find_windows()
    for w in wins: print(w)
    if not wins: sys.exit("khong thay cua so AutoCAD")
    out = sys.argv[1]
    if os.path.exists(out): os.remove(out)
    expr = sys.argv[2] + "\n"
    print("send ->", send(wins[0][0], expr))
    for _ in range(50):
        if os.path.exists(out): break
        time.sleep(0.1)
    print("ket qua:", open(out, encoding="utf-8", errors="replace").read() if os.path.exists(out) else "KHONG CO FILE")
