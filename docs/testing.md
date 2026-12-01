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
- Job chứa `*error*` bị Python từ chối (`BAD_JOB`), nhưng thư viện nạp bằng `cc:load` có thể đặt
  `*error*` toàn cục: khi đó lỗi trong job mất đường lùi bản vẽ và không có trả lời (TIMEOUT).

## Đã sửa sau review cuối C01 (mỗi mục có test)

- Thừa `)`: `read` dừng sớm, phần code sau bị bỏ mà vẫn báo ok → mốc cuối `'cc:-eof`, thiếu mốc thì
  `LISP_ERROR` (`test_extra_paren_is_error`).
- Huỷ job đua với LT: LT nhận job bằng đổi tên `.lsp` → `.run`, Python huỷ bằng đổi tên `.lsp` →
  `.cancelled`; `PermissionError` khi huỷ = LT đã lấy (`test_cancel_locked_job_counts_as_taken`).
- Kết quả là đối tượng VLA không có Handle (Application) làm `cc:json` lỗi lúc ghi trả lời → TIMEOUT
  sai; nay dựng JSON trước khi mở file, lỗi thì trả `BAD_RESULT` (`test_vla_object_without_handle`).
- `logs` cũng bị cắt 20 000 ký tự (`test_truncates_big_logs`).

## Đã sửa ở C02 (7 lỗi minor của review cuối C01)

- UNDO tắt hoặc chế độ One (`UNDOCTL` thiếu bit 1 hoặc có bit 2): job vẽ bị từ chối `UNDO_OFF`, job đọc
  vẫn chạy (`test_undo_one_refuses_drawing`). Bản vẽ của chủ đặt UNDO One/None thì Claude không vẽ được.
- Gửi bằng `SendMessageTimeoutW(SMTO_ABORTIFHUNG, 5 s)`: AutoCAD treo thì `SEND_FAILED` thay vì treo tool.
  Ca AutoCAD treo thật **chưa có bằng chứng** (không tái hiện tự động được); `test_send_failed` giữ đường lỗi.
- `cc:-join` một lần `apply 'strcat`. Đo đi-về job trả danh sách số (LT 2027, 4 lượt, bỏ lượt đầu):
  trước — 5 000 phần tử 104 ms, 20 000 phần tử 407 ms (361–409); sau — 20 000 phần tử 56 ms (54–60,
  đo lại 56–62), 50 000 phần tử 157 ms (107–158). Không vướng giới hạn số đối số của `apply`.
- Lỗi từ LISP kèm `[bản vẽ: …]` (`test_lisp_error_passthrough`).
- `run()` dọn file trong `jobs\` cũ hơn 1 giờ (`test_run_cleans_stale_jobs`).
- `dem-block`: biến cục bộ (lambda), prefix không phân biệt hoa thường (`test_dem_block_counts_by_prefix`).

## C03 — đọc cho đúng (từ đọc thử bản vẽ thật)

- `cc:obj` đánh dấu object; mọi list ra mảng (`test_string_led_lists_stay_arrays`: list mở đầu bằng chuỗi
  từng bị đoán thành object, khoá trùng bị nuốt — 24 text còn 2).
- `cc:text`: chữ thuần đang hiển thị (`test_text_strips_mtext_codes`, `test_text_dim_override`).
- `get_selection` thêm trường (`test_selection_more_fields`: hatch, table, multileader, circle, dim ghi đè, block
  có thuộc tính). `vla-AddHatch`, `vla-AddTable`, `vla-AddMLeader` chạy được trên LT 2027.
- **Block động không tạo được bằng LISP trên LT** → không có test tự động; kiểm trên bản vẽ thật (dưới).
- `get_drawing_info(limit, offset, match)`, `xrefs` (`test_drawing_info_offset_match`).

Đọc lại `2026.04.14_HP2.dwg` (LT 2027, chỉ đọc, `DBMOD` trước/sau = 0): 24/24 chữ (MTEXT dài ra trọn, không còn
mã); 23/203 dim ghi đè ra đúng chữ hiển thị (đo 117,85 → «150»); block động ra tên hiệu lực + tham số
(`TAG_ATT` / `*U157` / `Distance1`); 3 table ra ô; 7/11 multileader ra chữ, **4 cái `null`** (multileader chứa
block, không có chữ — đúng ý); xref `HUNH_2023_TitleBlock_A3` đường dẫn tương đối, đã nạp; blocks 151 (bỏ xref).
