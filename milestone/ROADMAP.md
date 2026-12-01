# ROADMAP

Bảng tổng mọi change. **Append-only**: không sửa dòng cũ, đổi trạng thái thì thêm dòng
mới. Lệch với git thì git đúng.

Giai đoạn: 1-Plan · 2-Design · 3-Build · 4-Test · nghiệm thu · xong · huỷ

| # | Change | Giai đoạn | Ngày | Ghi chú |
|---|---|---|---|---|
| 00 | spike-cau-noi | xong | 2026-12-02 | `WM_COPYDATA` → LT 2027 chạy LISP, vẽ, một `U` trọn, UTF-8 đúng; SECURELOAD chặn `load` từ thư mục lạ; kết quả ở `00_spike-cau-noi/ket-qua.md` |
| 01 | ket-noi-toi-thieu | 2-Design | 2026-12-02 | intent + spec draft: cầu nối A, `run_lisp` (Code Mode) + 4 tool đọc + `run_snippet`; chờ chủ duyệt intent và giải Areas of concern |
| 01 | ket-noi-toi-thieu | 2-Design | 2026-12-02 | spec được chấp nhận (9 Areas chủ đồng ý; trial ≈ 15 ngày, license đang về); plan draft 7 task, Task 1 đo M1–M8; chờ chủ chấp nhận plan |
| 01 | ket-noi-toi-thieu | nghiệm thu | 2026-12-02 | check.ps1 xanh (tầng 1: 29 passed; tầng 2 trên LT 2027 tự mở: 20 passed); lệch plan ghi trong plan.md (undo=False cho job đọc, `*error*`, bỏ CMDECHO, popup trial); chờ chủ mở phiên Claude Code mới + nghiệm thu tay `docs/nghiem-thu.md` |
| 02 | sua-minor | 1-Plan | 2026-12-02 | change nhỏ: 7 lỗi minor từ review cuối C01 (UNDOCTL, SendMessageTimeout, cc:-join, dwgname khi lỗi, dọn jobs\, dem-block, .pyc); chờ chủ chấp nhận plan |
| 02 | sua-minor | nghiệm thu | 2026-12-02 | check.ps1 xanh (tầng 1: 34 passed; tầng 2: 24 passed); cc:-join 20 000 phần tử 407 → 56 ms; SendMessageTimeout chưa có bằng chứng ca treo; chờ chủ duyệt diff |
| 03 | doc-cho-dung | 1-Plan | 2026-12-02 | change nhỏ từ đọc thử bản vẽ thật: object đánh dấu rõ bằng cc:obj (chủ chọn a), cc:text/cc:table, get_selection đủ trường (dim ghi đè, block động, hatch, table, mleader), get_drawing_info lật trang/lọc/xref, tool read_lisp; chờ chủ chấp nhận plan |
| 03 | doc-cho-dung | nghiệm thu | 2026-12-02 | tầng 1: 36 passed; tầng 2 trên LT test riêng: 30 passed (check.ps1 chưa chạy — cần chủ đóng LT); đọc lại bản vẽ thật qua cầu nối đạt (24/24 chữ, 23 dim ghi đè, block động, 3 table, xref); chờ check.ps1 + chủ duyệt diff |
| 03 | doc-cho-dung | xong | 2026-12-02 | check.ps1 xanh 2 lượt (tầng 1: 36 passed; tầng 2: 30 passed); lượt 1 QUIT không tắt LT test trong 30 s → Stop-Process (lượt 2 bình thường, nguyên nhân chưa rõ); merge main |
