# Autocad-connector

Cho Claude đọc và vẽ trực tiếp trên bản vẽ AutoCAD **LT** đang mở, qua MCP. Claude viết **một
chương trình AutoLISP** cho trọn việc (kiểu [Code Mode](https://developers.cloudflare.com/agents/tools/codemode/)),
AutoCAD chạy, Claude nhận kết quả gọn. Một `U` trong AutoCAD xoá trọn việc Claude vừa vẽ.

```
Claude Code ─MCP/stdio─> mcp/ (Python) ─WM_COPYDATA "(load …)(cc:run …)"─> acadlt.exe ─ lisp/ (Trusted Location)
                             │ ghi  jobs\<id>.lsp  ─────────── đọc như dữ liệu ──────────┤
                             └ đọc  jobs\<id>.json <─ ghi .tmp rồi đổi tên ──────────────┘
```

AutoCAD LT không có .NET, ObjectARX, VBA hay COM cho chương trình ngoài; cửa duy nhất là AutoLISP
(có trong LT từ 2024). Python gõ một chuỗi ngắn vào dòng lệnh qua `WM_COPYDATA`; LISP đọc job
`jobs\<id>.lsp`, chạy trong một nhóm undo, ghi `jobs\<id>.json`. `jobs\` =
`%LOCALAPPDATA%\autocad-connector\jobs\`.

## Cài một lần

1. AutoCAD LT: `OPTIONS` › **Files** › **Trusted Locations** › **Add** thư mục `lisp\` của repo này
   (vd. `E:\AI\Antigravity\projects\Autocad-connector\lisp`). Không có bước này, mọi lần gọi bị
   SECURELOAD chặn bằng hộp thoại. Connector **không** tự sửa `TRUSTEDPATHS` hay tắt `SECURELOAD`.
2. Mở phiên Claude Code **mới** trong repo (nạp `.mcp.json`), duyệt server `autocad` khi được hỏi.
   Cần `uv`.

## Tool

| Tool | Hỏi quyền | Việc |
|---|---|---|
| `list_autocad` | không | AutoCAD đang mở: pid, tiêu đề, hộp thoại đang chặn, thu nhỏ |
| `get_drawing_info` | không | đơn vị, layer, block, xref, style, số đối tượng theo loại (cắt `limit`, lật trang `offset`, lọc tên `match`) |
| `get_selection` | không | đối tượng chủ đang chọn: loại, layer, bbox, chữ thuần, chữ ghi đè của dim, block động + tham số, thuộc tính, diện tích hatch/polyline, ô table… |
| `screenshot` | không | ảnh cửa sổ AutoCAD (chạy được khi bị che; thu nhỏ thì báo lỗi) |
| `run_snippet` | không | đoạn LISP chỉ đọc lưu sẵn trong `snippets/` |
| `read_lisp` | **có** | chương trình AutoLISP chỉ để đọc; không tạo nhóm undo |
| `run_lisp` | **có** | chương trình AutoLISP tuỳ ý; một nhóm undo; `interactive=True` khi chờ chủ click |

Chuẩn layer, màu, template, block của từng công ty **không** nằm ở repo này: chúng nằm trong skill
riêng (vd. `ZMA-ISO-Autocad` trong `vthunh-claude-kit`), nạp thư viện LISP của skill bằng
`(cc:load "…/zma.lsp")` trong `run_lisp`.

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `lisp/` | LISP chạy trong AutoCAD (Trusted Location): `connector.lsp` (job, JSON, undo), `cc-doc.lsp` (đọc bản vẽ). Dòng `;;; (cc:…` là tài liệu API đưa vào mô tả `run_lisp` |
| `snippets/` | đoạn LISP chỉ đọc, chạy không hỏi quyền — duyệt như code |
| `mcp/` | MCP server Python: `server.py` (tool), `acad_bridge.py` (cửa sổ, job), `screen.py` (chụp), `lt_ctl.py` (cho `check.ps1`) |
| `scripts/check.ps1` | lệnh kiểm duy nhất |
| `docs/` | `testing.md` (hai tầng test, bẫy đã đo), `nghiem-thu.md` (nghiệm thu tay) |
| `milestone/` | intent → spec → plan, mỗi change một thư mục; quy trình ở `.claude/CLAUDE.md` |

Hỗ trợ: AutoCAD LT 2027 (đã test); AutoCAD full nhận diện được (`acad.exe`) nhưng chưa test.
