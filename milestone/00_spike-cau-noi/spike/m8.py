# M8: tự mở LT bằng template hệ mét, đo giây tới khi chạy được LISP, rồi QUIT không lưu.
import os, subprocess, sys, time
import send as s

EXE = r"C:\Program Files\Autodesk\AutoCAD LT 2027\acadlt.exe"
D = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/") + "/out"
out = f"{D}/m8.txt"
if s.find_windows(): sys.exit("Con LT dang mo: dong truoc")
t0 = time.time()
p = subprocess.Popen([EXE, "/nologo", "/t", "acadltiso.dwt"])
seen = None
while time.time() - t0 < 180:
    w = [x for x in s.find_windows()]
    if w:
        h = w[0][0]
        if seen is None:
            seen = time.time() - t0; print(f"cua so sau {seen:.1f}s: {w[0][2]}")
        if os.path.exists(out): os.remove(out)
        if s.user32.IsWindowEnabled(h):
            s.send(h, f'(progn (setq f (open "{out}" "w")) (write-line (strcat (getvar "DWGNAME") "|" (itoa (getvar "INSUNITS")) "|" (getvar "PRODUCT")) f) (close f) (princ))\n')
            time.sleep(0.5)
            if os.path.exists(out) and os.path.getsize(out):
                print(f"LISP chay sau {time.time()-t0:.1f}s:", open(out).read().strip()); break
        else:
            print(f"{time.time()-t0:.1f}s: cua so bi vo hieu (hop thoai)")
    time.sleep(1)
t1 = time.time()
s.send(h, '(command "_.QUIT" "_Y")\n')
try:
    p.wait(30); print(f"QUIT xong sau {time.time()-t1:.1f}s, exit {p.returncode}")
except subprocess.TimeoutExpired:
    print("QUIT khong tat sau 30s; con cua so:", s.find_windows())
