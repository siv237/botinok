#!/usr/bin/env python3
"""catalog_hint манифестов в кратком каталоге системного промпта.

Проверяет:
  * hint из tool.json попадает в строку каталога;
  * без hint — fallback на первое предложение description;
  * строки каталога <=160 знаков;
  * нестроковый catalog_hint отклоняется манифестом.

Запуск: venv/bin/python -u tests/test_catalog_hints.py
"""

import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import tool_discovery  # noqa: E402
from core.tool_manager import ToolManager  # noqa: E402
from tools.tools_catalog import catalog_lines  # noqa: E402

FAILURES = []


def check(name, cond, extra=""):
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {extra}" if extra and not cond else ""))
    if not cond:
        FAILURES.append(name)


TEMPLATE_INIT = "def execute(text: str = '') -> str:\n    return text\n"


def make_tool(d, folder, name, description, hint=None):
    p = os.path.join(d, folder)
    os.makedirs(p)
    manifest = {"name": name, "description": description,
                "schema": {"type": "function", "function": {
                    "name": name, "description": description,
                    "parameters": {"type": "object", "properties": {}}}}}
    if hint is not None:
        manifest["catalog_hint"] = hint
    with open(os.path.join(p, "tool.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    with open(os.path.join(p, "README.md"), "w", encoding="utf-8") as f:
        f.write("# " + name + "\n")
    with open(os.path.join(p, "__init__.py"), "w", encoding="utf-8") as f:
        f.write(TEMPLATE_INIT)


def main():
    # 1) Реальные манифесты: hint в каталоге, длина в норме
    hints = tool_discovery.catalog_hints()
    check("hints_loaded", bool(hints) and len(hints) >= 15, f"n={0 if hints is None else len(hints)}")
    lines = catalog_lines(ToolManager())
    check("lines_nonempty", len(lines) >= 15)
    check("lines_short", all(len(l) <= 160 + len("- ") + 20 for l in lines),
          str([l for l in lines if len(l) > 180][:2]))
    if hints:
        sample = sorted(hints)[0]
        row = next((l for l in lines if l.startswith(f"- {sample}:")), "")
        check("hint_used", hints[sample][:20] in row, f"{row[:80]!r}")

    # 2) Fallback без hint + приоритет hint при наличии
    tmp = tempfile.mkdtemp()
    try:
        make_tool(tmp, "aa", "aa", "Первое предложение. Второе не надо.")
        make_tool(tmp, "bb", "bb", "Что-то ещё.", hint="Явный хинт — когда вызывать.")
        tool_discovery.clear_cache()
        disc = tool_discovery.discover(tmp)
        check("scan_ok", not disc.error, disc.error)
        hs = tool_discovery.catalog_hints(tmp) or {}
        check("hint_parsed", hs.get("bb") == "Явный хинт — когда вызывать.", str(hs))
        check("no_hint_absent", "aa" not in hs)
        from tools.tools_catalog import catalog_text
        import tools.tools_catalog as tc_mod
        tm = ToolManager()
        real_defs = tm.get_tool_definitions
        tm.get_tool_definitions = lambda: {
            "aa": {"function": {"name": "aa", "description": "Первое предложение. Второе не надо."}},
            "bb": {"function": {"name": "bb", "description": "Что-то ещё."}},
        }
        real_dir = tool_discovery.default_tools_dir
        tool_discovery.default_tools_dir = lambda: tmp
        try:
            ls = catalog_lines(tm)
        finally:
            tool_discovery.default_tools_dir = real_dir
            tm.get_tool_definitions = real_defs
        joined = "\n".join(ls)
        check("fallback_first_sentence", "- aa: Первое предложение" in joined, joined[:200])
        check("hint_priority", "- bb: Явный хинт — когда вызывать." in joined, joined[:200])
    finally:
        tool_discovery.clear_cache()
        shutil.rmtree(tmp, ignore_errors=True)

    # 3) Нестроковый catalog_hint — ошибка манифеста
    try:
        tool_discovery._parse_manifest("x", "/tmp/x/tool.json",
                                       {"name": "x", "catalog_hint": 42})
        check("bad_hint_rejected", False, "не бросил исключение")
    except ValueError:
        check("bad_hint_rejected", True)

    print("\n" + ("OK" if not FAILURES else "FAILED: " + ", ".join(FAILURES)))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
