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


MTEXT = ("(entmakex (list '(0 . \"MTEXT\") '(100 . \"AcDbEntity\") '(100 . \"AcDbMText\")"
         " '(10 0.0 0.0 0.0) '(40 . 250.0) '(41 . 0.0) (cons 1 {})))")


def test_text_strips_mtext_codes(inst):
    """C03 #4: chữ thuần, bỏ mã định dạng (mẫu lấy từ bản vẽ thật 2026.04.14_HP2.dwg)."""
    cases = {
        r'"\\pxqc;{\\fArial|b1|i0|c0|p34;NT3 - PHẦN PHỐI CẢNH}"': "NT3 - PHẦN PHỐI CẢNH",
        r'"A\\PB"': "A\nB",
        r'"{\\H1.5x;\\LTo} \\S1/2; \\\\ \\{x\\}"': "To 1/2 \\ {x}",
        r'"45\\U+00B0"': "45°",
    }
    for lisp, want in cases.items():
        assert run_ok(inst, f"(cc:text {MTEXT.format(lisp)})")["result"] == want, lisp
    long = "CHỮ DÀI " * 80  # 640 ký tự: entget chỉ cho đoạn cuối ở nhóm 1
    code = f'(setq e {MTEXT.format(chr(34) + "x" + chr(34))}) (vla-put-TextString (vlax-ename->vla-object e) "{long}") (cc:text e)'
    assert run_ok(inst, code)["result"] == long
    text = "(entmakex '((0 . \"TEXT\") (10 0.0 0.0 0.0) (40 . 250.0) (1 . \"45%%d %%c600 %%p5\")))"
    assert run_ok(inst, f"(cc:text {text})")["result"] == "45° Ø600 ±5"


def test_text_dim_override(inst):
    """C03 #2: dim ghi đè chữ (đo 1000, ghi «40») — cc:text phải ra chữ đang hiển thị."""
    dim = '(command-s "_.DIMLINEAR" "0,0" "1000,0" "500,500") (setq e (entlast))'
    r = run_ok(inst, f'{dim} (list (cc:text e) (progn (vla-put-TextOverride (vlax-ename->vla-object e) "40") (cc:text e)))')
    assert r["result"] == [None, "40"]
    r = run_ok(inst, f'{dim} (vla-put-TextOverride (vlax-ename->vla-object e) "<> mm") (cc:text e)')
    assert r["result"].startswith("1000") and r["result"].endswith(" mm")


def test_selection_more_fields(inst):
    """C03 #2–#5: get_selection đủ trường cho hatch, table, multileader, circle, dim ghi đè, block có thuộc tính."""
    make = r"""
(setq ms (vla-get-ModelSpace (vla-get-ActiveDocument (vlax-get-acad-object))))
(setq pl (vlax-ename->vla-object (entmakex '((0 . "LWPOLYLINE") (100 . "AcDbEntity") (100 . "AcDbPolyline")
          (90 . 4) (70 . 1) (10 0.0 0.0) (10 4000.0 0.0) (10 4000.0 6000.0) (10 0.0 6000.0)))))
(setq h (vla-AddHatch ms 1 "SOLID" :vlax-true))
(vla-AppendOuterLoop h (vlax-make-variant (vlax-safearray-fill (vlax-make-safearray vlax-vbObject '(0 . 0)) (list pl))))
(vla-Evaluate h)
(setq tb (vla-AddTable ms (vlax-3d-point 0.0 -3000.0 0.0) 3 2 500.0 2000.0))
(vla-SetText tb 1 0 "KÝ HIỆU") (vla-SetText tb 1 1 "{\\LHỆ TỦ BẾP}")
(setq ml (vla-AddMLeader ms (vlax-make-variant (vlax-safearray-fill (vlax-make-safearray vlax-vbDouble '(0 . 5))
          '(0.0 0.0 0.0 500.0 500.0 0.0))) 0))
(vla-put-TextString ml "GHẾ SOFA F.01")
(entmakex '((0 . "CIRCLE") (10 9000.0 0.0 0.0) (40 . 100.0)))
(command-s "_.DIMLINEAR" "0,0" "1000,0" "500,-500")
(vla-put-TextOverride (vlax-ename->vla-object (entlast)) "40")
(if (not (tblsearch "BLOCK" "CC-TAG"))
  (progn (entmake '((0 . "BLOCK") (2 . "CC-TAG") (70 . 2) (10 0.0 0.0 0.0)))
         (entmake '((0 . "ATTDEF") (10 0.0 0.0 0.0) (40 . 100.0) (1 . "D1") (3 . "Ma") (2 . "MA") (70 . 0)))
         (entmake '((0 . "ENDBLK")))))
(vla-InsertBlock ms (vlax-3d-point 9000.0 3000.0 0.0) "CC-TAG" 1.0 1.0 1.0 0.0)
"""
    run_ok(inst, make)
    run_ok(inst, '(sssetfirst nil (ssget "_X"))')
    items = {i["type"]: i for i in run_ok(inst, "(cc:selection 50)", undo=False)["result"]["items"]}
    assert items["HATCH"]["pattern"] == "SOLID" and items["HATCH"]["area"] == 24000000.0
    assert items["ACAD_TABLE"]["rows"] == 3 and items["ACAD_TABLE"]["columns"] == 2
    assert items["ACAD_TABLE"]["cells"][1] == ["KÝ HIỆU", "HỆ TỦ BẾP"]
    assert items["MULTILEADER"]["text"] == "GHẾ SOFA F.01"
    assert round(items["CIRCLE"]["area"]) == 31416 and round(items["CIRCLE"]["length"]) == 628
    assert items["DIMENSION"]["measurement"] == 1000.0 and items["DIMENSION"]["text"] == "40"
    ins = items["INSERT"]
    assert ins["block"] == "CC-TAG" and ins["name"] == "CC-TAG" and ins["attributes"] == {"MA": "D1"}


def test_bool_is_json_false(inst):
    assert run_ok(inst, '(cc:obj (list (cons "y" (cc:bool 1)) (cons "n" (cc:bool nil))))')["result"] == {"y": True, "n": False}


# ---- Đọc bản vẽ (Task 5) ----

LAYER = ("(entmake '((0 . \"LAYER\") (100 . \"AcDbSymbolTableRecord\") (100 . \"AcDbLayerTableRecord\")"
         " (2 . \"{}\") (70 . 0) (62 . 1) (6 . \"Continuous\")))")
TEXT = "(entmakex '((0 . \"TEXT\") (8 . \"0\") (10 0.0 0.0 0.0) (40 . 250.0) (1 . \"Phòng ngủ\")))"


def test_drawing_info_lists_and_limit(inst):
    line_a = "(entmakex '((0 . \"LINE\") (8 . \"CC-TEST-A\") (10 0.0 0.0 0.0) (11 100.0 0.0 0.0)))"
    run_ok(inst, f"{LAYER.format('CC-TEST-A')} {LAYER.format('CC-TEST-B')} {line_a} {line_a} {TEXT}")
    info = run_ok(inst, '(cc:drawing-info 1 0 "*")', undo=False)["result"]
    assert info["layers"]["total"] >= 3 and len(info["layers"]["items"]) == 1
    assert info["counts"] == {"LINE": 2, "TEXT": 1}
    assert info["insunits"] == 4 and info["dwgname"].endswith(".dwg")
    layer = info["layers"]["items"][0]
    assert set(layer) == {"name", "color", "linetype", "on", "frozen", "locked"} and layer["frozen"] is False
    for key in ("blocks", "textstyles", "dimstyles", "layouts", "xrefs"):
        assert "total" in info[key], key


def test_drawing_info_offset_match(inst):
    """C03 #6: lọc theo tên (wcmatch, không phân biệt hoa thường) và lật trang; total tính sau lọc."""
    run_ok(inst, f"{LAYER.format('CC-TEST-A')} {LAYER.format('CC-TEST-B')}")
    info = run_ok(inst, '(cc:drawing-info 50 0 "cc-test-*")', undo=False)["result"]
    assert [l["name"] for l in info["layers"]["items"]] == ["CC-TEST-A", "CC-TEST-B"] and info["layers"]["total"] == 2
    page2 = run_ok(inst, '(cc:drawing-info 1 1 "cc-test-*")', undo=False)["result"]["layers"]
    assert page2["total"] == 2 and [l["name"] for l in page2["items"]] == ["CC-TEST-B"]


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
