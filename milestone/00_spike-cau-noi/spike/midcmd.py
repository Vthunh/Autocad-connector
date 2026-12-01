import sys, os, time
from send import find_windows, send
D = sys.argv[1]; h = find_windows()[0][0]
def probe(tag):
    out = f"{D}/{tag}.txt"
    if os.path.exists(out): os.remove(out)
    send(h, f'(progn (setq f (open "{out}" "w")) (write-line (strcat (itoa (getvar "CMDACTIVE")) "|" (getvar "CMDNAMES") "|" (itoa (if (ssget "_X") (sslength (ssget "_X")) 0))) f) (close f) (princ))\n')
    for _ in range(30):
        if os.path.exists(out) and os.path.getsize(out): break
        time.sleep(0.1)
    print(tag, open(out).read().strip() if os.path.exists(out) else "KHONG CO FILE")
probe("p0_ranh")
send(h, "_.LINE\n0,0\n100,0\n")      # LINE dang cho diem thu 3
time.sleep(0.5)
probe("p1_giua_LINE")
probe("p2_lan_hai")
send(h, "\n")                          # Enter ket thuc LINE neu con
time.sleep(0.5)
probe("p3_sau_enter")
