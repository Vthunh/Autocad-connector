"""MCP server: cho Claude đọc và vẽ trên bản vẽ AutoCAD đang mở (qua acad_bridge)."""

import re

from mcp.server.mcpserver import Image, MCPServer

import acad_bridge as b
import screen

mcp = MCPServer("autocad")
SNIPPETS_DIR = b.REPO / "snippets"
SNIPPET_NAME = re.compile(r"[a-z0-9][a-z0-9-]*")

RUN_LISP_DOC = """\
Chạy một chương trình AutoLISP trong bản vẽ ĐANG HOẠT ĐỘNG của AutoCAD (LT hoặc full). Viết trọn việc
trong MỘT lần gọi (vòng lặp, tính toán, nhiều đối tượng) thay vì nhiều lần gọi lẻ.

Kết quả: giá trị biểu thức cuối thành JSON — số, chuỗi, T→true, nil→null, (cc:bool x)→true/false,
ename→handle, MỌI list (kể cả alist) → mảng. Muốn object thì đánh dấu rõ:
(cc:obj (list (cons "ten" v) (cons "dien_tich" a))) → {"ten": v, "dien_tich": a}. Kèm logs (cc:log), dwgname, ms.
Kết quả quá 20 000 ký tự bị cắt: trả tóm tắt (đếm, tổng, vài mẫu), đừng đổ cả bản vẽ.

Đọc chữ bằng (cc:text e), KHÔNG bằng (cdr (assoc 1 (entget e))): nhóm 1 còn mã định dạng MTEXT, chỉ là
đoạn cuối của chữ dài, và dim có chữ ghi đè thì số đo (nhóm 42) khác chữ đang hiển thị.

Hoàn tác: mọi thay đổi nằm trong MỘT nhóm undo — chủ bấm U một lần là xoá trọn. Lỗi giữa chừng thì
bản vẽ tự trở về như trước và tool báo LISP_ERROR. Mỗi lần gọi là một nhóm undo kể cả khi chỉ đọc:
chỉ cần đọc thì dùng get_drawing_info / get_selection / run_snippet / read_lisp (không tạo nhóm undo).

Luật:
- ĐỌC ĐƠN VỊ TRƯỚC KHI VẼ: (getvar "INSUNITS") / insunits trong get_drawing_info (4 = mm, 1 = inch,
  6 = m). Không giả định mm.
- Kết thúc mọi lệnh đủ tham số; ưu tiên entmake / vla- / command-s. (command ...) bỏ dở làm AutoCAD
  treo chờ chủ nhập và chặn mọi lần gọi sau.
- Không đặt hay định nghĩa *error* (bị từ chối BAD_JOB): connector dùng nó để lùi bản vẽ khi lỗi.
- UNDO_OFF: bản vẽ đang tắt UNDO hoặc để chế độ One — connector không vẽ được; báo chủ bật lại
  (UNDO > Control > All), đừng tự đổi. Đọc vẫn chạy.
- Không UNDO, U, SAVE, QSAVE, SAVEAS, không mở hộp thoại (alert, getfiled), không vòng lặp vô hạn
  (AutoCAD đứng hình; thời hạn 30 s chỉ ở phía MCP, không dừng được LISP đang chạy).
- interactive=True khi code chờ chủ click/chọn/gõ (getpoint, entsel, ssget không lọc...): thời hạn
  300 s. BÁO CHỦ TRƯỚC khi gọi, nói rõ chủ cần làm gì trong AutoCAD.
- Job đã chạy thì không huỷ được: TIMEOUT kèm «không gửi lại» nghĩa là AutoCAD vẫn đang chạy nó —
  đừng gửi lại (sẽ vẽ hai lần).
- Luôn kiểm dwgname trong kết quả: chủ có thể đã chuyển sang bản vẽ khác.
- Rủi ro đã biết: nếu chủ đang gõ dở ở dòng lệnh, chữ đó có thể được autocomplete thành lệnh khi
  job tới. Báo chủ nếu kết quả lạ (BUSY_COMMAND với lệnh chủ không gọi).
- Chuẩn layer, màu, block của công ty nằm trong skill riêng; thư viện LISP của skill nạp bằng
  (cc:load "đường/dẫn.lsp").

Hàm có sẵn (namespace cc:):
"""


def api_doc() -> str:
    """Các dòng `;;; (cc:...` trong lisp/*.lsp: tài liệu API đưa vào mô tả run_lisp."""
    lines = []
    for p in sorted(b.LISP_DIR.glob("*.lsp")):
        lines += [ln[4:].rstrip() for ln in p.read_text(encoding="utf-8").splitlines() if ln.startswith(";;; (cc:")]
    return "\n".join(lines)


def snippet_header(path) -> str:
    lines = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith(";;"):
            break
        lines.append(line.lstrip("; ").rstrip())
    return " ".join(lines)


def snippet_list() -> str:
    return "\n".join(f"- {p.stem}: {snippet_header(p)}" for p in sorted(SNIPPETS_DIR.glob("*.lsp")))


def _reply(r: dict) -> dict:
    return {"result": r.get("result"), "logs": r.get("logs") or [], "dwgname": r.get("dwgname"), "ms": r.get("ms")}


@mcp.tool()
def list_autocad() -> list[dict]:
    """Liệt kê các AutoCAD đang mở: pid, exe, tiêu đề cửa sổ (có tên bản vẽ), busy (hộp thoại đang
    chặn), minimized. Có nhiều AutoCAD thì truyền pid cho các tool khác."""
    keys = ("pid", "exe", "title", "busy", "minimized")
    return [{k: i[k] for k in keys} for i in b.list_instances()]


@mcp.tool()
def get_drawing_info(limit: int = 50, offset: int = 0, match: str = "*", pid: int | None = None) -> dict:
    """Tóm tắt bản vẽ đang hoạt động: tên/đường dẫn, đã lưu chưa, đơn vị (insunits: 4 = mm), extents,
    số đối tượng theo loại trong model space, layer (màu, linetype, bật/tắt/đóng băng/khoá), block,
    xref (đường dẫn, đã nạp chưa), text style, dim style, layout. Mỗi danh sách cắt ở `limit` kèm `total`;
    `offset` để lật trang; `match` lọc tên theo mẫu wildcard AutoCAD, không phân biệt hoa thường
    (vd. "A-*", "*DOOR*"); total tính sau lọc. Không tạo nhóm undo."""
    r = b.run(f"(cc:drawing-info {int(limit)} {int(offset)} {b.lisp_literal(str(match))})", pid, undo=False)
    return {**r["result"], "dwgname": r["dwgname"]}


@mcp.tool()
def get_selection(limit: int = 50, pid: int | None = None) -> dict:
    """Các đối tượng chủ đang chọn trong AutoCAD (tối đa `limit`, kèm `total`): loại, handle, layer,
    màu, bbox; thêm nội dung text, tên block + thuộc tính, giá trị dim, chiều dài/diện tích polyline
    kín. Không tạo nhóm undo."""
    r = b.run(f"(cc:selection {int(limit)})", pid, undo=False)
    return {**r["result"], "dwgname": r["dwgname"]}


@mcp.tool()
def screenshot(width: int = 1024, pid: int | None = None) -> Image:
    """Chụp cửa sổ AutoCAD (kể cả khi bị cửa sổ khác che), trả ảnh PNG. width tối đa 2048.
    AutoCAD đang thu nhỏ thì báo MINIMIZED — không tự bật cửa sổ lên."""
    return Image(data=screen.capture(b.pick(b.list_instances(), pid)["hwnd"], width), format="png")


@mcp.tool(description=RUN_LISP_DOC + api_doc())
def run_lisp(code: str, interactive: bool = False, pid: int | None = None) -> dict:
    return _reply(b.run(code, pid, timeout=300 if interactive else 30))


@mcp.tool(description=(
    "Như run_lisp nhưng CHỈ ĐỌC: dùng khi cần đọc bản vẽ bằng code (lọc theo layer/loại, tính tổng diện tích,\n"
    "liệt kê chữ...) mà get_drawing_info / get_selection / run_snippet không đủ. KHÔNG tạo nhóm undo, nên\n"
    "TUYỆT ĐỐI không sửa bản vẽ ở đây (entmake, entmod, command, vla-put..., vla-Add..., vla-Delete):\n"
    "thay đổi sẽ không gộp được, chủ phải U từng bước. Muốn sửa thì dùng run_lisp. Mọi luật và hàm cc: của\n"
    "run_lisp áp dụng ở đây.\nHàm có sẵn (namespace cc:):\n" + api_doc()
))
def read_lisp(code: str, pid: int | None = None) -> dict:
    return _reply(b.run(code, pid, undo=False))


@mcp.tool(description=(
    "Chạy một đoạn AutoLISP lưu sẵn trong repo (snippets/, chủ đã duyệt), CHỈ ĐỌC bản vẽ, không hỏi quyền,\n"
    "không tạo nhóm undo. Ưu tiên tool này hơn run_lisp khi có snippet trả lời được. args: object tham số\n"
    "(thành alist `args` trong LISP).\nSnippet hiện có:\n" + snippet_list()
))
def run_snippet(name: str, args: dict | None = None, pid: int | None = None) -> dict:
    path = SNIPPETS_DIR / f"{name}.lsp"
    if not SNIPPET_NAME.fullmatch(name) or not path.is_file():
        raise b.AcadError("NO_SNIPPET", f"Không có snippet '{name}'. Hiện có:\n{snippet_list()}")
    code = f"(setq args '{b.lisp_literal(args or {})})\n" + path.read_text(encoding="utf-8")
    return _reply(b.run(code, pid, undo=False))


if __name__ == "__main__":
    mcp.run()
