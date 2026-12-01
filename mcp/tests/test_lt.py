"""Tầng 2: chạy qua chính cầu nối trên AutoCAD LT thật do scripts/check.ps1 tự mở.
Mỗi test xoá sạch bản vẽ của LT đó — không bao giờ chạy trên LT của chủ."""

import ctypes
import os
import time

import pytest

import acad_bridge as b

pytestmark = pytest.mark.lt

LINE = "(entmakex '((0 . \"LINE\") (10 0.0 0.0 0.0) (11 100.0 0.0 0.0)))"


@pytest.fixture(scope="module")
def inst():
    pid = os.environ.get("CC_TEST_PID")
    if not pid:
        pytest.skip("chỉ chạy qua scripts/check.ps1")
    found = [i for i in b.list_instances() if i["pid"] == int(pid)]
    if not found:
        pytest.fail(f"CC_TEST_PID={pid} không phải AutoCAD đang mở")
    return found[0]


def run_ok(inst, code, **kw):
    r = b.run(code, inst["pid"], **kw)
    assert r.get("dwgname"), r  # Review Focus 3: mọi kết quả phải báo bản vẽ
    return r


def count(inst):
    return run_ok(inst, '(if (ssget "_X") (sslength (ssget "_X")) 0)', undo=False)["result"]


def wait(cond, secs=5):
    t = time.monotonic()
    while time.monotonic() - t < secs:
        if cond():
            return True
        time.sleep(0.1)
    return False


@pytest.fixture(autouse=True)
def clean(inst):
    run_ok(inst, '(if (setq s (ssget "_X")) (command-s "_.ERASE" s ""))')


def test_hello(inst):
    h = run_ok(inst, "(cc:hello)")["result"]
    assert h["product"].startswith("AutoCAD") and h["protocol"] == 1 and h["insunits"] == 4


def test_json_types(inst):
    code = r"""(cc:obj (list (cons "i" 1) (cons "r" 1.5) (cons "s" "Phòng \"ngủ\" \\ x") (cons "t" T) (cons "n" nil) (cons "p" '(1.0 2.0 0.0))))"""
    assert run_ok(inst, code)["result"] == {"i": 1, "r": 1.5, "s": 'Phòng "ngủ" \\ x', "t": True, "n": None, "p": [1.0, 2.0, 0.0]}


def test_string_led_lists_stay_arrays(inst):
    """C03 #1: list mở đầu bằng chuỗi từng bị đoán thành object, khoá trùng bị nuốt (24 text còn 2)."""
    code = '(list (list "TEXT" "a") (list "TEXT" "b") (list "MTEXT" "c"))'
    assert run_ok(inst, code)["result"] == [["TEXT", "a"], ["TEXT", "b"], ["MTEXT", "c"]]
    assert run_ok(inst, "(list (cons \"k\" 1))")["result"] == [["k", 1]]  # cặp chấm → mảng 2 phần tử


def test_obj_nested(inst):
    code = '(cc:obj (list (cons "a" (cc:obj (list (cons "b" 2)))) (cons "l" (list (cc:obj (list (cons "x" 1))) (cc:obj nil)))))'
    assert run_ok(inst, code)["result"] == {"a": {"b": 2}, "l": [{"x": 1}, {}]}


def test_ename_becomes_handle(inst):
    h = run_ok(inst, LINE)["result"]
    assert isinstance(h, str) and h and int(h, 16) > 0


def test_logs(inst):
    r = run_ok(inst, '(cc:log 1) (cc:log "a") 7')
    assert r["logs"] == [1, "a"] and r["result"] == 7


def test_one_undo_removes_all(inst):
    run_ok(inst, f"{LINE} {LINE} {LINE}")
    assert count(inst) == 3
    b.send_text(inst["hwnd"], "_.U\n")
    assert count(inst) == 0


def test_reads_after_draw_keep_one_undo(inst):
    """Claude đọc lại sau khi vẽ: U của chủ vẫn phải xoá trọn việc vẽ, không lùi nhóm rỗng."""
    run_ok(inst, f"{LINE} {LINE}")
    assert count(inst) == 2 and count(inst) == 2
    run_ok(inst, "(cc:hello)", undo=False)
    b.send_text(inst["hwnd"], "_.U\n")
    assert count(inst) == 0


def test_error_rolls_back(inst):
    with pytest.raises(b.AcadError) as e:
        b.run(f"{LINE} (/ 1 0)", inst["pid"])
    assert e.value.code == "LISP_ERROR" and "divide by zero" in str(e.value)
    assert count(inst) == 0


def test_error_after_command_rolls_back(inst):
    """M6c: lỗi sau (command ...) phải được báo, không bị nuốt."""
    with pytest.raises(b.AcadError) as e:
        b.run('(command "_.LINE" "0,0" "10,0" "") (/ 1 0)', inst["pid"])
    assert e.value.code == "LISP_ERROR"
    assert count(inst) == 0


def test_error_without_change_keeps_previous(inst):
    """Review Focus 1: job lỗi khi chưa đổi gì không được lùi mất việc trước đó."""
    run_ok(inst, LINE)
    with pytest.raises(b.AcadError):
        b.run("(/ 1 0)", inst["pid"])
    assert count(inst) == 1


def test_busy_command_keeps_owner_command(inst):
    b.send_text(inst["hwnd"], "_.LINE\n0,0\n")
    with pytest.raises(b.AcadError) as e:
        b.run("(+ 1 2)", inst["pid"])
    assert e.value.code == "BUSY_COMMAND" and "LINE" in str(e.value)
    b.send_text(inst["hwnd"], "\n")
    assert count(inst) == 0


def test_busy_dialog(inst):
    b.send_text(inst["hwnd"], '(alert "cc-test")\n')
    assert wait(lambda: b.busy_dialog(inst["hwnd"])), "alert không mở"
    try:
        with pytest.raises(b.AcadError) as e:
            b.run("(+ 1 2)", inst["pid"])
        assert e.value.code == "BUSY_DIALOG"
    finally:
        close_alerts(inst["pid"])
        assert wait(lambda: b.is_enabled(inst["hwnd"]))


def close_alerts(pid):
    """WM_CLOSE mọi hộp thoại #32770 của LT test. Không lọc theo IsWindowVisible: alert hiện
    trễ vài trăm ms sau khi cửa sổ chính đã bị vô hiệu."""
    user32 = ctypes.windll.user32

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(h, _):
        p, cls = ctypes.c_ulong(), ctypes.create_unicode_buffer(64)
        user32.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(p))
        user32.GetClassNameW(ctypes.c_void_p(h), cls, 64)
        if p.value == pid and cls.value == "#32770":
            user32.PostMessageW(ctypes.c_void_p(h), 0x0010, 0, 0)  # WM_CLOSE
        return True

    user32.EnumWindows(cb, 0)


def test_reads_comments_quotes_unicode(inst):
    """Review Focus 5."""
    code = "\n".join([
        "; comment đầu dòng",
        "(setq a (strcat \"a;b\" \"\\\"q\\\"\")) ; comment cuối dòng",
        *["(setq x 1)"] * 2000,
        "(list a \"Phòng ngủ\" x)",
    ])
    assert run_ok(inst, code)["result"] == ['a;b"q"', "Phòng ngủ", 1]


def test_bool_is_json_false(inst):
    assert run_ok(inst, '(cc:obj (list (cons "y" (cc:bool 1)) (cons "n" (cc:bool nil))))')["result"] == {"y": True, "n": False}


# ---- Đọc bản vẽ (Task 5) ----

LAYER = ("(entmake '((0 . \"LAYER\") (100 . \"AcDbSymbolTableRecord\") (100 . \"AcDbLayerTableRecord\")"
         " (2 . \"{}\") (70 . 0) (62 . 1) (6 . \"Continuous\")))")
TEXT = "(entmakex '((0 . \"TEXT\") (8 . \"0\") (10 0.0 0.0 0.0) (40 . 250.0) (1 . \"Phòng ngủ\")))"


def test_drawing_info_lists_and_limit(inst):
    line_a = "(entmakex '((0 . \"LINE\") (8 . \"CC-TEST-A\") (10 0.0 0.0 0.0) (11 100.0 0.0 0.0)))"
    run_ok(inst, f"{LAYER.format('CC-TEST-A')} {LAYER.format('CC-TEST-B')} {line_a} {line_a} {TEXT}")
    info = run_ok(inst, "(cc:drawing-info 1)", undo=False)["result"]
    assert info["layers"]["total"] >= 3 and len(info["layers"]["items"]) == 1
    assert info["counts"] == {"LINE": 2, "TEXT": 1}
    assert info["insunits"] == 4 and info["dwgname"].endswith(".dwg")
    layer = info["layers"]["items"][0]
    assert set(layer) == {"name", "color", "linetype", "on", "frozen", "locked"} and layer["frozen"] is False
    for key in ("blocks", "textstyles", "dimstyles", "layouts"):
        assert "total" in info[key], key


def test_selection(inst):
    run_ok(inst, TEXT)
    run_ok(inst, "(sssetfirst nil (ssget \"_X\" '((0 . \"TEXT\"))))")
    sel = run_ok(inst, "(cc:selection 50)", undo=False)["result"]
    assert sel["total"] == 1
    item = sel["items"][0]
    assert item["type"] == "TEXT" and item["text"] == "Phòng ngủ" and item["layer"] == "0"
    assert len(item["bbox"]) == 2 and len(item["bbox"][0]) == 3


def test_selection_closed_pline_area(inst):
    run_ok(inst, "(entmakex '((0 . \"LWPOLYLINE\") (100 . \"AcDbEntity\") (100 . \"AcDbPolyline\") (90 . 4) (70 . 1)"
                 " (10 0.0 0.0) (10 4000.0 0.0) (10 4000.0 6000.0) (10 0.0 6000.0)))")
    run_ok(inst, "(sssetfirst nil (ssget \"_X\"))")
    item = run_ok(inst, "(cc:selection 50)", undo=False)["result"]["items"][0]
    assert item["closed"] is True and item["area"] == 24000000.0 and item["length"] == 20000.0


def test_every_snippet_runs(inst):
    import server
    names = [p.stem for p in server.SNIPPETS_DIR.glob("*.lsp")]
    assert names
    for name in names:
        r = server.run_snippet(name, {}, inst["pid"])
        assert r["dwgname"], name


def test_dem_block_counts_by_prefix(inst):
    import server
    blk = ("(entmake '((0 . \"BLOCK\") (2 . \"D-900\") (70 . 0) (10 0.0 0.0 0.0)))"
           " (entmake '((0 . \"LINE\") (10 0.0 0.0 0.0) (11 900.0 0.0 0.0)))"
           " (entmake '((0 . \"ENDBLK\")))")
    ins = "(entmakex '((0 . \"INSERT\") (2 . \"D-900\") (10 {} 0.0 0.0)))"
    run_ok(inst, f"(if (not (tblsearch \"BLOCK\" \"D-900\")) (progn {blk})) {ins.format('0.0')} {ins.format('2000.0')}")
    r = server.run_snippet("dem-block", {"prefix": "D-"}, inst["pid"])["result"]
    assert r["refs"] == 2 and r["blocks"] == {"D-900": 2}
    # C02 #6: tên block AutoCAD không phân biệt hoa thường, prefix cũng vậy; không rò biến toàn cục
    assert server.run_snippet("dem-block", {"prefix": "d-"}, inst["pid"])["result"]["refs"] == 2
    assert run_ok(inst, "(or pre out refs)", undo=False)["result"] is None


def test_undo_one_refuses_drawing(inst):
    """C02 #1: UNDO chế độ One thì một U không lùi trọn được → từ chối vẽ, vẫn cho đọc."""
    b.send_text(inst["hwnd"], "_.UNDO\n_Control\n_One\n")
    try:
        with pytest.raises(b.AcadError) as e:
            b.run(LINE, inst["pid"])
        assert e.value.code == "UNDO_OFF"
        assert count(inst) == 0
    finally:
        b.send_text(inst["hwnd"], "_.UNDO\n_Control\n_All\n")
    run_ok(inst, LINE)
    assert count(inst) == 1


def test_big_list_result(inst):
    """C02 #3: danh sách 20 000 phần tử ghép được (apply 'strcat) và bị Python cắt."""
    import json
    r = run_ok(inst, "(setq l nil) (repeat 20000 (setq l (cons 123456 l))) l", undo=False, timeout=120)
    assert r["result"]["truncated"] is True and r["result"]["chars"] == len(json.dumps([123456] * 20000))


def test_screenshot_png(inst):
    import io

    from PIL import Image

    import screen
    data = screen.capture(inst["hwnd"], 1024)
    assert data[:4] == b"\x89PNG" and Image.open(io.BytesIO(data)).width <= 1024


def test_extra_paren_is_error(inst):
    """I-1: thừa ')' làm `read` bỏ im lặng phần code sau — phải báo lỗi, không báo ok."""
    with pytest.raises(b.AcadError) as e:
        b.run(f"(setq a 1)) {LINE}", inst["pid"])
    assert e.value.code == "LISP_ERROR" and ")" in str(e.value)
    assert count(inst) == 0


def test_vla_object_without_handle(inst):
    """I-5: kết quả là đối tượng VLA không có Handle (Application) không được làm treo trả lời."""
    r = run_ok(inst, "(vlax-get-acad-object)", timeout=10)["result"]
    assert isinstance(r, str) and "VLA-OBJECT" in r


def test_cc_load(inst, tmp_path):
    f = tmp_path / "skill.lsp"
    f.write_text('; thư viện giả của skill\n(defun cc-test-f () "Phòng")\n', encoding="utf-8")
    path = str(f).replace("\\", "/")
    assert run_ok(inst, f'(cc:load "{path}") (cc-test-f)')["result"] == "Phòng"
