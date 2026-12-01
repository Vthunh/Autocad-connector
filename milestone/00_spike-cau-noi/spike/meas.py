# Đo cho plan C01 (M3-M6). Ghi kết quả qua file tạm + vl-file-rename.
import ctypes, os, sys, time, statistics
from send import find_windows, send, user32

D = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/") + "/out"
os.makedirs(D, exist_ok=True)
H = find_windows()[0][0]


def ev(expr, wait=5.0):
    """Chạy expr (trả chuỗi) trong LT, trả chuỗi đọc về hoặc None nếu hết hạn."""
    out = f"{D}/r.txt"
    if os.path.exists(out): os.remove(out)
    send(H, f'(progn (setq cc-f (open "{out}.tmp" "w" "utf8")) (write-line {expr} cc-f) (close cc-f) '
            f'(vl-file-rename "{out}.tmp" "{out}") (princ))\n')
    t = time.time()
    while time.time() - t < wait:
        if os.path.exists(out):
            return open(out, encoding="utf-8").read().rstrip("\n")
        time.sleep(0.02)
    return None


def count():
    return ev('(itoa (if (ssget "_X") (sslength (ssget "_X")) 0))')


def wm_char(text):
    for ch in text:
        user32.PostMessageW(H, 0x0102, ord(ch), 0)


def m3():
    print("M3 truoc:", count())
    # Gõ dở "LI" vào LT (WM_CHAR tới cửa sổ chính; AutoCAD chuyển phím vào dòng lệnh)
    wm_char("LI"); time.sleep(0.5)
    r = ev('(strcat (itoa (getvar "CMDACTIVE")) "|" (getvar "CMDNAMES"))')
    print("M3 sau khi go do LI roi gui job:", r)
    time.sleep(0.5)
    print("M3 CMDNAMES sau do:", ev('(getvar "CMDNAMES")'))


def m4():
    send(H, '(alert "cc-do")\n'); time.sleep(0.8)
    print("M4 IsWindowEnabled(main) =", user32.IsWindowEnabled(H))
    found = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, _):
        if user32.IsWindowVisible(h) and user32.GetWindow(h, 4) == H:
            t = ctypes.create_unicode_buffer(256); user32.GetWindowTextW(h, t, 256)
            c = ctypes.create_unicode_buffer(256); user32.GetClassNameW(h, c, 256)
            found.append((h, t.value, c.value))
        return True
    user32.EnumWindows(cb, 0)
    print("M4 owned:", found)
    for h, t, c in found:
        if c == "#32770":
            user32.PostMessageW(h, 0x0010, 0, 0)  # WM_CLOSE đúng hộp thoại alert
    time.sleep(0.5)
    print("M4 sau WM_CLOSE IsWindowEnabled =", user32.IsWindowEnabled(H))


READ = ('(progn (setq cc-in (open "{p}" "r" "utf8") cc-s "" ) '
        '(while (setq cc-l (read-line cc-in)) (setq cc-s (strcat cc-s cc-l "\\n"))) (close cc-in) '
        '(vl-princ-to-string (eval (read (strcat "(progn\\n" cc-s "\\n)")))))')


def m5():
    p = f"{D}/job5.lsp"
    cases = {
        "comment": '; comment dau\n(setq a 1) ; comment cuoi\n(+ a 1)',
        "semicolon_in_string": '(strcat "a;b" "c")',
        "quote_backslash": '(strcat "\\"q\\"" "\\\\x")',
        "vietnamese": '"Phòng ngủ"',
        "long_2000": "\n".join(["(setq x 1)"] * 2000) + "\n(+ x 41)",
    }
    for name, code in cases.items():
        open(p, "w", encoding="utf-8", newline="\n").write(code)
        print("M5", name, "->", repr(ev(READ.format(p=p), wait=10)))


def m6():
    line = "(entmakex '((0 . \"LINE\") (10 0.0 0.0 0.0) (11 100.0 0.0 0.0)))"
    wrap = ('(progn (vl-load-com) (setq cc-doc (vla-get-ActiveDocument (vlax-get-acad-object))) '
            '(vla-StartUndoMark cc-doc) (setq cc-r (vl-catch-all-apply (function (lambda () {body})))) '
            '(vla-EndUndoMark cc-doc) (if (vl-catch-all-error-p cc-r) (command "_.U")) '
            '(if (vl-catch-all-error-p cc-r) (vl-catch-all-error-message cc-r) "ok"))')
    send(H, "_.ERASE\n_ALL\n\n"); time.sleep(0.5)
    # (a) chủ vẽ LINE bằng lệnh thường, rồi job lỗi ngay dòng đầu
    send(H, "_.LINE\n0,0\n50,50\n\n"); time.sleep(0.5)
    print("M6a truoc:", count())
    print("M6a job:", ev(wrap.format(body="(/ 1 0)")))
    print("M6a sau (1 = LINE cua chu con):", count())
    # (b) lỗi sau 1 entmake
    print("M6b job:", ev(wrap.format(body=line + " (/ 1 0)")))
    print("M6b sau (van 1):", count())
    # (c) lỗi khi command LINE còn dở
    print("M6c job:", ev(wrap.format(body='(command "_.LINE" "0,0") (/ 1 0)')))
    print("M6c CMDACTIVE sau:", ev('(strcat (itoa (getvar "CMDACTIVE")) "|" (getvar "CMDNAMES"))'))
    send(H, "\n"); time.sleep(0.3)
    print("M6c sau Enter dem:", count())


def m1():
    p = sys.argv[2]  # đường dẫn file .lsp ~5 KB ở thư mục tin cậy
    ts = []
    for _ in range(4):
        t = time.perf_counter()
        r = ev(f'(progn (load "{p}") (itoa (+ 1 2)))', wait=10)
        ts.append((time.perf_counter() - t) * 1000)
        assert r == "3", r
    k = ts[1:]
    print("M1 ms (bo luot dau):", [round(x) for x in ts], "trung vi", round(statistics.median(k)), "bien do", round(min(k)), "-", round(max(k)))


if __name__ == "__main__":
    globals()[sys.argv[1]]()
