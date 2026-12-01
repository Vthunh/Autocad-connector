# Plan: C01 Claude đọc và vẽ trực tiếp trên bản vẽ AutoCAD LT đang mở (from intent.md / spec.md 67ba91c)

Status: accepted (2026-12-02); Task 1 đo xong, luật rẽ nhánh đã chốt theo `00_spike-cau-noi/ket-qua.md` § «Đo cho plan C01». Requirement R1–R12 và Areas #1–12 là của `spec.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** MCP server `autocad` cho Claude Code chạy AutoLISP trong bản vẽ LT đang mở (Code Mode:
một `run_lisp` = một chương trình), cộng 4 tool đọc và `run_snippet`.

**Architecture:** Python ghi job `.lsp` vào `jobs\`, gửi qua `WM_COPYDATA` một chuỗi ngắn nạp
`lisp/*.lsp` (thư mục tin cậy) rồi gọi `(cc:run "<base>")`; LISP đọc job như dữ liệu, chạy trong
một nhóm undo, ghi `<base>.json`. Chi tiết: `spec.md` § Design.

**Tech Stack:** Python ≥ 3.10 + `uv`, `mcp` 2.x (`MCPServer`), `pillow` (mã hoá PNG), `ctypes`
(Win32); AutoLISP (chỉ hàm có trên cả LT lẫn full); pytest; PowerShell 5.1 cho `check.ps1`.

**Spec:** `milestone/01_ket-noi-toi-thieu/spec.md` (đọc cùng plan này).

## Global Constraints

- Nhắm AutoCAD LT 2027 (`C:\Program Files\Autodesk\AutoCAD LT 2027\acadlt.exe`); nhận cả `acad.exe`
  nhưng C01 chỉ test trên LT.
- LISP: mọi tên định nghĩa có tiền tố `cc:`; không `vlax-create-object`, không 3D solid; `(vl-load-com)` đầu file.
- Không tắt SECURELOAD, không sửa `TRUSTEDPATHS`. Chủ tự thêm `<repo>\lisp\` vào Trusted Locations.
- Không gửi Esc, không đóng hộp thoại của chủ, không lưu `.dwg`.
- Giới hạn: `limit` mặc định 50; kết quả cắt ở 20 000 ký tự; thời hạn 30 s, `interactive` 300 s;
  `screenshot` width mặc định 1024, trần 2048.
- Giao thức phiên bản `1`; số phiên bản connector một nguồn: `(setq cc:*version* "0.1.0")` trong
  `lisp/connector.lsp`. **Agent không tự tăng.**
- Mã lỗi (chuỗi, cố định): `NO_INSTANCE`, `PICK_PID`, `BUSY_DIALOG`, `BUSY_COMMAND`, `MINIMIZED`,
  `SEND_FAILED`, `TIMEOUT`, `BAD_RESULT`, `PROTOCOL_MISMATCH`, `LISP_ERROR`, `NO_SNIPPET`.
- Thông điệp cho người dùng bằng tiếng Việt; tên hàm/biến tiếng Anh không dấu.
- Không chạy test trên LT của chủ (Areas #5, #9).

## Review Focus

1. **Job lỗi trước khi đổi gì**: nhóm undo rỗng, `_.U` lùi có thể xoá **thao tác trước đó của chủ**.
   Mong đợi: đối tượng có sẵn còn nguyên. → `test_error_without_change_keeps_previous` (Task 4).
2. **Hết thời hạn rồi LT rảnh**: job xếp hàng không được chạy muộn. → `test_timeout_cancels_job` (Task 3).
3. **Chủ chuyển tab bản vẽ**: mọi kết quả phải có `dwgname`. → assert trong `run_ok` helper (Task 4).
4. **Kết quả khổng lồ** (đổ hết entity): cắt 20 000 ký tự và báo. → `test_truncates_big_result` (Task 3).
5. **Code có `;` trong chuỗi, comment, `"`, `\`, tiếng Việt**: `read` phải nhận đúng.
   → `test_reads_comments_quotes_unicode` (Task 4).

## Lệch spec (đã cân nhắc)

- Tầng 2 viết bằng **pytest** (`mcp/tests/test_lt.py`, marker `lt`) gọi qua chính `acad_bridge`,
  không phải `tests/lisp/*.lsp`: assert ở Python, không cần khung test LISP.
- Areas #9: `check.ps1` **từ chối chạy khi đang có `acadlt.exe` nào mở** (như Sketchup-connector),
  tự mở một LT, test theo pid đó, rồi đóng. Chặt hơn quy tắc tên `cc-test-*`, bỏ quy tắc tên.
- R9 chụp cả vùng client của cửa sổ chính (có ribbon), không cắt riêng vùng bản vẽ.
- Mỗi lần gọi luôn `load` lại `lisp/*.lsp` (không giữ bản cũ sau khi repo đổi); chi phí đo ở M1.

## Files that change

```
.gitignore                      # mới: __pycache__/ .venv/ .pytest_cache/
.mcp.json                       # mới: server "autocad"
.claude/settings.json           # mới: allow tool đọc + run_snippet; ask run_lisp
.claude/CLAUDE.md               # mới: quy trình, chép Sketchup-connector, đổi SketchUp→AutoCAD
CLAUDE.md, README.md            # mới
lisp/connector.lsp              # mới: cc:run cc:json cc:log cc:load cc:hello
lisp/cc-doc.lsp                 # mới: cc:drawing-info cc:selection
snippets/dem-block.lsp          # mới: đếm block reference theo tên
mcp/pyproject.toml, uv.lock     # mới
mcp/acad_bridge.py              # mới: cửa sổ, hộp thoại, job, gửi, chờ, huỷ
mcp/screen.py                   # mới: chụp cửa sổ → PNG
mcp/server.py                   # mới: 6 tool
mcp/tests/test_bridge.py        # mới: tầng 1, LT giả
mcp/tests/test_server.py        # mới: tầng 1
mcp/tests/test_lt.py            # mới: tầng 2, LT thật (marker lt)
scripts/check.ps1               # mới
docs/testing.md, docs/nghiem-thu.md   # mới
milestone/00_spike-cau-noi/ket-qua.md # thêm mục đo M1–M8
milestone/ROADMAP.md
```

---

### Task 1: Đo các điểm spec để lại (M1–M8)

Chạy bằng script trong `milestone/00_spike-cau-noi/spike/` (mở rộng `send.py`), trên `Drawing1`
trống của LT **chủ mở cho việc đo**. Ghi kết quả vào `ket-qua.md` mục «Đo cho plan C01», mỗi mục
kèm quyết định theo luật dưới. Đo thời gian: 3 lượt, bỏ lượt đầu, báo trung vị + biên độ.

- [ ] **M1 Thời gian một lượt** gồm `(load "<repo>/lisp/connector.lsp")` (file thử 5 KB) +
  job `(+ 1 2)`. Luật: trung vị > 500 ms → ghi vào Risks, đổi sang nạp một lần theo `cc:*version*`.
- [ ] **M2 `PrintWindow`** khi LT hiện bình thường và khi bị cửa sổ khác che (**chủ bật LT lên**),
  cờ `PW_RENDERFULLCONTENT`. Luật: ra hình bản vẽ → Task 6 dùng `PrintWindow`; đen → Task 6 dùng
  job `(command "_.PNGOUT" <path> "")` và ghi lệch spec.
- [ ] **M3 Chữ gõ dở**: gửi `WM_CHAR` "LI" vào cửa sổ dòng lệnh rồi gửi job. Luật: ghi hiện tượng;
  rác/không chạy → ghi vào mô tả `run_lisp` và `docs/testing.md` như rủi ro đã biết (spec #7).
- [ ] **M4 Dấu hiệu hộp thoại**: gửi `(alert "cc")`, đọc `IsWindowEnabled(main)` và các cửa sổ có
  owner. Luật: `IsWindowEnabled` = 0 → `busy_dialog` dùng nó; không → dùng lớp `#32770` có owner.
  Đóng hộp thoại bằng `PostMessage(WM_CLOSE)` (chỉ hộp thoại do việc đo tạo ra).
- [ ] **M5 `read`**: file job UTF-8 đọc bằng `(open f "r" "utf8")`, ghép dòng bằng `"\n"`,
  `(read (strcat "(progn\n" s "\n)"))`, với: comment `;`, `;` trong chuỗi, `\"`, tiếng Việt,
  2 000 dòng (~100 KB). Luật: comment hỏng → thêm `strip_comments(code) -> str` ở Python (Task 3,
  có test); quá dài hỏng → giới hạn kích thước job, báo `BAD_JOB`… ghi lệch spec.
- [ ] **M6 Undo**: (a) job lỗi ngay dòng đầu trong `StartUndoMark/EndUndoMark` rồi `_.U` — thao tác
  trước của chủ (một LINE vẽ ngay trước) còn không; (b) lỗi giữa chừng sau 1 entmake — U trả về
  như cũ không; (c) lỗi khi `(command "_.LINE" ...)` còn dở — `CMDACTIVE` sau đó. Luật: (a) mất
  LINE → `cc:run` ghi một thay đổi có undo (`(setvar "USERI5" ...)`) ngay sau `StartUndoMark`;
  (c) ≠ 0 → `cc:run` gọi `(command)` tới khi `CMDACTIVE` = 0.
- [ ] **M7 `ssget "_I"`**: chủ chọn 2 đối tượng bằng chuột, gửi job đếm `(ssget "_I")`; và
  `sssetfirst` trong job A rồi `ssget "_I"` ở job B. Luật: A không thấy → ghi rủi ro R8; B dùng cho test.
- [ ] **M8 Khởi động/tắt LT**: `acadlt.exe /nologo /t acadltiso.dwt` (template ở
  `%LOCALAPPDATA%\Autodesk\AutoCAD LT 2027\R33\enu\Template\`): giây tới khi job `(cc:hello)` trả
  lời, hộp thoại gì chặn, `INSUNITS`; rồi `(command "_.QUIT" "_Y")` có tắt không hỏi. **Chủ đóng LT
  của mình trước bước này.** Luật: QUIT hỏi → `check.ps1` dùng `Stop-Process` và ghi rủi ro.
- [ ] **Commit:** `git commit -m "docs(C01): do M1-M8 cho plan"` (kèm script đo).

### Task 2: Khung repo + tìm instance (R1, R3 phía Python)

**Files:** Create `.gitignore`, `mcp/pyproject.toml`, `mcp/acad_bridge.py`, `mcp/tests/test_bridge.py`.

**Interfaces — Produces** (`acad_bridge`):
- `PROTOCOL_VERSION = 1`; `REPO`, `LISP_DIR = REPO / "lisp"`;
  `JOBS_DIR = Path(os.environ.get("CC_JOBS_DIR") or Path(os.environ["LOCALAPPDATA"]) / "autocad-connector" / "jobs")`.
- `class AcadError(ToolError)`: `__init__(code: str, message: str)`, `str()` = `"<code>: <message>"`, thuộc tính `.code`.
- `top_windows() -> list[dict]` — `{"hwnd", "pid", "exe", "title"}` mọi cửa sổ top-level hiện, không owner (ctypes; test monkeypatch).
- `owned_windows(hwnd) -> list[dict]` — `{"hwnd", "title", "cls"}` cửa sổ hiện có owner = hwnd.
- `is_enabled(hwnd) -> bool`, `is_minimized(hwnd) -> bool`.
- `list_instances() -> list[dict]` — lọc exe tên `acadlt.exe`/`acad.exe` (không phân biệt hoa thường), thêm `"busy": str | None`, `"minimized": bool`.
- `busy_dialog(hwnd) -> str | None` — `is_enabled(hwnd)` True → `None` (M4); trả tiêu đề hộp thoại, không tên thì `"(hộp thoại không tên)"`.
- `pick(instances: list[dict], pid: int | None) -> dict`.

`pyproject.toml`: `requires-python = ">=3.10"`, deps `["mcp>=2.3,<3", "pillow>=11"]`, dev `pytest>=8`,
`[tool.pytest.ini_options] pythonpath = ["."]`, `markers = ["lt: cần AutoCAD LT thật (check.ps1)"]`,
`addopts = "-m 'not lt'"`.

- [ ] **Step 1: test** (`test_bridge.py`, monkeypatch `top_windows`, `owned_windows`, `is_enabled`, `is_minimized`):
  - `test_lists_only_autocad`: 3 cửa sổ (`ACADLT.EXE`, `acad.exe`, `notepad.exe`) → 2 instance.
  - `test_pick_none` → `AcadError.code == "NO_INSTANCE"`, message chứa «Chưa mở AutoCAD».
  - `test_pick_many_without_pid` → `"PICK_PID"`, message chứa cả hai pid và tiêu đề.
  - `test_pick_by_pid`, `test_pick_unknown_pid` → `"PICK_PID"`.
  - `test_busy_dialog_reports_title`: `is_enabled` False, owned `[{"title": "Security - Unsigned Executable File", "cls": "#32770"}]` → trả đúng tiêu đề.
  - `test_palettes_not_busy`: `is_enabled` True, owned có `HwndWrapper[...]` tiêu đề rỗng → `None`.
- [ ] **Step 2:** `uv run --directory mcp pytest -q` → FAIL (chưa có module).
- [ ] **Step 3:** viết `acad_bridge.py` phần trên (ctypes như `spike/send.py`).
- [ ] **Step 4:** pytest → PASS.
- [ ] **Step 5:** `git commit -m "feat(C01): tim instance AutoCAD, do hop thoai"`.

### Task 3: Vòng đời job phía Python (R3, R4, R6 cắt, R10 args)

**Files:** Modify `mcp/acad_bridge.py`; Test `mcp/tests/test_bridge.py`.

**Interfaces — Consumes:** Task 2. **Produces:**
- `lisp_literal(value) -> str` — JSON → literal LISP **không có dấu `'`**: `dict` → `(("k" . v) ...)`,
  `list` → `(a b ...)`, `str` → `"..."` thoát `\\` `\"` `\n` `\r` `\t`, `True` → `T`, `False`/`None` → `nil`,
  `int` trong `[-2**31, 2**31-1]` → số nguyên, ngoài khoảng hoặc `float` → `repr(float(v))`
  (luôn có `.` hoặc `e`). Dict rỗng/list rỗng → `nil`.
- `boot_command(base: str) -> str` — `(load "<lisp>/a.lsp")(load ...)` cho mọi `LISP_DIR/*.lsp` theo
  tên, rồi `(cc:run "<base>")` và `"\n"`; mọi đường dẫn dùng `/`.
- `send_text(hwnd: int, text: str) -> None` — `WM_COPYDATA`, `dwData=1`, UTF-16 có `\0`; `SendMessageW` trả 0 → `SEND_FAILED`.
- `cancel(job: Path) -> bool` — `os.replace(job, job.with_suffix(".cancelled"))` rồi xoá; `FileNotFoundError` → `False`.
- `run(code: str, pid: int | None = None, timeout: float = 30, undo: bool = True) -> dict` — `undo=False` cho job
  chỉ đọc (không mở nhóm undo; boot gửi `(cc:run "<base>" nil)`, xem Task 4 lệch). Một job một lúc
  (`threading.Lock`); kiểm `MINIMIZED` **không** chặn `run` (chỉ chặn chụp); `busy_dialog` → `BUSY_DIALOG`
  (không ghi job, không gửi); ghi `JOBS_DIR/<uuid4.hex>.lsp` UTF-8 không BOM; gửi `boot_command`;
  chờ `<base>.json` (poll 50 ms); hết hạn → `cancel`, `TIMEOUT` với message «… đã huỷ, chưa chạy»
  nếu huỷ được, «… LT đã nhận job nhưng chưa xong; không gửi lại» nếu không, kèm hộp thoại nếu có;
  đọc xong xoá file `.json`; `JSONDecodeError` → `BAD_RESULT` (200 ký tự đầu);
  `protocol != 1` → `PROTOCOL_MISMATCH`; `ok` false → `AcadError(error.code, error.message)`;
  kết quả: dict LISP trả về (gồm `result`, `logs`, `dwgname`, `ms`, `product`, `version`).
  `json.dumps(result, ensure_ascii=False)` > 20 000 ký tự → `result = {"truncated": True, "chars": n, "text": s[:20000]}`.
- `MAX_RESULT_CHARS = 20_000`.

LT giả cho test: fixture `fake_lt` đặt `CC_JOBS_DIR=tmp_path`, monkeypatch `send_text` để một thread
đọc `<base>` trong chuỗi boot, xử lý theo kịch bản (`reply`, `never`, `take_and_hang`, `bad_json`, `proto2`), ghi `.json.tmp` rồi đổi tên.

- [ ] **Step 1: test:**
  - `test_lisp_literal`: `{"a": 1, "s": "x\"y\\z\n", "l": [1.5, True, None], "big": 2**40}` →
    `(("a" . 1) ("s" . "x\"y\\z\n") ("l" 1.5 T nil) ("big" . 1099511627776.0))`.
  - `test_boot_command_loads_lisp_then_runs`: chứa `(load "` + `/lisp/connector.lsp")`, kết thúc `(cc:run "<base>")\n`, không có `\\`.
  - `test_run_ok_writes_utf8_job`: code `"(princ \"Phòng\")"` → file job đúng byte UTF-8, kết quả trả về, file `.json` đã xoá.
  - `test_busy_dialog_sends_nothing`: `BUSY_DIALOG`, thư mục job rỗng, `send_text` không được gọi.
  - `test_timeout_cancels_job` (Review Focus 2): `never`, `timeout=0.3` → `TIMEOUT`, message chứa «đã huỷ»; không còn `.lsp` trong `JOBS_DIR`.
  - `test_timeout_after_taken`: `take_and_hang` → `TIMEOUT`, message chứa «không gửi lại».
  - `test_truncates_big_result` (Review Focus 4): kết quả 50 000 ký tự → `truncated` True, `len(text) == 20000`.
  - `test_bad_json` → `BAD_RESULT`; `test_protocol_mismatch` → `PROTOCOL_MISMATCH`; `test_lisp_error_passthrough` → code `LISP_ERROR`, message nguyên văn.
  - `test_send_failed` → `SEND_FAILED`.
- [ ] **Step 2:** pytest → FAIL. **Step 3:** cài đặt. **Step 4:** pytest → PASS.
- [ ] **Step 5:** `git commit -m "feat(C01): vong doi job: gui, cho, huy, cat ket qua"`.

### Task 4: `lisp/connector.lsp` + `check.ps1` + tầng 2 (R2, R3 LISP, R5, R6, R11, R12)

**Files:** Create `lisp/connector.lsp`, `mcp/tests/test_lt.py`, `scripts/check.ps1`, `docs/testing.md`.

**Interfaces — Consumes:** `acad_bridge.run`, `send_text`, `list_instances`. **Produces** (LISP;
mỗi hàm công khai có **một dòng doc** dạng `;;; (cc:ten args) -> kiểu : mô tả` — Task 6 đọc các dòng này):
- `(cc:run base)` — không doc công khai. Thứ tự: không có `<base>.lsp` → `(princ)`; `(cc:run base undo)`; `CMDACTIVE` ≠ 0 →
  kết quả `BUSY_COMMAND` (message = `CMDNAMES`), xoá job; đọc job (M5), `cc:*logs*` nil, `vla-StartUndoMark` (chỉ khi `undo`; **không đổi
  `CMDECHO`/sysvar nào** — setvar ngoài nhóm thành bản ghi undo riêng), `MILLISECS` đầu, `eval` dưới **`*error*` cục bộ** (M6c: `vl-catch-all-apply`
  nuốt lỗi sau `command`): `*error*` gọi `vla-EndUndoMark`, `(command-s "_.U")`, ghi `LISP_ERROR` với
  thông điệp lỗi, trả `*error*` cũ; thành công → `vla-EndUndoMark`, trả `*error*` cũ; trả
  `CMDECHO`; ghi `<base>.json.tmp` (`open … "w" "utf8"`), xoá `<base>.json` cũ nếu có, `vl-file-rename`;
  xoá job; `(princ)`.
  Object kết quả: `id`, `ok`, `protocol` (1), `version`, `product`, `dwgname`, `ms`, `logs`, và `result` hoặc `error` `{code, message}`.
- `;;; (cc:json x) -> string` — luật R6: `nil` → `null`, `T` → `true`, INT → số, REAL → `(rtos x 2 8)`,
  STR → chuỗi thoát `"` `\` và ký tự < 32 thành `\u00XX`, ENAME → handle (nhóm 5), PICKSET →
  `{"selection_count": n}`, VLA-OBJECT → `vla-get-Handle`, list mà **mọi phần tử là cons có car là chuỗi** → object, list khác → mảng,
  dotted pair không có khoá chuỗi → mảng 2 phần tử, kiểu khác → `vl-princ-to-string`.
- `;;; (cc:log x) -> x` — thêm vào `logs`.
- `;;; (cc:load path) -> T` — đọc file như job (cùng hàm đọc nội bộ `cc:-read-file`) rồi eval.
- `;;; (cc:hello) -> object` — `protocol`, `version`, `product`, `acadver`, `program`, `dwgname`, `dwgprefix`, `insunits`, `measurement`.

`check.ps1` (PowerShell 5.1, `$ErrorActionPreference = "Stop"`, dừng ở bước đỏ đầu tiên, thoát khác 0):
1. `uv run --directory mcp pytest -q` (tầng 1).
2. Có `acadlt.exe` đang chạy → in «Đóng mọi AutoCAD LT trước khi chạy check» và `exit 2`.
3. `Start-Process` `-Exe` (mặc định đường dẫn LT 2027) `/nologo /t acadltiso.dwt`, giữ pid; chờ tới
   khi `uv run --directory mcp python -c "import acad_bridge as b; b.run('(cc:hello)', <pid>)"` thành công,
   tối đa 120 s (M8: ≈ 7 s); quá hạn → in hộp thoại đang chặn, tắt LT, `exit 1`.
   Chờ bằng `mcp/lt_ctl.py ready` (tự đóng popup trial `AdskLicensingAgent.exe` trên LT này).
4. `$env:CC_TEST_PID = <pid>`; `uv run --directory mcp pytest -q -m lt`.
5. Luôn (finally) gửi `(command "_.QUIT" "_Y")` (M8b), chờ tiến trình thoát tối đa 30 s, quá thì `Stop-Process`.

`test_lt.py`: module-level `pytestmark = pytest.mark.lt`; fixture `pid` đọc `CC_TEST_PID`, thiếu →
`pytest.skip("chỉ chạy qua scripts/check.ps1")`; pid không thuộc `list_instances()` → `pytest.fail`.
Fixture autouse xoá sạch bản vẽ test trước mỗi test: `(command "_.ERASE" "_ALL" "")`.
Helper `run_ok(code, pid)` gọi `acad_bridge.run` và **assert `dwgname` có trong mọi kết quả** (Review Focus 3).

- [ ] **Step 1: test** (`test_lt.py`):
  - `test_hello`: `product` bắt đầu bằng `"AutoCAD"`, `protocol == 1`, `insunits == 4`.
  - `test_json_types`: `(list (cons "i" 1) (cons "r" 1.5) (cons "s" "Phòng \"ngủ\" \\ x") (cons "t" T) (cons "n" nil) (cons "p" '(1.0 2.0 0.0)))`
    → `{"i": 1, "r": 1.5, "s": "Phòng \"ngủ\" \\ x", "t": True, "n": None, "p": [1.0, 2.0, 0.0]}`.
  - `test_ename_becomes_handle`: `(entmakex '((0 . "LINE") (10 0.0 0.0 0.0) (11 100.0 0.0 0.0)))` → chuỗi hex không rỗng.
  - `test_logs`: `(cc:log 1) (cc:log "a") 7` → `logs == [1, "a"]`, `result == 7`.
  - `test_one_undo_removes_all`: job vẽ 3 entity; `send_text(hwnd, "_.U\n")`; đếm `(sslength (ssget "_X"))` → không có (nil).
  - `test_error_rolls_back`: `(entmakex <line>) (/ 1 0)` → `LISP_ERROR`; đếm vẫn 0.
  - `test_error_without_change_keeps_previous` (Review Focus 1): job A vẽ 1 LINE; job B `(/ 1 0)` → `LISP_ERROR`; đếm == 1.
  - `test_busy_command_keeps_owner_command`: `send_text("_.LINE\n0,0\n")` → `run` báo `BUSY_COMMAND` có `LINE`; `send_text("\n")`; đếm == 0.
  - `test_busy_dialog`: `send_text('(alert "cc-test")\n')` → `BUSY_DIALOG`; đóng đúng hộp thoại đó bằng `WM_CLOSE`.
  - `test_reads_comments_quotes_unicode` (Review Focus 5): code nhiều dòng có `; comment`, `"a;b"`, `"\"q\""`, `"Phòng ngủ"`, 2 000 dòng `(setq x 1)` → kết quả đúng.
  - `test_cc_load`: file tạm `(defun cc-test-f () "Phòng")` → `(cc:load "<path>") (cc-test-f)` → `"Phòng"`.
- [ ] **Step 2:** `scripts\check.ps1` → tầng 2 FAIL (chưa có `connector.lsp`).
- [ ] **Step 3:** viết `connector.lsp`, `check.ps1`; `docs/testing.md` ghi hai tầng, lệnh, kết quả khoẻ mạnh, luật M1–M8 đã áp.
- [ ] **Step 4:** `scripts\check.ps1` → `N passed` cả hai tầng.
- [ ] **Step 5:** `git commit -m "feat(C01): connector.lsp, check.ps1, test trong LT that"`.

### Task 5: Đọc bản vẽ (R7, R8)

**Files:** Create `lisp/cc-doc.lsp`; Modify `mcp/tests/test_lt.py`.

**Interfaces — Produces:**
- `;;; (cc:drawing-info limit) -> object` — `dwgname`, `path` (`DWGPREFIX`+tên), `titled` (`DWGTITLED` = 1),
  `modified` (`DBMOD` ≠ 0), `insunits`, `measurement`, `extmin`, `extmax`, `counts` (object loại→số, model space,
  `(410 . "Model")`), và `layers`, `blocks` (bỏ tên bắt đầu `*`), `textstyles`, `dimstyles`, `layouts`,
  mỗi cái `{"total": n, "items": [...]}` cắt ở `limit`. Layer item: `name`, `color` (|62|), `linetype`,
  `on` (62 > 0), `frozen` (70 bit 1), `locked` (70 bit 4).
- `;;; (cc:selection limit) -> object` — `{"total", "items"}` từ `(ssget "_I")` (không có → total 0):
  `type`, `handle`, `layer`, `color` (62 hoặc `"BYLAYER"`), `bbox` (`vla-GetBoundingBox` → `[[x,y,z],[x,y,z]]`),
  và khi áp dụng: `text` (nhóm 1 của TEXT/MTEXT), `block` + `attributes` (object tag→giá trị),
  `measurement` (nhóm 42 DIMENSION), `closed`/`length`/`area` (LWPOLYLINE, `vla-get-Length`/`vla-get-Area`).

- [ ] **Step 1: test:**
  - `test_drawing_info_lists_and_limit`: tạo layer `CC-TEST-A`, `CC-TEST-B` (`entmake` LAYER), 2 LINE trên A,
    1 TEXT → `(cc:drawing-info 1)`: `layers.total >= 3`, `len(layers.items) == 1`, `counts == {"LINE": 2, "TEXT": 1}`, `insunits == 4`.
  - `test_selection`: job A `(sssetfirst nil (ssget "_X" '((0 . "TEXT"))))` (luật M7) ; job B `(cc:selection 50)` →
    `total == 1`, `items[0].text == "Phòng ngủ"`, `items[0].layer`, `len(items[0].bbox) == 2`.
  - `test_selection_closed_pline_area`: LWPOLYLINE kín 4000×6000 → `area == 24000000.0`, `closed` True.
- [ ] **Step 2:** `check.ps1` → FAIL. **Step 3:** viết `cc-doc.lsp`. **Step 4:** `check.ps1` → PASS.
- [ ] **Step 5:** `git commit -m "feat(C01): cc:drawing-info, cc:selection"`.

### Task 6: MCP server, chụp màn hình, snippet, cấu hình (R1, R5, R7–R10)

**Files:** Create `mcp/server.py`, `mcp/screen.py`, `snippets/dem-block.lsp`, `mcp/tests/test_server.py`,
`.mcp.json`, `.claude/settings.json`; Modify `mcp/tests/test_lt.py`.

**Interfaces — Consumes:** `acad_bridge.*`, các dòng `;;; (cc:` trong `lisp/*.lsp`. **Produces:**
- `screen.capture(hwnd: int, width: int = 1024) -> bytes` — PNG; `width = min(width, 2048)`, giữ tỉ lệ;
  `is_minimized` → `AcadError("MINIMIZED", "AutoCAD đang thu nhỏ; mở cửa sổ lên rồi gọi lại")`. Chụp bằng
  `PrintWindow(hwnd, hdc, 2)` (`PW_RENDERFULLCONTENT`, M2) như `spike/shot.py`.
- `server.py` (`MCPServer("autocad")`), tool:
  - `list_autocad() -> list[dict]` — pid, exe, title, busy, minimized.
  - `get_drawing_info(limit: int = 50, pid: int | None = None) -> dict` — `run(f"(cc:drawing-info {limit})")["result"]` + `dwgname`.
  - `get_selection(limit: int = 50, pid: int | None = None) -> dict` — tương tự với `cc:selection`.
  - `screenshot(width: int = 1024, pid: int | None = None) -> Image`.
  - `run_lisp(code: str, interactive: bool = False, pid: int | None = None) -> dict` — `timeout = 300 if interactive else 30`;
    trả `{result, logs, dwgname, ms}`. Mô tả = `RUN_LISP_DOC` + danh sách `api_doc()`.
  - `run_snippet(name: str, args: dict | None = None, pid: int | None = None) -> dict` — code
    `"(setq args '" + lisp_literal(args or {}) + ")\n" + nội dung file`; tên ngoài `[a-z0-9][a-z0-9-]*` hoặc không có file → `NO_SNIPPET` kèm danh sách.
- `api_doc() -> str` — mọi dòng bắt đầu `;;; (cc:` trong `LISP_DIR/*.lsp`, bỏ `;;; `.
- `snippet_list() -> str` — `- <tên>: <các dòng ;; đầu file nối bằng dấu cách>`.
- `RUN_LISP_DOC` (chữ cố định, tiếng Việt), phải có đủ: chạy AutoLISP trong bản vẽ đang hoạt động, giá trị biểu thức cuối
  thành JSON (luật R6 tóm tắt: alist khoá chuỗi → object); một nhóm undo, lỗi thì bản vẽ trở về như cũ;
  **đọc `insunits` trước khi vẽ, không giả định mm**; không `UNDO`, `SAVE`, `QSAVE`, `SAVEAS`, không mở hộp
  thoại, không vòng lặp vô hạn; trả tóm tắt, không đổ cả bản vẽ; `interactive=True` khi code chờ chủ
  click/chọn/gõ — **báo chủ trước khi gọi**; job đã chạy thì không huỷ được; luôn kiểm `dwgname` trong kết quả;
  **kết thúc mọi lệnh đủ tham số, ưu tiên `command-s`/`entmake`/`vla-`** (lệnh bỏ dở làm LT treo chờ chủ, M6c');
  rủi ro M3: chủ đang gõ dở ở dòng lệnh thì chữ đó có thể thành lệnh.
- `snippets/dem-block.lsp`: đầu file `;; Đếm block reference theo tên trong model space.` / `;; args: (("prefix" . "D-")) lọc tên bắt đầu bằng prefix, bỏ trống = tất cả.`
  Trả object tên→số, cắt 50 tên, kèm `total`.
- `.mcp.json`: `{"mcpServers": {"autocad": {"command": "uv", "args": ["run", "--directory", "mcp", "python", "server.py"]}}}`.
- `.claude/settings.json`: `allow` `mcp__autocad__list_autocad`, `…get_drawing_info`, `…get_selection`, `…screenshot`, `…run_snippet`; `ask` `mcp__autocad__run_lisp`.

- [ ] **Step 1: test** (`test_server.py`, monkeypatch `acad_bridge.run`):
  - `test_api_doc_lists_cc_functions`: chứa `(cc:log`, `(cc:load`, `(cc:drawing-info`, `(cc:selection`.
  - `test_run_lisp_description`: mô tả tool `run_lisp` chứa `insunits` và `interactive` và `(cc:selection`.
  - `test_run_lisp_interactive_timeout`: `interactive=True` → `run` nhận `timeout=300`; mặc định 30.
  - `test_run_snippet_rejects_bad_name`: `"../x"` → `NO_SNIPPET`, message chứa `dem-block`.
  - `test_run_snippet_args_literal`: args `{"prefix": "D-\"x"}` → code bắt đầu `(setq args '(("prefix" . "D-\"x")))`.
  - `test_screenshot_minimized`: `is_minimized` True → `MINIMIZED`.
  - `test_settings_gate`: đọc `.claude/settings.json`: `run_lisp` trong `ask`, không trong `allow`.
  - Tầng 2 thêm `test_every_snippet_runs` (mọi `snippets/*.lsp`, args `{}` → ok) và `test_screenshot_png` (bytes bắt đầu `\x89PNG`, rộng ≤ 1024).
- [ ] **Step 2:** pytest → FAIL. **Step 3:** cài đặt. **Step 4:** `scripts\check.ps1` → PASS.
- [ ] **Step 5:** `git commit -m "feat(C01): MCP server autocad, screenshot, run_snippet"`.

### Task 7: Tài liệu, nghiệm thu tay, ROADMAP

**Files:** Create `README.md`, `CLAUDE.md`, `.claude/CLAUDE.md`, `docs/nghiem-thu.md`; Modify `milestone/ROADMAP.md`.

- [ ] **Step 1:** `README.md`: sơ đồ (copy từ spec), bảng thư mục, **cài một lần: thêm `<repo>\lisp\` vào
  Options › Files › Trusted Locations**, mở phiên Claude Code mới trong repo. `CLAUDE.md`: Commands
  (`scripts\check.ps1` ≈ <số đo> s, phải đóng LT trước), Conventions (Global Constraints ở trên),
  Architecture, «Things Claude gets wrong» (SDK `mcp` 2.x). `.claude/CLAUDE.md`: chép từ
  Sketchup-connector, thay SketchUp → AutoCAD, `.rbz` → không có build.
- [ ] **Step 2:** `docs/nghiem-thu.md`: bảng R1–R12 × (cách làm tay trong LT của chủ, kết quả, bằng chứng), mặc định «chưa có bằng chứng». Có các mục: hai LT mở → `PICK_PID`; chủ chọn đối tượng rồi hỏi Claude; Claude vẽ phòng 4000×6000 trong một `run_lisp` rồi một `U` xoá trọn; chủ đang dở `LINE` → `BUSY_COMMAND` và LINE còn nguyên; LT thu nhỏ → `MINIMIZED`; `interactive` với `getpoint`; skill giả nạp `.lsp` bằng `cc:load`.
- [ ] **Step 3:** `scripts\check.ps1` → xanh; dán output vào báo cáo.
- [ ] **Step 4:** ROADMAP thêm dòng `01 | ket-noi-toi-thieu | nghiệm thu | <ngày> | check.ps1 xanh (…); chờ chủ mở phiên mới + nghiệm thu tay`.
- [ ] **Step 5:** `git commit -m "docs(C01): README, CLAUDE.md, nghiem thu"`. Không push; chủ nghiệm thu tay rồi duyệt diff.

## Risks

- **M5/M6 hỏng** là rủi ro lớn nhất: `read` không nhận comment hoặc undo rỗng xoá việc của chủ. Đã có luật dự phòng ở Task 1; Task 4 không bắt đầu trước khi M5, M6 có kết quả.
- `PrintWindow` ra ảnh đen với viewport tăng tốc phần cứng (M2) → đổi sang `PNGOUT` (đi qua hàng đợi job, có thể chạm `DBMOD`).
- Bản TRIAL hết hạn trong ≈ 15 ngày; chủ đang mua license. Đổi license có thể bật hộp thoại lúc khởi động → `check.ps1` bước 3 báo đúng hộp thoại.
- `ERASE ALL` trong fixture chỉ an toàn vì `check.ps1` từ chối chạy khi có LT khác và test kiểm pid.
- Đã loại: socket kiểu SketchUp (LISP không có socket); Startup Suite/`acaddoc.lsp` (thêm bước cài, giữ bản cũ); thêm `jobs\` vào Trusted Locations (Areas #2).

## Proof

- `scripts\check.ps1`: tầng 1 `N passed` (bridge + server, LT giả), tầng 2 `N passed` trên LT 2027 thật do script tự mở và tự tắt; thoát 0. Dán output thật.
- `docs/nghiem-thu.md` đủ R1–R12, mỗi mục có bằng chứng hoặc ghi rõ «chưa có bằng chứng».
