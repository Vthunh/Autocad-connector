# Spec: Claude đọc và vẽ trực tiếp trên bản vẽ AutoCAD LT đang mở (từ intent.md 2026-12-02)

Status: draft, chờ chủ duyệt bản đã ghi quyết định (2026-12-02). Reviewed by: vthunh. Skills in force: claude-sdlc-by-anthropic, superpowers:brainstorming.

## Approaches (đã chọn trong trao đổi 2026-12-02)

| | Cách | Đánh đổi | Kết luận |
|---|---|---|---|
| **A** | Python gửi chuỗi vào dòng lệnh LT qua `WM_COPYDATA`; LISP ghi kết quả ra file | LT không phải chạy vòng lặp chờ, chủ vẫn vẽ bình thường; cùng cơ chế chạy trên AutoCAD full. Không gửi được khi LT đang có hộp thoại hoặc chủ đang dở lệnh | **chủ chọn**; spike C00 xác nhận chạy trên LT 2027 |
| B | Lệnh `CLAUDE` trong LT: LISP vòng lặp đọc thư mục chờ việc | Không cần thông điệp Windows, nhưng LT **bị khoá** suốt lúc lắng nghe | dự phòng nếu A hỏng ở bản sau |
| C | Giả lập bàn phím (pywinauto) | Giật focus của chủ, gãy khi giao diện đổi | loại |

AutoCAD full về sau có thể thêm đường COM/.NET + socket; giao thức job/kết quả ở dưới giữ nguyên.

## Requirements

1. **R1 Tìm instance.** Liệt kê mọi cửa sổ top-level của `acadlt.exe` và `acad.exe` đang
   chạy: `pid`, đường dẫn exe, tiêu đề cửa sổ. Một instance thì dùng luôn; nhiều thì tool
   nhận `pid`, không truyền thì lỗi kèm danh sách. Không có instance → lỗi «Chưa mở AutoCAD».
2. **R2 Bắt tay.** Lệnh đầu tiên tới mỗi instance (và mỗi bản vẽ, xem Design) trả:
   `product` (`PRODUCT`), `acadver` (`ACADVER`), `program` (`PROGRAM`), phiên bản LISP
   connector, phiên bản giao thức, `dwgname`, `dwgprefix`, `insunits`, `measurement`.
   Lệch phiên bản giao thức → lỗi rõ ràng.
3. **R3 Không chen ngang.** Trước khi gửi, Python dò hộp thoại đang mở của instance (cửa sổ
   hiện có owner là cửa sổ chính) → lỗi `BUSY_DIALOG` kèm tiêu đề hộp thoại. Trong LT, job
   kiểm `CMDACTIVE`; khác 0 → không chạy, trả `BUSY_COMMAND`. Không bao giờ gửi Esc.
4. **R4 Hết thời hạn không chạy muộn.** Hết thời hạn chờ (mặc định 30 s) mà chưa có kết
   quả: Python **huỷ job** để khi LT tới lượt thì không làm gì; báo `TIMEOUT` kèm hộp thoại
   đang mở nếu có. Job đã bắt đầu chạy thì không dừng được (ghi trong mô tả tool).
   `interactive=True` (R5) nâng thời hạn lên 5 phút.
5. **R5 `run_lisp(code)`.** Chạy đoạn AutoLISP trong bản vẽ đang hoạt động. Trả JSON:
   giá trị biểu thức cuối, các dòng `(cc:log …)`, `dwgname`, thời gian chạy. Lỗi LISP →
   `LISP_ERROR` kèm thông điệp, và **bản vẽ trở về như trước** (lùi nhóm undo). Mọi thay
   đổi nằm trong **một** nhóm undo: một `U` xoá trọn. Mỗi lần gọi chủ phải duyệt (`ask`).
   Tham số `interactive` (mặc định `False`): bật khi code chờ chủ click/chọn/gõ (`getpoint`,
   `entsel`, `ssget` không lọc…); mô tả tool dặn Claude báo chủ trước khi chạy.
6. **R6 Chuyển giá trị LISP → JSON.** Số, chuỗi (UTF-8, thoát đúng `"` `\` ký tự điều
   khiển), `T`/`nil`, danh sách → mảng, alist có khoá chuỗi → object, điểm → mảng số,
   entity name → handle (chuỗi). Chuỗi kết quả cắt ở 20 000 ký tự, báo đã cắt.
7. **R7 `get_drawing_info`.** Tên/đường dẫn bản vẽ, đã lưu chưa (`DBMOD`), đơn vị
   (`INSUNITS`, `MEASUREMENT`), extents, số đối tượng theo loại trong model space, layer
   (tên, màu, linetype, bật/tắt/khoá/đóng băng), block definition, text style, dim style,
   layout. Mỗi danh sách cắt ở `limit` (mặc định 50) kèm tổng thật. Chạy không hỏi.
8. **R8 `get_selection`.** Đối tượng đang chọn (`ssget "_I"`, tối đa `limit`): loại,
   handle, layer, màu, bbox; thêm nội dung text, tên block + thuộc tính, giá trị dim, chiều
   dài/diện tích polyline kín khi áp dụng. Kèm tổng. Chạy không hỏi.
9. **R9 `screenshot`.** Ảnh PNG vùng bản vẽ của cửa sổ instance để Claude nhìn được;
   `width` mặc định 1024, trần 2048. Chạy không hỏi. LT thu nhỏ → lỗi `MINIMIZED`, không tự
   bật cửa sổ lên (không giật focus của chủ).
10. **R10 `run_snippet(name, args)`.** Chạy file `snippets/<name>.lsp` (chỉ đọc, chủ duyệt
    lúc merge) không hỏi; mô tả tool liệt kê snippet từ khối comment đầu file. `args` từ
    JSON thành alist LISP, không phá được chuỗi LISP.
11. **R11 Nạp thư viện ngoài.** Có hàm `(cc:load "đường/dẫn.lsp")` để skill công ty nạp
    file LISP riêng của nó mà không bị SECURELOAD chặn (đọc như dữ liệu, xem Design). Chỉ
    gọi được từ trong `run_lisp` (tức là qua duyệt của chủ).
12. **R12 Kiểm chứng.** `scripts/check.ps1` một lệnh: pytest + test LISP chạy trong LT
    thật qua chính cầu nối; thoát khác 0 khi fail. Bảng nghiệm thu tay `docs/nghiem-thu.md`.
    Tầng LISP chạy trên một LT **do `check.ps1` tự mở** (bản vẽ `cc-test-*`), đóng khi xong;
    không chạy trên instance nào khác.

## Design

```
Claude Code ─stdio/MCP─> mcp/server.py ─WM_COPYDATA "(cc:boot)(cc:run \"<id>\")"─> acadlt.exe
                              │                                                      │ lisp/connector.lsp
                              │ ghi  jobs\<id>.lsp   ───────────────(đọc như dữ liệu)─┤ (Trusted Location)
                              └ đọc  jobs\<id>.json  <──(ghi .tmp rồi đổi tên)────────┘
jobs\ = %LOCALAPPDATA%\autocad-connector\jobs\
```

**Thư mục tin cậy.** Chủ thêm `<repo>\lisp\` vào *Options › Files › Trusted Locations* một
lần (ghi trong README). Connector không tự sửa `TRUSTEDPATHS` hay `SECURELOAD`.

**Chuỗi gửi qua `WM_COPYDATA`** (ngắn, cố định):
`(if (not cc:run) (load "<repo>/lisp/connector.lsp"))(cc:run "<id>")\n`.
Nạp theo yêu cầu, nên không cần Startup Suite hay `acaddoc.lsp`; mỗi bản vẽ (môi trường
LISP riêng trong MDI) tự nạp lần đầu được gọi.

**`lisp/connector.lsp`** (namespace `cc:`; không định nghĩa gì ngoài tiền tố này):
- `cc:run id` — nếu `CMDACTIVE` ≠ 0 → ghi `BUSY_COMMAND`. Nếu `jobs\<id>.lsp` không còn
  (Python đã huỷ) → thoát im lặng. Đọc file UTF-8, `read` thành `(progn …)`, chạy trong
  `vl-catch-all-apply` giữa `vla-StartUndoMark`/`EndUndoMark`, `CMDECHO` 0 và trả lại như
  cũ. Lỗi → đóng nhóm undo rồi lùi nó (`_.U`). Ghi `<id>.json.tmp`, đổi tên `<id>.json`,
  xoá `<id>.lsp`.
- `cc:hello` (R2), `cc:json` (R6), `cc:log`, `cc:load` (R11, cùng cách đọc như job).
- Chỉ dùng hàm có trên cả LT lẫn full: không `vlax-create-object`, không 3D solid.

**Giao thức job (phiên bản 1).** Python ghi `jobs\<id>.lsp` = code LISP (UTF-8).
Kết quả `jobs\<id>.json`:
```
{"id": "...", "ok": true,  "result": ..., "logs": [...], "dwgname": "...", "ms": 12}
{"id": "...", "ok": false, "error": {"code": "LISP_ERROR|BUSY_COMMAND|...", "message": "..."}}
```
Python thêm `BUSY_DIALOG`, `TIMEOUT`, `NO_INSTANCE`, `PROTOCOL_MISMATCH`. Huỷ job = xoá
(`os.replace` sang tên khác rồi xoá) `<id>.lsp` trước khi LT đọc.

**MCP server (`mcp/`, Python, `uv`, `mcp` 2.x `MCPServer`)** — như Sketchup-connector:
- `acad_bridge.py`: tìm cửa sổ (R1), dò hộp thoại (R3), ghi job, gửi, chờ, huỷ (R4), chuyển
  `args` JSON → literal LISP (R10). Dùng `ctypes`, không thêm thư viện cho phần này.
- `server.py`: tool `list_autocad`, `get_drawing_info`, `get_selection`, `screenshot`,
  `run_lisp`, `run_snippet`. `get_drawing_info`/`get_selection` là snippet LISP trong
  `lisp/` hoặc `snippets/` gọi qua cùng đường job.
- Mô tả `run_lisp` (đóng vai `{{types}}` của Code Mode) liệt kê hàm `cc:` có sẵn, và luật:
  đọc đơn vị trước khi vẽ; không tự `UNDO`, `SAVE`, `QSAVE`, `SAVEAS`, không mở hộp thoại,
  không vòng lặp vô hạn; trả giá trị gọn (đếm, tóm tắt) thay vì đổ cả bản vẽ.
- `screenshot`: chụp cửa sổ bằng `PrintWindow` (chạy cả khi bị che) rồi mã hoá PNG; thư viện
  ảnh do plan chọn.

**Cấu hình Claude Code:** `.mcp.json` (server `autocad`); `.claude/settings.json`:
`allow` các tool đọc + `run_snippet`, `ask` `mcp__autocad__run_lisp`.

**Repo:**
```
lisp/connector.lsp      # thư mục tin cậy: chỉ chứa code connector
snippets/*.lsp          # chỉ đọc, chạy không hỏi
mcp/                    # server.py, acad_bridge.py, tests/
tests/lisp/             # test LISP chạy trong LT thật qua cầu nối
scripts/check.ps1
docs/testing.md, docs/nghiem-thu.md
milestone/, README.md, CLAUDE.md, .claude/CLAUDE.md, .mcp.json
```

**Test:**
- Tầng 1 pytest: `acad_bridge` với cửa sổ/file giả (chọn instance, hộp thoại → `BUSY_DIALOG`,
  huỷ khi hết hạn, file kết quả rỗng/đang ghi, `args` → LISP có ký tự đặc biệt).
- Tầng 2 LISP trong LT thật, **đầu-cuối qua cầu nối**: `tests/lisp/*.lsp` mỗi file một
  nhóm ca (JSON, undo trọn, lỗi lùi về như cũ, `BUSY_COMMAND`, tiếng Việt, `cc:load`),
  trên một bản vẽ mới, không lưu.
- `scripts/check.ps1` = pytest rồi tầng 2 trên LT tự mở (Areas #5, #9). Thời gian khởi động
  LT và hộp thoại lúc mở (Start tab, bản quyền) đo ở plan.

## Areas of concern

| # | Điều lo ngại | Chính sách liên quan | Chủ sở hữu | Kết luận |
|---|---|---|---|---|
| 1 | **`run_lisp` không chặn được bằng kỹ thuật** việc lưu đè `.dwg`, xoá file (`vl-file-delete`) hay sửa ngoài bản vẽ. Lớp bảo vệ thật là quyền `ask` (chủ đọc code trước) + một `U`. | intent: không mất dữ liệu | chủ | **chủ đồng ý 2026-12-02**: lớp bảo vệ là quyền `ask` + một `U` |
| 2 | **Đọc job như dữ liệu rồi `eval` là đi vòng SECURELOAD** cho file job (và `cc:load`). Lý do chấp nhận được: tiến trình nào gửi được `WM_COPYDATA` thì đã gõ được LISP tuỳ ý vào LT, nên không mở thêm cửa mới; mọi job của Claude qua `ask`. Phương án khác: thêm cả `jobs\` vào Trusted Locations (Autodesk khuyên thư mục tin cậy phải chỉ đọc, `jobs\` thì ghi liên tục). | SECURELOAD | chủ | **chủ đồng ý 2026-12-02**: đọc job như dữ liệu, không thêm `jobs\` vào Trusted Locations |
| 3 | **`lisp/` nằm trong repo, Claude sửa được**, mà nó là thư mục tin cậy. Đổi lại: mọi sửa đổi đi qua git và chủ duyệt diff. Phương án khác: copy `connector.lsp` ra `E:\AI\Antigravity\bin\autocad-connector\` và chỉ tin thư mục đó (chủ chép khi phát hành). | SECURELOAD, `vendor/bin` | chủ | **chủ đồng ý 2026-12-02**: tin `<repo>\lisp\`, sửa đổi qua git + chủ duyệt diff |
| 4 | LISP chạy lâu **đứng hình LT**; thời hạn 30 s chỉ ở phía Python, không dừng được LISP đang chạy. | R4 | chủ | **chủ đồng ý 2026-12-02** |
| 5 | **Test tầng 2 cần LT đang chạy**: `check.ps1` tự mở `acadlt.exe` (bản TRIAL có thể bật hộp thoại bản quyền/Start tab, ≈ chưa đo giây khởi động) hay yêu cầu chủ mở sẵn một LT riêng cho test. Chạy test trên LT chủ đang làm việc là **không được**. | R12, intent Q2 | chủ | **chủ đồng ý 2026-12-02**: `check.ps1` tự mở một LT riêng với bản vẽ `cc-test-*`, chạy xong đóng; không chạm LT của chủ (xem #9) |
| 6 | `WM_COPYDATA` đi vào **bản vẽ đang hoạt động** của cửa sổ. Chủ chuyển tab giữa lúc Claude làm → job chạy vào bản vẽ khác. Giảm thiểu: kết quả luôn báo `dwgname`; tool đọc trả `dwgname` để Claude kiểm. Không chặn được tuyệt đối. | R5 | chủ | **chủ đồng ý 2026-12-02**: kết quả luôn báo `dwgname` để Claude kiểm |
| 7 | Hành vi khi chủ **đang dở lệnh**. **Đã đo** (C00 #8–10): giữa `LINE`, LISP vẫn chạy transparent, thấy `CMDACTIVE = 1`, và không ngắt lệnh → `BUSY_COMMAND` khả thi. **Chưa đo**: chữ gõ dở ở dòng lệnh (chuỗi bị nối thành rác), grip, quét chọn, trình sửa MTEXT. | R3 | kỹ thuật | plan đo các ca còn lại; ca nào phá thao tác của chủ thì ghi vào mô tả tool và `docs/` (rủi ro đã biết), không đổi kiến trúc |
| 9 | **Test không được chạy nhầm vào LT của chủ.** R1 thấy mọi `acadlt.exe` như nhau. | R12 | kỹ thuật | quyết định của người viết spec: tầng 2 chỉ chạy trên instance mà `check.ps1` **tự khởi động** (giữ pid), hoặc trên bản vẽ có tên dấu `cc-test-*.dwg`; không thoả thì từ chối chạy |
| 10 | `PrintWindow` **không chụp được LT thu nhỏ** (C00 #11). Chưa đo khi LT hiện / bị che. | R9 | chủ | **chủ đồng ý 2026-12-02**: LT thu nhỏ → lỗi `MINIMIZED`, không tự bật cửa sổ; bị che → plan đo, ra ảnh đen thì cho LT tự xuất PNG qua đường job |
| 11 | Code của Claude **hỏi chủ nhập** (`getpoint`, `entsel`, `getstring`), ví dụ «vẽ cửa chỗ tôi click»: job chạy lâu tuỳ chủ, đụng thời hạn 30 s và luật «job đã chạy thì không huỷ». | R4, R5 | chủ | **chủ đồng ý 2026-12-02**: cho phép; `run_lisp(code, interactive=True)` nâng thời hạn chờ lên 5 phút |
| 12 | LT 2027 trên máy là **bản TRIAL**: hết hạn thì tầng 2 và nghiệm thu không còn chỗ chạy. | R12 | chủ | chủ 2026-12-02: trial còn ≈ 15 ngày, chủ đang mua license, về trong vài ngày; plan không cần đích test dự phòng |
| 8 | Nhóm undo do `vla-StartUndoMark` và lùi bằng `_.U` khi lỗi: đã thấy chạy khi thành công (C00), chưa thử khi lỗi giữa chừng và khi code của Claude tự gọi `command`. | R5 | kỹ thuật | đo ở plan |

## Open questions carried from intent.md

1. Code LISP tự do có phải chủ duyệt mỗi lần? → **có** (`ask`), chủ đồng ý 2026-12-02, Areas #1. Code Mode
   làm việc này nhẹ đi: một việc vẽ là một `run_lisp`, một lần duyệt. Cơ chế «duyệt plan
   một lần» như Sketchup C03 để change sau.
2. `check.ps1` tự mở LT hay chủ mở sẵn? → **chủ chọn 2026-12-02**: tự mở LT riêng, Areas #5.
3. AutoCAD full 2026 ngay hay sau? → **sau** (chủ đồng ý 2026-12-02): R1 đã nhận `acad.exe`, LISP chỉ dùng
   hàm chung, nhưng C01 chỉ test và nghiệm thu trên LT 2027.

## Out of scope

- Hàm vẽ nghiệp vụ (tường, cửa, trục…) và thư viện vẽ dựng sẵn — `run_lisp` + hàm `vla-`/
  `entmake` của AutoLISP đủ cho C01; hàm nào lặp lại thì thành change sau.
- Chuẩn công ty (layer, màu, template, block) — skill riêng ngoài repo.
- «Duyệt plan vẽ một lần» kiểu Sketchup C03.
- `accoreconsole`, DXF, `.dwg` khi AutoCAD đóng; AutoCAD trên Mac; Claude Desktop.
- Đóng gói phát hành.
