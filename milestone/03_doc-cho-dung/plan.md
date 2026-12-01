# Plan: C03 đọc cho đúng (from đọc thử bản vẽ thật 2026-12-02)

Status: accepted (2026-12-02). Change nhỏ: giao thức job/kết quả không đổi (các trường của trả lời giữ nguyên),
thêm một tool **chỉ đọc**. Nguồn: đọc thử `2026.04.14_HP2.dwg` trên LT 2027 (80 layer, 203 dim, 59 block
động, 3 table, 11 multileader, 49 hatch, 1 xref). Chủ chọn **(a) object phải đánh dấu rõ** cho lỗi #1.

## Vấn đề (đã thấy trên bản vẽ thật)

1. `cc:json` đoán object: list mà mọi phần tử mở đầu bằng chuỗi → object, khoá trùng **bị nuốt**
   (24 dòng text còn 2).
2. Dim ghi đè chữ: chỉ báo số đo (23/203 dim: đo 43 ghi «40»).
3. Block động ra `*U171`, không có tham số.
4. MTEXT còn mã định dạng; `(assoc 1 …)` chỉ là đoạn cuối của chữ dài.
5. Hatch không có diện tích; table, multileader không có cách đọc; xref như block thường.
6. Đọc ngoài vùng chọn phải dùng `run_lisp` → mỗi lần một nhóm undo rỗng; danh sách cắt 50 không lật trang.

## Files that change

- `lisp/connector.lsp` — `cc:obj`, `cc:json` (luật mới), `cc:-reply`, `cc:hello`; `cc:text`.
- `lisp/cc-doc.lsp` — `cc:drawing-info` (offset, lọc, xref), `cc:selection` (thêm trường), `cc:table`.
- `snippets/dem-block.lsp` — trả object bằng `cc:obj`.
- `mcp/server.py` — `RUN_LISP_DOC` (luật object mới, `cc:text`, `cc:table`), tham số mới của `get_drawing_info`,
  tool mới `read_lisp`. `.claude/settings.json` — `read_lisp` vào `ask`.
- `mcp/tests/test_lt.py`, `mcp/tests/test_server.py`, `docs/testing.md`, `docs/nghiem-thu.md` (mục C03),
  `CLAUDE.md`, `README.md` (bảng tool), `milestone/ROADMAP.md`.

## Order of work (mỗi bước: test fail trước rồi sửa; tầng 2 chạy trên LT do `check.ps1` mở)

1. **Object đánh dấu rõ (#1).**
   - `;;; (cc:obj alist) -> object : (cc:obj (list (cons "k" v) ...)) ra JSON object; mọi list khác ra mảng`.
     Trả `(cons 'cc:-obj alist)`. Khoá không phải chuỗi → `vl-princ-to-string`.
   - `cc:json`: `(eq (car x) 'cc:-obj)` → object; list thường → mảng; cặp chấm `(a . b)` (cdr không phải list) →
     mảng 2 phần tử; bỏ `cc:-obj-p`.
   - Đổi mọi chỗ đang dựa vào luật cũ sang `cc:obj`: `cc:-reply`, `cc:-error-reply`, `cc:hello`, `cc:-capped`,
     `cc:-layer`, `cc:-counts`, `cc:drawing-info`, `cc:-ent-info`, `cc:selection`, `dem-block`.
   - Test tầng 2: `test_string_led_lists_stay_arrays` — `(list (list "TEXT" "a") (list "TEXT" "b"))` →
     `[["TEXT","a"],["TEXT","b"]]` (fail với luật cũ); sửa `test_json_types`, `test_bool_is_json_false` sang `cc:obj`;
     `test_obj_nested` — object lồng object và mảng object.
2. **Chữ hiển thị (#2, #4).** `;;; (cc:text ename) -> string : chữ thuần đang hiển thị của TEXT/MTEXT/ATTRIB/
   MULTILEADER/DIMENSION (bỏ mã định dạng, dim lấy chữ ghi đè nếu có)`.
   - MTEXT/MULTILEADER: `vla-get-TextString` (đủ chữ dài) rồi bỏ mã: `\P`/`\N` → xuống dòng; `\L \l \O \o \K \k` bỏ;
     `\f \F \H \W \Q \T \A \C \c \p` bỏ tới `;`; `\S a^b;` → `a/b`; `\\ \{ \}` → ký tự; `{` `}` bỏ.
     TEXT/ATTRIB: `%%c`→`Ø`, `%%d`→`°`, `%%p`→`±`, `%%%`→`%`.
   - DIMENSION: nhóm 1 rỗng hoặc `<>` → `nil` (không ghi đè); có chữ → chữ đó, `<>` trong chữ thay bằng số đo
     `(rtos 42 2 DIMDEC)`.
   - Lỗi vla (multileader chứa block) → `nil`, không làm hỏng cả lần đọc.
   - Test tầng 2: `test_text_strips_mtext_codes` (`\pxqc;{\fArial|b1|i0|c0|p34;NT3 - PHẦN PHỐI CẢNH}` →
     `NT3 - PHẦN PHỐI CẢNH`; `A\PB` → `A\nB`; MTEXT 600 ký tự ra đủ); `test_text_dim_override`
     (DIMLINEAR bằng `command-s`, `vla-put-TextOverride` «40» → `"40"`; không ghi đè → `nil`).
3. **`get_selection` đủ trường (#2–#5).** Trong `cc:-ent-info`:
   - mọi loại có chữ: `text` = `(cc:text e)`;
   - DIMENSION: `measurement` (số đo) **và** `text` (chữ ghi đè hoặc `null`);
   - INSERT: `block` = tên hiệu lực (`vla-get-EffectiveName`), `name` = tên thật (`*U…`), `dynamic` = object tham
     số (bỏ `Origin`, giá trị qua `vlax-variant-value`, lỗi → bỏ qua), `attributes` = object tag→chữ;
   - HATCH: `pattern`, `area` (`vla-get-Area`, lỗi → `null`); CIRCLE/ARC: `length`, CIRCLE `area`;
   - ACAD_TABLE: `rows`, `columns`, `cells` = `(cc:table e 30)`.
   - `;;; (cc:table ename max-rows) -> mảng các hàng, mỗi hàng mảng chữ thuần (vla-GetText, bỏ mã định dạng)`.
   - Test tầng 2: `test_selection_hatch_table_mleader` (hatch SOLID trên polyline 4000×6000 → `area` 24000000;
     table 2×2 tạo bằng `vla-AddTable` → `cells`; multileader `vla-AddMLeader` → `text`).
     **Block động không tạo được bằng LISP trên LT** → kiểm bằng nghiệm thu tay trên bản vẽ thật.
4. **`get_drawing_info` lật trang, lọc, xref (#5, #6).** `;;; (cc:drawing-info limit offset match)`:
   `match` là mẫu `wcmatch` không phân biệt hoa thường (`"*"` = tất cả) áp lên tên layer/block/style;
   `offset` bỏ qua n mục đầu; `total` là tổng **sau lọc**. Thêm `xrefs` = mảng object `{name, path, resolved}`
   (BLOCK cờ 4 = xref, 32 = đã nạp); `blocks` bỏ xref. Tool: `get_drawing_info(limit=50, offset=0, match="*", pid)`.
   Test tầng 2: `test_drawing_info_offset_match` (layer `CC-TEST-A/B` → `match "cc-test-*"` total 2,
   `offset 1, limit 1` ra đúng mục thứ hai).
5. **Tool `read_lisp` (#6).** `read_lisp(code, pid)` = `run(code, pid, undo=False)`, trả như `run_lisp`. Mô tả: chỉ để
   đọc; không có nhóm undo nên **cấm sửa bản vẽ** trong đây; vẫn hỏi quyền (connector không kiểm được code chỉ
   đọc). `.claude/settings.json`: `ask` thêm `mcp__autocad__read_lisp`.
   Test tầng 1: `test_read_lisp_skips_undo`, `test_settings_gate` thêm `read_lisp` trong `ask`.
6. Tài liệu: `RUN_LISP_DOC` (luật object mới — **thay đổi phá vỡ** với code viết theo luật cũ; `cc:text`,
   `cc:table`; đọc chữ bằng `cc:text` thay vì `(assoc 1 …)`), `README.md`, `CLAUDE.md`, `docs/testing.md`,
   `docs/nghiem-thu.md` thêm mục C03 trên bản vẽ thật (block động, dim ghi đè, table, MTEXT dài).
7. `scripts\check.ps1` xanh → commit trên nhánh `c03-doc-cho-dung` → chủ duyệt diff → merge.

## Risks

- **Phá vỡ:** code Claude viết theo luật cũ (alist tự thành object) giờ ra mảng các cặp. Chưa có skill nào dùng
  connector nên chi phí thấp; mô tả tool nói rõ.
- Bộ bỏ mã MTEXT tự viết: mã lạ ngoài danh sách còn sót lại trong chữ (không mất chữ). Bản vẽ thật kiểm ở nghiệm thu.
- `vla-AddMLeader`/`vla-AddTable` có thể không chạy trên LT → test đó đổi sang `command-s` hoặc ghi «chưa có test
  tự động», kiểm trên bản vẽ thật.
- `read_lisp` mà Claude lỡ sửa bản vẽ: mỗi thay đổi thành một bước undo riêng. Lớp bảo vệ là quyền `ask` + luật
  trong mô tả.
- Đã loại: (b) đoán object khi khoá không trùng (vẫn đoán nhầm khi chỉ có một phần tử); chuyển mã TCVN3/VNI
  (bản vẽ thật dùng Unicode — làm khi gặp bản vẽ cần); `match` theo regex (wcmatch là chuẩn AutoCAD).

## Proof

`scripts\check.ps1` exit 0 với các test mới; dán output. Đọc lại `2026.04.14_HP2.dwg` (chỉ đọc) sau khi xong:
24 text đủ, 23 dim ghi đè ra đúng chữ, block động ra tên thật + tham số, 3 table ra ô — ghi vào `docs/nghiem-thu.md`.
