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
    code = r"""(list (cons "i" 1) (cons "r" 1.5) (cons "s" "Phòng \"ngủ\" \\ x") (cons "t" T) (cons "n" nil) (cons "p" '(1.0 2.0 0.0)))"""
    assert run_ok(inst, code)["result"] == {"i": 1, "r": 1.5, "s": 'Phòng "ngủ" \\ x', "t": True, "n": None, "p": [1.0, 2.0, 0.0]}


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


def test_cc_load(inst, tmp_path):
    f = tmp_path / "skill.lsp"
    f.write_text('; thư viện giả của skill\n(defun cc-test-f () "Phòng")\n', encoding="utf-8")
    path = str(f).replace("\\", "/")
    assert run_ok(inst, f'(cc:load "{path}") (cc-test-f)')["result"] == "Phòng"
