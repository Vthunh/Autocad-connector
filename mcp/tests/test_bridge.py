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


def test_palettes_not_busy(wins):
    wins["owned"][1] = [{"hwnd": 5, "title": "", "cls": "HwndWrapper[DefaultDomain;;x]"}]
    assert b.busy_dialog(1) is None
