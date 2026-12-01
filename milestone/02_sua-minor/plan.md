# Plan: C02 sửa 7 lỗi minor từ review cuối C01 (from C01 ROADMAP 2026-12-02)

Status: accepted (2026-12-02). Change nhỏ: sửa bug, không đổi giao thức job/kết quả (thêm một mã lỗi).
Nguồn: review cuối C01 (minor deferred). Mỗi mục: test fail trước, rồi sửa.

## Files that change

- `lisp/connector.lsp` — #1 kiểm `UNDOCTL`; #3 `cc:-join` một lần `strcat`.
- `mcp/acad_bridge.py` — #2 `SendMessageTimeoutW`; #4 lỗi kèm `dwgname`; #5 dọn `jobs\` cũ.
- `snippets/dem-block.lsp` — #6 biến cục bộ, so prefix không phân biệt hoa thường.
- `milestone/00_spike-cau-noi/spike/__pycache__/*.pyc` — #7 bỏ khỏi git.
- `mcp/tests/test_bridge.py`, `mcp/tests/test_lt.py`, `docs/testing.md`, `CLAUDE.md` (mã lỗi), `milestone/ROADMAP.md`.

## Order of work

1. **#1 UNDO tắt hoặc chế độ One** — job `undo=T` mà `(logand UNDOCTL 1) = 0` hoặc `(logand UNDOCTL 2) ≠ 0`
   → trả `UNDO_OFF` «UNDO đang tắt/chỉ một bước: một U không lùi trọn được, bật lại bằng UNDO › Control › All»,
   **không chạy job**. Job chỉ đọc (`undo=nil`) vẫn chạy.
   Test tầng 2 `test_undo_one_refuses_drawing`: `send_text("_.UNDO\n_Control\n_One\n")` → vẽ → `UNDO_OFF`, đếm 0;
   đọc (`undo=False`) vẫn ok; `finally` trả `_.UNDO _Control _All`.
2. **#2 `SendMessageW` không thời hạn** — đổi sang `SendMessageTimeoutW(..., SMTO_ABORTIFHUNG, 5000)`; trả 0 →
   `SEND_FAILED` «AutoCAD không phản hồi trong 5 s». Test: `test_send_failed` hiện có (hwnd 0) giữ nguyên;
   ca AutoCAD treo không tái hiện được tự động — ghi «chưa có bằng chứng» trong `docs/testing.md`.
3. **#3 `cc:-join` O(n²)** — `(apply 'strcat (cdr (apply 'append (mapcar '(lambda (e) (list "," e)) lst))))`.
   Test tầng 2 `test_big_list_result`: `(repeat 20000 ...)` danh sách số → `truncated` True, `chars` > 20000.
   Đo `ms` trước/sau sửa (3 lượt, bỏ lượt đầu), ghi vào `docs/testing.md`; **không** assert thời gian.
4. **#4 lỗi thiếu `dwgname`** — `AcadError` từ kết quả LISP (`LISP_ERROR`, `BUSY_COMMAND`, `UNDO_OFF`,
   `BAD_RESULT`) có message kết thúc bằng ` [bản vẽ: <dwgname>]` và thuộc tính `.dwgname`.
   Test tầng 1: sửa `test_lisp_error_passthrough` thành `str(e.value) == "LISP_ERROR: divide by zero [bản vẽ: Drawing1.dwg]"`.
5. **#5 `jobs\` tích tụ** — đầu `run()`: xoá file trong `JOBS_DIR` có mtime cũ hơn 1 giờ (mọi đuôi; job sống
   tối đa 300 s). Test tầng 1 `test_run_cleans_stale_jobs`: file cũ (mtime −2 h) bị xoá, file mới còn.
6. **#6 `dem-block`** — bọc thân trong `((lambda (/ pre out refs ss i n p) ...))` để không rò biến toàn cục;
   so `(strcase prefix)` với `(strcase tên)`. Test tầng 2 `test_dem_block_counts_by_prefix` thêm ca prefix `"d-"` → 2.
7. **#7 `.pyc`** — `git rm --cached milestone/00_spike-cau-noi/spike/__pycache__/*.pyc` (root `.gitignore` đã có
   `__pycache__/`; file lọt vào vì commit C00 trước khi có `.gitignore`). Không cần test.
8. `scripts\check.ps1` xanh → `docs/testing.md`, `CLAUDE.md` (thêm `UNDO_OFF`), ROADMAP → commit trên nhánh
   `c02-sua-minor` → chủ duyệt diff → merge.

## Risks

- #1 đổi hành vi: bản vẽ của chủ đặt UNDO One/None thì Claude **không vẽ được** cho tới khi bật lại. Đó là
  chủ đích (thà từ chối còn hơn một U lùi mất việc của chủ), nhưng chủ cần biết.
- #3 `apply 'strcat` với hàng chục nghìn đối số: AutoLISP có thể có giới hạn số đối số; test tầng 2 với 20 000
  phần tử sẽ lộ ra. Hỏng thì gộp theo khối 1 000.
- #5 xoá theo mtime: job `interactive` treo quá 1 giờ thì file `.run` của nó bị xoá — LT đã đọc xong file từ
  trước nên không ảnh hưởng.
- Đã loại: sửa #2 bằng thread + timeout phía Python (nặng hơn, `SendMessageTimeoutW` là API chuẩn cho việc này).

## Proof

`scripts\check.ps1` exit 0 với các test mới ở trên; dán output. Nghiệm thu tay C01 mục 7–9 vẫn đúng (chủ làm cùng
lượt nghiệm thu C01).
