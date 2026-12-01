import pytest

import acad_bridge as b

LT = r"C:\Program Files\Autodesk\AutoCAD LT 2027\ACADLT.EXE"
FULL = r"C:\Program Files\Autodesk\AutoCAD 2026\acad.exe"


@pytest.fixture
def wins(monkeypatch):
    """Cửa sổ giả: tests gán state["top"], state["owned"][hwnd], state["disabled"], state["min"]."""
    state = {"top": [], "owned": {}, "disabled": set(), "min": set()}
    monkeypatch.setattr(b, "top_windows", lambda: state["top"])
    monkeypatch.setattr(b, "owned_windows", lambda h: state["owned"].get(h, []))
    monkeypatch.setattr(b, "is_enabled", lambda h: h not in state["disabled"])
    monkeypatch.setattr(b, "is_minimized", lambda h: h in state["min"])
    return state


def win(hwnd, pid, exe, title):
    return {"hwnd": hwnd, "pid": pid, "exe": exe, "title": title}


def test_lists_only_autocad(wins):
    wins["top"] = [win(1, 11, LT, "LT - [A.dwg]"), win(2, 22, FULL, "AutoCAD - [B.dwg]"),
                   win(3, 33, r"C:\Windows\notepad.exe", "x")]
    wins["min"] = {2}
    got = b.list_instances()
    assert [i["pid"] for i in got] == [11, 22]
    assert got[0]["busy"] is None and got[1]["minimized"] is True


def test_pick_none():
    with pytest.raises(b.AcadError) as e:
        b.pick([], None)
    assert e.value.code == "NO_INSTANCE" and "Chưa mở AutoCAD" in str(e.value)


def test_pick_many_without_pid(wins):
    wins["top"] = [win(1, 11, LT, "LT - [A.dwg]"), win(2, 22, LT, "LT - [B.dwg]")]
    with pytest.raises(b.AcadError) as e:
        b.pick(b.list_instances(), None)
    msg = str(e.value)
    assert e.value.code == "PICK_PID" and "11" in msg and "22" in msg and "[A.dwg]" in msg and "[B.dwg]" in msg


def test_pick_by_pid(wins):
    wins["top"] = [win(1, 11, LT, "A"), win(2, 22, LT, "B")]
    assert b.pick(b.list_instances(), 22)["hwnd"] == 2


def test_pick_unknown_pid(wins):
    wins["top"] = [win(1, 11, LT, "A")]
    with pytest.raises(b.AcadError) as e:
        b.pick(b.list_instances(), 99)
    assert e.value.code == "PICK_PID"


def test_busy_dialog_reports_title(wins):
    wins["disabled"] = {1}
    wins["owned"][1] = [{"hwnd": 5, "title": "", "cls": "HwndWrapper[DefaultDomain;;x]"},
                        {"hwnd": 6, "title": "Security - Unsigned Executable File", "cls": "#32770"}]
    assert b.busy_dialog(1) == "Security - Unsigned Executable File"


def test_busy_dialog_untitled_names_process(wins):
    """Hộp thoại trial của trình bản quyền Autodesk: không tiêu đề, tiến trình khác, owner là LT."""
    wins["disabled"] = {1}
    wins["owned"][1] = [{"hwnd": 5, "title": "", "cls": "HwndWrapper[x]", "exe": r"C:\LT\acadlt.exe"},
                        {"hwnd": 6, "title": "", "cls": "webview", "exe": r"C:\Adsk\AdskLicensingAgent.exe"}]
    assert b.busy_dialog(1) == "(cửa sổ không tên của AdskLicensingAgent.exe)"


def test_palettes_not_busy(wins):
    wins["owned"][1] = [{"hwnd": 5, "title": "", "cls": "HwndWrapper[DefaultDomain;;x]"}]
    assert b.busy_dialog(1) is None


# ---- Vòng đời job (Task 3) ----
import json
import re
import threading
import time


def test_lisp_literal():
    v = {"a": 1, "s": 'x"y\\z\n', "l": [1.5, True, None], "big": 2**40}
    assert b.lisp_literal(v) == r'(("a" . 1) ("s" . "x\"y\\z\n") ("l" 1.5 T nil) ("big" . 1099511627776.0))'
    assert b.lisp_literal({}) == "nil" and b.lisp_literal([]) == "nil" and b.lisp_literal(False) == "nil"


def test_boot_command_loads_lisp_then_runs(monkeypatch, tmp_path):
    lisp = tmp_path / "lisp"
    lisp.mkdir()
    (lisp / "connector.lsp").write_text("")
    (lisp / "cc-doc.lsp").write_text("")
    monkeypatch.setattr(b, "LISP_DIR", lisp)
    cmd = b.boot_command("C:/x/jobs/abc")
    assert cmd.index("/lisp/cc-doc.lsp\")") < cmd.index("/lisp/connector.lsp\")")
    assert cmd.startswith('(load "') and cmd.endswith('(cc:run "C:/x/jobs/abc" T)\n')
    assert "\\" not in cmd
    assert b.boot_command("C:/x/jobs/abc", undo=False).endswith('(cc:run "C:/x/jobs/abc" nil)\n')


def test_read_job_skips_undo_group(lt):
    """Job đọc không mở nhóm undo: nếu không, U của chủ lùi nhóm rỗng thay vì việc Claude vẽ."""
    fake = lt("reply", ok(0))
    b.run("(+ 1 2)", undo=False)
    assert fake.sent[0].endswith(" nil)\n")


class FakeLT:
    """Thay send_text: đọc <base> trong chuỗi boot rồi trả lời theo kịch bản trong thread."""

    def __init__(self, scenario, payload=None):
        self.scenario, self.payload, self.sent = scenario, payload, []

    def __call__(self, hwnd, text):
        self.sent.append(text)
        base = re.search(r'\(cc:run "(.+?)" ', text).group(1)
        threading.Thread(target=self.answer, args=(base,), daemon=True).start()

    def answer(self, base):
        time.sleep(0.05)
        job = b.Path(base + ".lsp")
        if self.scenario == "never":
            return
        self.code = job.read_bytes()
        job.unlink()  # LT đã nhận job
        if self.scenario == "take_and_hang":
            return
        body = self.payload if self.scenario == "bad_json" else json.dumps(self.payload, ensure_ascii=False)
        tmp = b.Path(base + ".json.tmp")
        tmp.write_text(body, encoding="utf-8")
        tmp.replace(base + ".json")


def ok(result, **kw):
    return {"id": "x", "ok": True, "protocol": 1, "version": "0.1.0", "product": "AutoCAD LT",
            "dwgname": "Drawing1.dwg", "ms": 1, "logs": [], "result": result, **kw}


@pytest.fixture
def lt(monkeypatch, tmp_path):
    monkeypatch.setattr(b, "JOBS_DIR", tmp_path / "jobs")
    monkeypatch.setattr(b, "list_instances", lambda: [{"pid": 1, "hwnd": 1, "title": "LT", "busy": None, "minimized": False}])

    def use(scenario, payload=None):
        fake = FakeLT(scenario, payload)
        monkeypatch.setattr(b, "send_text", fake)
        return fake
    return use


def test_run_ok_writes_utf8_job(lt, tmp_path):
    fake = lt("reply", ok("Phòng"))
    r = b.run('(princ "Phòng")')
    assert r["result"] == "Phòng" and r["dwgname"] == "Drawing1.dwg"
    assert fake.code == '(princ "Phòng")'.encode("utf-8")
    assert list((tmp_path / "jobs").iterdir()) == []


def test_busy_dialog_sends_nothing(monkeypatch, lt, tmp_path):
    fake = lt("reply", ok(1))
    monkeypatch.setattr(b, "list_instances", lambda: [{"pid": 1, "hwnd": 1, "title": "LT", "busy": "AutoCAD LT Message", "minimized": False}])
    with pytest.raises(b.AcadError) as e:
        b.run("(+ 1 2)")
    assert e.value.code == "BUSY_DIALOG" and "AutoCAD LT Message" in str(e.value)
    assert fake.sent == [] and list((tmp_path / "jobs").glob("*")) == []


def test_timeout_cancels_job(lt, tmp_path):
    lt("never")
    with pytest.raises(b.AcadError) as e:
        b.run("(+ 1 2)", timeout=0.3)
    assert e.value.code == "TIMEOUT" and "đã huỷ" in str(e.value)
    assert list((tmp_path / "jobs").glob("*.lsp")) == []


def test_timeout_after_taken(lt):
    lt("take_and_hang")
    with pytest.raises(b.AcadError) as e:
        b.run("(+ 1 2)", timeout=0.3)
    assert e.value.code == "TIMEOUT" and "không gửi lại" in str(e.value)


def test_truncates_big_result(lt):
    lt("reply", ok("x" * 50_000))
    r = b.run("(big)")["result"]
    assert r["truncated"] is True and len(r["text"]) == 20_000 and r["chars"] > 50_000


def test_bad_json(lt):
    lt("bad_json", '{"ok": tru')
    with pytest.raises(b.AcadError) as e:
        b.run("(+ 1 2)")
    assert e.value.code == "BAD_RESULT" and '{"ok": tru' in str(e.value)


def test_protocol_mismatch(lt):
    lt("reply", ok(1, protocol=2))
    with pytest.raises(b.AcadError) as e:
        b.run("(+ 1 2)")
    assert e.value.code == "PROTOCOL_MISMATCH"


def test_lisp_error_passthrough(lt):
    """C02 #4: lỗi từ LISP kèm bản vẽ — chủ có thể đã chuyển tab."""
    lt("reply", {"id": "x", "ok": False, "protocol": 1, "dwgname": "Drawing1.dwg",
                 "error": {"code": "LISP_ERROR", "message": "divide by zero"}})
    with pytest.raises(b.AcadError) as e:
        b.run("(/ 1 0)")
    assert e.value.code == "LISP_ERROR" and e.value.dwgname == "Drawing1.dwg"
    assert str(e.value) == "LISP_ERROR: divide by zero [bản vẽ: Drawing1.dwg]"


def test_run_cleans_stale_jobs(lt, tmp_path):
    """C02 #5: file job mồ côi cũ hơn 1 giờ bị dọn, file mới thì không."""
    import os
    jobs = tmp_path / "jobs"
    jobs.mkdir()
    old, new = jobs / "old.json", jobs / "new.json.tmp"
    old.write_text("{}")
    new.write_text("{}")
    two_hours_ago = time.time() - 7200
    os.utime(old, (two_hours_ago, two_hours_ago))
    lt("reply", ok(1))
    b.run("(+ 1 2)")
    assert not old.exists() and new.exists()


def test_send_failed():
    with pytest.raises(b.AcadError) as e:
        b.send_text(0, "x\n")
    assert e.value.code == "SEND_FAILED"


# ---- Sửa sau review cuối ----

def test_cancel_locked_job_counts_as_taken(monkeypatch, tmp_path):
    """I-2: LT đang mở file job (không chia sẻ xoá) → os.replace ném PermissionError: coi như LT đã lấy."""
    job = tmp_path / "a.lsp"
    job.write_text("(+ 1 2)")

    def locked(*a):
        raise PermissionError("in use")
    monkeypatch.setattr(b.os, "replace", locked)
    assert b.cancel(job) is False


@pytest.mark.parametrize("code", ["(defun *error* (m) (princ))", "(setq *ERROR* nil) (+ 1 2)"])
def test_job_touching_error_handler_rejected(lt, code):
    """I-3: job tự đặt *error* thì connector mất đường lùi bản vẽ và không trả lời."""
    fake = lt("reply", ok(1))
    with pytest.raises(b.AcadError) as e:
        b.run(code)
    assert e.value.code == "BAD_JOB" and fake.sent == []


def test_truncates_big_logs(lt):
    """I-4: logs cũng bị cắt như result."""
    lt("reply", ok(1, logs=["x" * 50_000]))
    r = b.run("(big)")
    assert r["result"] == 1 and r["logs"]["truncated"] is True and len(r["logs"]["text"]) == 20_000
