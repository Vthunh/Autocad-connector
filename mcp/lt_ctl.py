"""Cho scripts/check.ps1: `ready <pid> <giây>` chờ LT chạy được (cc:hello); `quit <pid>` tắt không lưu.
Đặt ở Python để PowerShell 5.1 khỏi phải thoát dấu nháy khi gọi lệnh ngoài."""

import ctypes
import sys
import time

import acad_bridge as b


def close_trial_popup(pid: int) -> None:
    """Bản TRIAL hay bật «Welcome to your trial» (AdskLicensingAgent.exe) lúc mở, chặn LISP.
    Chỉ đóng trên LT mà check.ps1 tự mở (pid này), không bao giờ trên LT của chủ."""
    for inst in b.list_instances():
        if inst["pid"] == pid and inst["busy"]:
            for w in b.owned_windows(inst["hwnd"]):
                if w["exe"].lower().endswith("adsklicensingagent.exe"):
                    print("Đóng hộp thoại trial của Autodesk trên LT test")
                    ctypes.windll.user32.PostMessageW(w["hwnd"], 0x0010, 0, 0)  # WM_CLOSE


def ready(pid: int, secs: float) -> int:
    t, last = time.monotonic(), "chưa thấy cửa sổ"
    while time.monotonic() - t < secs:
        close_trial_popup(pid)
        try:
            b.run("(cc:hello)", pid, timeout=5, undo=False)
            print(f"LT pid {pid} sẵn sàng sau {time.monotonic() - t:.1f} s")
            return 0
        except b.AcadError as e:
            last = str(e)
        time.sleep(1)
    print(f"LT pid {pid} không sẵn sàng sau {secs:g} s: {last}")
    return 1


def quit_(pid: int) -> int:
    try:
        b.send_text(b.pick(b.list_instances(), pid)["hwnd"], '(command "_.QUIT" "_Y")\n')
    except b.AcadError as e:
        print(e)
        return 1
    return 0


if __name__ == "__main__":
    cmd, pid = sys.argv[1], int(sys.argv[2])
    sys.exit(ready(pid, float(sys.argv[3])) if cmd == "ready" else quit_(pid))
