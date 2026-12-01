# Kiểm thử

Một lệnh: `scripts\check.ps1` (PowerShell 5.1). **Đóng mọi AutoCAD LT trước**: tầng 2 xoá sạch
bản vẽ của LT mà nó chạy, nên script từ chối chạy khi đang có `acadlt.exe` (thoát mã 2).

Kết quả khoẻ mạnh (≈ 30 s, cửa sổ LT bật lên rồi tự tắt):

```
== 1/2 pytest tầng 1 (LT giả)
N passed, M deselected
== 2/2 pytest tầng 2 trong AutoCAD LT thật
LT pid … sẵn sàng sau ≈ 7–12 s
M passed, N deselected
```

Tham số: `-Exe <đường dẫn acadlt.exe>` (mặc định LT 2027), `-ReadySeconds` (mặc định 120).

## Tầng 1 — `mcp/tests/test_bridge.py`, `test_server.py`

pytest thuần, không cần AutoCAD. Cửa sổ Windows giả (monkeypatch `top_windows`, `owned_windows`,
`is_enabled`, `is_minimized`) và «LT giả» (thread thay `send_text`, đọc job, ghi `.json`).
Chạy riêng: `uv run --directory mcp pytest -q` (mặc định bỏ marker `lt`).

## Tầng 2 — `mcp/tests/test_lt.py` (marker `lt`)

Chạy **qua chính cầu nối** (`acad_bridge.run`) trên LT 2027 thật do `check.ps1` tự mở bằng
`acadlt.exe /nologo /t acadltiso.dwt` (bản vẽ mới, mm). Test chỉ chạy khi có `CC_TEST_PID` (script
đặt) và pid đó là AutoCAD đang mở; chạy tay `pytest -m lt` không có biến này thì skip.
`mcp/lt_ctl.py`: `ready <pid> <giây>` chờ `(cc:hello)` trả lời, `quit <pid>` gửi
`(command "_.QUIT" "_Y")`; QUIT không tắt trong 30 s thì `Stop-Process`.

**Cài một lần:** `<repo>\lisp\` phải nằm trong *Options › Files › Trusted Locations* của LT
(không có thì mọi job bị SECURELOAD chặn bằng hộp thoại, tầng 2 báo `BUSY_DIALOG`).

## Đã đo, đã áp (chi tiết `milestone/00_spike-cau-noi/ket-qua.md`)

- Job nạp lại `lisp/*.lsp` mỗi lần: ≈ 30–60 ms một lượt đi-về (M1).
- Hộp thoại modal làm cửa sổ chính bị vô hiệu (`IsWindowEnabled` = 0) (M4); hộp thoại có thể
  **hiện trễ vài trăm ms** sau đó — lúc ấy `busy_dialog` trả «(hộp thoại không tên)».
- Đọc job như dữ liệu: comment, `;` trong chuỗi, tiếng Việt, 2 000 dòng đều đúng (M5).
- `cc:run` bắt lỗi bằng `*error*`: `vl-catch-all-apply` **nuốt lỗi** sau `(command …)` (M6c).
- **Không đổi sysvar quanh nhóm undo** (đã từng đổi `CMDECHO`): `setvar` ngoài nhóm thành bản
  ghi undo riêng, `U` của chủ khi đó chỉ lùi `setvar`.
- **Job chỉ đọc không mở nhóm undo** (`run(..., undo=False)`): nhóm rỗng vẫn được ghi, `U` của chủ
  lùi nhóm rỗng thay vì việc Claude vẽ. `test_reads_after_draw_keep_one_undo` giữ điều này.
- Bản TRIAL hay bật «Welcome to your trial» (cửa sổ `webview` của `AdskLicensingAgent.exe`, không
  tiêu đề, owner là LT) lúc khởi động: `lt_ctl ready` tự đóng — **chỉ trên LT do check.ps1 mở**.

## Rủi ro đã biết (không test tự động được)

- **Chủ đang gõ dở ở dòng lệnh** khi Claude gửi job: chữ gõ dở được autocomplete thành lệnh
  (đo M3: `LI` → `LIST`). Gõ dở `E` khi đang chọn đối tượng có thể thành `ERASE`; `U` lấy lại.
- Code của Claude **bỏ dở một lệnh** (`(command "_.LINE" "0,0")`): LISP treo chờ người nhập, job
  sau bị từ chối tới khi lệnh kết thúc (M6c').
- LISP chạy lâu làm LT đứng hình; thời hạn chỉ ở phía Python.
