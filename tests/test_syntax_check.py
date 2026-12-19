#!/usr/bin/env python3
"""
Тест детекции типов (`core/file_kinds.py`) и проверки синтаксиса
(`core/syntax_check.py`) + интеграции в `code_editor`.

Запуск: venv/bin/python -u tests/test_syntax_check.py
"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.file_kinds import detect_kinds, normalize_kind  # noqa: E402
from core.syntax_check import check_syntax  # noqa: E402
from tools.code_editor import code_editor  # noqa: E402

FAILURES = []


def check(name: str, cond: bool, extra: str = "") -> None:
    status = "PASS" if cond else "FAIL"
    print(f"  [{status}] {name}" + (f" — {extra}" if extra and not cond else ""))
    if not cond:
        FAILURES.append(name)


def _sess() -> str:
    return tempfile.mkdtemp(prefix="botinok_syn_")


def _w(d: str, name: str, content: str) -> str:
    p = os.path.join(d, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    return p


def test_detection() -> None:
    print("-- детекция типов --")
    d = _sess()
    cases = {
        "a.py": ("def f():\n    return 1\n", "python"),
        "b.json": ('{"a": 1}', "json"),
        "c.yaml": ("a: 1\nb: 2\n", "yaml"),
        "e.toml": ("x = 1\n[s]\ny = 2\n", "toml"),
        "f.sh": ("echo hi\n", "bash"),
        "g.js": ("const x = 1;\n", "javascript"),
        "h.ts": ("const x: number = 1;\n", "typescript"),
    }
    for name, (content, expected) in cases.items():
        p = _w(d, name, content)
        got = detect_kinds(p)[0]["kind"]
        check(f"ext {name}", got == expected, got)
    p = _w(d, "noext_py", "#!/usr/bin/env python3\nprint(1)\n")
    check("shebang python", detect_kinds(p)[0]["kind"] == "python", detect_kinds(p))
    p = _w(d, "noext_json", '{"k": [1,2,3]}')
    check("sniff json", detect_kinds(p)[0]["kind"] == "json", detect_kinds(p))
    p = _w(d, "noext_yaml", "key: value\nlist:\n  - a\n")
    check("sniff yaml", detect_kinds(p)[0]["kind"] == "yaml", detect_kinds(p))
    p = _w(d, "app.log", "2026-09-19 10:00:01 INFO start\n2026-09-19 10:00:04 ERROR timeout\n")
    check("log not yaml", detect_kinds(p)[0]["kind"] == "text", detect_kinds(p))
    check("log unsupported", check_syntax(path=p)["status"] == "unsupported", check_syntax(path=p))
    check("normalize py", normalize_kind("PY") == "python" and normalize_kind("sh") == "bash")


def _checker_available(kind: str) -> bool:
    """Есть ли в этом окружении реальный чекер для kind (native или tree-sitter).
    Без этого проверки js/sh/ts/yaml молча краснели бы там, где нет tree-sitter."""
    if kind in ("python", "json", "toml", "xml"):
        return True
    if kind == "yaml":
        try:
            import yaml  # noqa: F401
            return True
        except ImportError:
            pass
    try:
        from tree_sitter_language_pack import get_parser
        get_parser(kind)
        return True
    except Exception:
        return False


def test_checkers() -> None:
    print("-- проверки синтаксиса --")
    good_bad = [
        ("python", "a.py", "def f():\n    return 1\n", "def f(:\n    pass\n"),
        ("json", "b.json", '{"a": 1}', '{"a": }'),
        ("yaml", "c.yaml", "a: 1\nb: [1, 2]\n", "a: [1, 2\n"),
        ("toml", "d.toml", "x = 1\n", "x = \n"),
        ("xml", "e.xml", "<a><b/></a>", "<a><b></a>"),
        ("javascript", "f.js", "const x = () => 1;\n", "const x = ( => ;\n"),
        ("bash", "g.sh", "echo hi\n", "if [ 1 ]; then\n"),
        ("typescript", "h.ts", "const x: number = 1;\n", "const x: = ;\n"),
    ]
    d = _sess()
    for kind, name, good, bad in good_bad:
        if not _checker_available(kind):
            print(f"  [SKIP] {name}: нет чекера ({kind}) — контракт формы ошибок покрыт заглушкой ниже")
            continue
        pg = _w(d, name, good)
        pb = _w(d, name.replace(".", "_bad."), bad)
        rg = check_syntax(path=pg)
        rb = check_syntax(path=pb)
        check(f"{name} valid", rg["status"] == "ok", rg)
        check(f"{name} invalid", rb["status"] == "error" and rb.get("errors"), rb)


def test_kind_override_and_binary() -> None:
    print("-- kind override / бинарь --")
    d = _sess()
    p = _w(d, "data.txt", '{"a": 1}')
    auto = check_syntax(path=p)
    check("txt auto unsupported", auto["status"] == "unsupported", auto)
    forced = check_syntax(path=p, kind="json")
    check("txt forced json ok", forced["status"] == "ok", forced)

    b = os.path.join(d, "x.bin")
    with open(b, "wb") as f:
        f.write(b"\x00\x01\x02")
    rb = check_syntax(path=b)
    check("binary skipped", rb["status"] == "skipped" and rb.get("kind") == "binary", rb)

    amb = detect_kinds(os.path.join(d, "noext_amb"), head=b'{"a":1}')
    check("candidates list", isinstance(amb, list) and amb and "confidence" in amb[0], amb)


def test_code_editor_integration() -> None:
    print("-- интеграция code_editor --")
    s = _sess()
    p = os.path.join(s, "bad.py")
    r = code_editor(action="write", path=p, content="def f(:\n    pass\n", create=True, session_path=s)
    j = json.loads(r)
    check("write_syntax_reported", j.get("syntax", {}).get("status") == "error", r[:300])
    check("advice_warns", "Синтаксис" in j.get("_advice", "") and "подсказка" in j.get("_advice", ""), j.get("_advice"))
    check("advice_not_imperative", "Исправь" not in j.get("_advice", ""), j.get("_advice"))

    r = code_editor(action="replace", path=p,
                    old_text="def f(:\n    pass", new_text="def f():\n    pass", session_path=s)
    j = json.loads(r)
    check("fix_syntax_ok", j.get("syntax", {}).get("status") == "ok", r[:300])
    check("advice_positive", "OK" in j.get("_advice", ""), j.get("_advice"))

    r = code_editor(action="check", path=p, session_path=s)
    j = json.loads(r)
    check("check_ok", j.get("syntax", {}).get("status") == "ok" and j.get("ok") is True, r[:300])

    r = code_editor(action="check", path=p, kind="python", session_path=s)
    check("check_kind", json.loads(r).get("syntax", {}).get("kind") == "python", r[:200])

    r = code_editor(action="lint", path=p, session_path=s)
    check("alias_lint", json.loads(r).get("action") == "check", r[:200])


def test_treesitter_error_shape():
    """Регресс (сессия 20261219_224432): на проде с tree-sitter errors[0] из
    _check_treesitter был СПИСКОМ (_errors возвращает список, а его append-или)
    → _advise падал с "'list' object has no attribute 'get'", хотя файл записан.
    Тестируем tree-sitter-ветку заглушкой — без реального tree-sitter."""
    print("\n--- treesitter: форма ошибок (заглушка вместо tree-sitter) ---")
    import types

    class Node:
        def __init__(self, t, pt, missing=False, kids=()):
            self.type = t
            self.start_point = pt
            self.is_missing = missing
            self.children = list(kids)

    class Tree:
        def __init__(self):
            self.root_node = Node("html", (0, 0), kids=[
                Node("ERROR", (2, 4)),
                Node("tag", (5, 1), missing=True, kids=[]),
            ])

    class Parser:
        def parse(self, data):
            return Tree()

    stub = types.ModuleType("tree_sitter_language_pack")
    stub.get_parser = lambda lang: Parser()
    saved = sys.modules.get("tree_sitter_language_pack")
    sys.modules["tree_sitter_language_pack"] = stub
    try:
        r = check_syntax(text="<div>\n<p>\n<<< >>>\n", kind="html")
        check("ts_status_error", r["status"] == "error", str(r)[:200])
        errs = r.get("errors") or []
        check("ts_errors_nonempty", len(errs) >= 2, str(errs)[:200])
        check("ts_errors_are_dicts", all(isinstance(e, dict) and "line" in e and "message" in e
                                         for e in errs),
              f"errors[0]={errs[0] if errs else None!r}")
        # Интеграция: code_editor не должен падать в _advise на таких ошибках.
        d = _sess()
        p = code_editor(action="write", path="t.html",
                        content="<div>\n<p>\n<<< >>>\n", session_path=d)
        j = json.loads(p)
        check("editor_write_ok_despite_ts_errors", j.get("ok") is True, str(j)[:250])
        check("editor_advice_mentions_syntax", "Синтаксис" in j.get("_advice", ""),
              j.get("_advice", ""))
    finally:
        if saved is not None:
            sys.modules["tree_sitter_language_pack"] = saved
        else:
            sys.modules.pop("tree_sitter_language_pack", None)


def main() -> int:
    print("=" * 70)
    print("syntax check + file kinds test")
    print("=" * 70)
    test_detection()
    test_checkers()
    test_kind_override_and_binary()
    test_code_editor_integration()
    test_treesitter_error_shape()
    print("=" * 70)
    if FAILURES:
        print(f"❌ ПРОВАЛЕНО: {len(FAILURES)} — {FAILURES}")
        return 1
    print("✅ syntax check: все проверки пройдены")
    return 0


if __name__ == "__main__":
    sys.exit(main())
