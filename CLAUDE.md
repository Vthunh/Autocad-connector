# Autocad-connector

Cho Claude đọc và vẽ trên bản vẽ AutoCAD LT đang mở, qua MCP. Sơ đồ ở `README.md`.
Quy trình làm việc (SDLC) ở `.claude/CLAUDE.md`, không ở file này.

## Commands

- `scripts\check.ps1` — **lệnh kiểm duy nhất**: pytest tầng 1 (LT giả) → tự mở một AutoCAD LT →
  pytest tầng 2 trong LT đó → tắt LT. ≈ 30 s. **Phải đóng mọi AutoCAD LT trước** (tầng 2 xoá sạch
  bản vẽ). Khoẻ mạnh: hai dòng `N passed`, exit 0.
- `uv run --directory mcp pytest -q` — chỉ tầng 1, không cần AutoCAD.
- MCP server: `.mcp.json` (`uv run --directory mcp python server.py`), nạp khi mở phiên Claude Code;
  `run_lisp` luôn hỏi chủ (`.claude/settings.json`).

Chi tiết test, bẫy đã đo: `docs/testing.md`. Nghiệm thu tay: `docs/nghiem-thu.md`.

## Conventions

- Nhắm AutoCAD LT 2027; không gắn chết: nhận diện bản qua `PRODUCT`/`ACADVER`; LISP chỉ dùng hàm có
  trên cả LT lẫn full (không `vlax-create-object`, không 3D solid).
- **Repo chỉ lo kết nối**: không chứa tên layer, màu, template, block hay chuẩn công ty nào (repo public).
- LISP: mọi tên định nghĩa có tiền tố `cc:`; hàm công khai có **một dòng** `;;; (cc:ten args) -> kiểu : mô tả`.
  Mọi file `lisp/*.lsp` kết thúc bằng `(princ)`.
- **Bắt lỗi bằng `*error*`, không `vl-catch-all-apply` quanh code của Claude**: nó nuốt lỗi sau `(command …)`.
- **Không đổi sysvar quanh nhóm undo**; **job chỉ đọc gọi `run(..., undo=False)`** — nhóm undo rỗng vẫn
  được ghi, `U` của chủ sẽ lùi nó thay vì việc Claude vẽ.
- Không gửi Esc, không đóng hộp thoại của chủ, không lưu `.dwg`, không tắt SECURELOAD, không sửa
  `TRUSTEDPATHS`. Chỉ `lt_ctl.py` được đóng popup trial — và chỉ trên LT do `check.ps1` mở.
- **JSON object phải đánh dấu rõ bằng `(cc:obj alist)`**; mọi list khác (kể cả alist) ra mảng. Không đoán:
  luật đoán cũ từng nuốt mất dữ liệu khi khoá trùng.
- Đọc chữ bằng `cc:text`, không bằng nhóm 1 (còn mã MTEXT, chỉ đoạn cuối chữ dài, dim ghi đè).
- Kết quả trả Claude luôn có giới hạn (`limit` 50, cắt 20 000 ký tự, cả `result` lẫn `logs`).
- UNDO tắt hoặc chế độ One thì job vẽ bị từ chối (`UNDO_OFF`): không có nhóm undo thì `_.U` khi lỗi lùi
  mất việc của chủ. Connector không tự đổi `UNDOCTL`.
- Snippet bọc thân trong `((lambda (/ biến…) …))`: không rò biến toàn cục vào bản vẽ của chủ.
- Giao thức (job `.lsp` → kết quả `.json`, phiên bản `1`) là **một hợp đồng** giữa `mcp/` và `lisp/`:
  đổi thì sửa cả hai phía trong cùng commit.
- Số phiên bản một nguồn: `cc:*version*` trong `lisp/connector.lsp`. **Agent không tự tăng.**

## Architecture

- `lisp/connector.lsp` — `cc:run` (đọc job như dữ liệu, `*error*`, nhóm undo, ghi `.json` qua file tạm),
  `cc:json`, `cc:log`, `cc:load`, `cc:hello`, `cc:bool`.
- `lisp/cc-doc.lsp` — `cc:drawing-info`, `cc:selection`, `cc:text`, `cc:table`.
- `mcp/acad_bridge.py` — tìm cửa sổ, dò hộp thoại (`IsWindowEnabled`), ghi job, `WM_COPYDATA`, chờ, huỷ.
- `mcp/server.py` — 7 tool; mô tả `run_lisp` = luật + các dòng `;;; (cc:` (vai trò `{{types}}` của Code Mode).
- `snippets/` — LISP **chỉ đọc** cho `run_snippet`, chạy không hỏi quyền. Duyệt như code: ai sửa được
  thư mục này thì chạy được LISP trong AutoCAD của chủ.

## Verifying your work

Chạy `scripts\check.ps1` và dán output trước khi báo xong. Test fail thì sửa code, không sửa test.
Thứ chỉ kiểm được bằng tay ghi vào `docs/nghiem-thu.md`.

## Things Claude gets wrong

- (Lỗi lặp lại lần thứ hai thì ghi vào đây.)
- SDK `mcp` là 2.x: `from mcp.server.mcpserver import MCPServer, Image` — `FastMCP` của 1.x không còn.
- Ghi file có `\` (LISP, regex, chuỗi thoát) bằng Write/Edit, **không bằng heredoc bash**: heredoc
  từng nuốt `\\n` thành `\n`.
- Mở `acadlt.exe` với tham số `/t` từ Git Bash: MSYS đổi `/t` thành đường dẫn. Dùng PowerShell.
