import json

import anyio
import pytest

import acad_bridge as b
import screen
import server


@pytest.fixture
def calls(monkeypatch):
    """Thay acad_bridge.run, ghi lại từng lần gọi."""
    seen = []

    def fake_run(code, pid=None, timeout=30, undo=True):
        seen.append({"code": code, "pid": pid, "timeout": timeout, "undo": undo})
        return {"result": {"x": 1}, "logs": None, "dwgname": "A.dwg", "ms": 3, "product": "AutoCAD LT"}

    monkeypatch.setattr(b, "run", fake_run)
    return seen


def tool_desc(name):
    return {t.name: t for t in anyio.run(server.mcp.list_tools)}[name].description


def test_api_doc_lists_cc_functions():
    doc = server.api_doc()
    for fn in ("(cc:log", "(cc:load", "(cc:bool", "(cc:drawing-info", "(cc:selection"):
        assert fn in doc
    assert ";;;" not in doc


def test_run_lisp_description():
    desc = tool_desc("run_lisp")
    assert "insunits" in desc and "interactive" in desc and "(cc:selection" in desc and "command-s" in desc


def test_run_lisp_interactive_timeout(calls):
    r = server.run_lisp("(+ 1 2)")
    server.run_lisp("(getpoint)", interactive=True)
    assert [c["timeout"] for c in calls] == [30, 300] and all(c["undo"] for c in calls)
    assert r == {"result": {"x": 1}, "logs": [], "dwgname": "A.dwg", "ms": 3}


def test_read_tools_skip_undo(calls):
    """Tool đọc không mở nhóm undo (xem docs/testing.md)."""
    assert server.get_drawing_info(7) == {"x": 1, "dwgname": "A.dwg"}
    server.get_selection()
    server.run_snippet("dem-block")
    r = server.read_lisp("(+ 1 2)")
    assert calls[0]["code"] == '(cc:drawing-info 7 0 "*")' and calls[1]["code"] == "(cc:selection 50)"
    assert [c["undo"] for c in calls] == [False, False, False, False]
    assert r == {"result": {"x": 1}, "logs": [], "dwgname": "A.dwg", "ms": 3}


def test_drawing_info_match_is_escaped(calls):
    """C03 #6: match đi vào LISP qua lisp_literal — dấu nháy không phá được chuỗi."""
    server.get_drawing_info(10, 20, 'A-*"x')
    assert calls[0]["code"] == '(cc:drawing-info 10 20 "A-*\\"x")'


def test_read_lisp_description():
    desc = tool_desc("read_lisp")
    assert "chỉ đọc" in desc.lower() and "(cc:text" in desc and "(cc:obj" in desc


def test_run_snippet_rejects_bad_name(calls):
    with pytest.raises(b.AcadError) as e:
        server.run_snippet("../x")
    assert e.value.code == "NO_SNIPPET" and "dem-block" in str(e.value) and calls == []


def test_run_snippet_args_literal(calls):
    server.run_snippet("dem-block", {"prefix": 'D-"x'})
    assert calls[0]["code"].startswith("(setq args '((\"prefix\" . \"D-\\\"x\")))\n")


def test_snippet_list_reads_header():
    assert "- dem-block: Đếm block reference" in server.snippet_list()


def test_screenshot_minimized(monkeypatch):
    monkeypatch.setattr(b, "is_minimized", lambda h: True)
    with pytest.raises(b.AcadError) as e:
        screen.capture(1)
    assert e.value.code == "MINIMIZED"


def test_settings_gate():
    s = json.loads((b.REPO / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]
    assert "mcp__autocad__run_lisp" in s["ask"] and "mcp__autocad__run_lisp" not in s["allow"]
    assert "mcp__autocad__read_lisp" in s["ask"] and "mcp__autocad__read_lisp" not in s["allow"]
    assert "mcp__autocad__run_snippet" in s["allow"]
