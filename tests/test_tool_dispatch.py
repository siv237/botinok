#!/usr/bin/env python3
"""Режим «диспетчер инструментов» (ToolDispatch=dispatcher).

Мотивация: движок рендерит tools-поле в начало промпта, кэш — строгий
token-префикс; tools(enable) bust'ит весь диалог. Диспетчер держит
tools-поле статичным (база + call_tool), схемы — в истории (append-only).
См. wiki/concepts/prompt_cache_fall_plan.md.

Запуск: venv/bin/python -m pytest tests/test_tool_dispatch.py -q
"""

import configparser
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import tool_dispatch


def _fake_sm(mode):
    cfg = configparser.ConfigParser()
    cfg['Ollama'] = {'ToolDispatch': mode}

    class _SM:
        config = cfg
    return _SM()


def _defs():
    def d(name, desc):
        return {"type": "function", "function": {
            "name": name, "description": desc,
            "parameters": {"type": "object", "properties": {"action": {"type": "string"}}}}}
    return {
        "session_memory": d("session_memory", "история сессии"),
        "sign_step": d("sign_step", "чекпоинт"),
        "tools": d("tools", "каталог"),
        "shell_exec": d("shell_exec", "команды"),
        "web_search": d("web_search", "поиск"),
    }


class FakeTM:
    def get_tool_definitions(self):
        return _defs()


def test_enabled_flag():
    tool_dispatch.reset_cache()
    assert tool_dispatch.dispatcher_enabled(_fake_sm("native")) is False
    assert tool_dispatch.dispatcher_enabled(_fake_sm("dispatcher")) is True
    assert tool_dispatch.dispatcher_enabled(_fake_sm("Dispatcher")) is True
    assert tool_dispatch.dispatcher_enabled(_fake_sm("мусор")) is False
    tool_dispatch.reset_cache()


def test_soft_parse_plain():
    v, err = tool_dispatch.soft_parse_dict('{"a": 1}')
    assert v == {"a": 1} and err is None


def test_soft_parse_repairs():
    v, err = tool_dispatch.soft_parse_dict('{"a": 1,}')
    assert v == {"a": 1} and err is None
    v, err = tool_dispatch.soft_parse_dict("{'action': 'exec', 'cmd': 'ls'}")
    assert v == {"action": "exec", "cmd": "ls"} and err is None
    v, err = tool_dispatch.soft_parse_dict('```json\n{"a": true}\n```')
    assert v == {"a": True} and err is None
    v, err = tool_dispatch.soft_parse_dict('{"a": 1}')
    assert v == {"a": 1} and err is None
    v, err = tool_dispatch.soft_parse_dict(json.dumps('{"a": 2}'))
    assert v == {"a": 2} and err is None
    v, err = tool_dispatch.soft_parse_dict(None)
    assert v == {} and err is None
    v, err = tool_dispatch.soft_parse_dict("")
    assert v == {} and err is None


def test_soft_parse_garbage():
    v, err = tool_dispatch.soft_parse_dict("вовсе не json")
    assert v is None and err


def test_unwrap_ok():
    name, args = tool_dispatch.unwrap_call_tool(
        {"name": "shell_exec", "arguments_json": '{"action": "exec", "command": "ls"}'})
    assert name == "shell_exec"
    assert args == {"action": "exec", "command": "ls"}
    # arguments_json как уже распарсенный dict и как строка с починкой
    name, args = tool_dispatch.unwrap_call_tool(
        {"name": "tools", "arguments_json": {"action": "list"}})
    assert name == "tools" and args == {"action": "list"}
    name, args = tool_dispatch.unwrap_call_tool(
        '{"name": "web_search", "arguments_json": "{\'query\': \'коты\'}"}')
    assert name == "web_search" and args == {"query": "коты"}


def test_unwrap_errors():
    name, err = tool_dispatch.unwrap_call_tool({"arguments_json": "{}"})
    assert name is None and "name" in err
    name, err = tool_dispatch.unwrap_call_tool({"name": "shell_exec", "arguments_json": "не json"})
    assert name is None and "arguments_json" in err
    name, err = tool_dispatch.unwrap_call_tool("не объект")
    assert name is None and err


def test_build_tools_payload_static():
    a = tool_dispatch.build_tools_payload(FakeTM(), None)
    b = tool_dispatch.build_tools_payload(FakeTM(), "любой/путь")
    names = [t["function"]["name"] for t in a]
    assert names == ["session_memory", "sign_step", "tools", "call_tool"]
    assert a == b  # детерминированность — основа стабильной головы
    assert a[-1] is tool_dispatch.CALL_TOOL_SCHEMA or a[-1] == tool_dispatch.CALL_TOOL_SCHEMA


def test_schema_hint_contains_params():
    hint = tool_dispatch.schema_hint(FakeTM(), "shell_exec")
    parsed = json.loads(hint)
    assert parsed["name"] == "shell_exec"
    assert "action" in parsed["parameters"]["properties"]
    assert tool_dispatch.schema_hint(FakeTM(), "нет_такого") == ""


def test_catalog_enable_returns_schema(tmp_path, monkeypatch):
    import tools.tools_catalog as tc
    import core.tool_manager as tmod

    class _TM(FakeTM):
        _descriptions = _defs()
        _tool_registry = {k: None for k in _defs()}
    monkeypatch.setattr(tmod, "ToolManager", lambda *a, **k: _TM())
    monkeypatch.setattr(tool_dispatch, "dispatcher_enabled", lambda sm=None: True)
    res = tc.tools_catalog_tool("enable", name="shell_exec", session_path=str(tmp_path))
    assert "shell_exec" in res and "call_tool" in res
    assert '"parameters"' in res  # полная схема приехала в историю
    # повторный enable тоже отдаёт схему (после рестарта модели её может не быть в контексте)
    res2 = tc.tools_catalog_tool("enable", name="shell_exec", session_path=str(tmp_path))
    assert '"parameters"' in res2


def test_catalog_enable_native_unchanged(tmp_path, monkeypatch):
    import tools.tools_catalog as tc
    import core.tool_manager as tmod

    class _TM(FakeTM):
        _descriptions = _defs()
        _tool_registry = {k: None for k in _defs()}
    monkeypatch.setattr(tmod, "ToolManager", lambda *a, **k: _TM())
    monkeypatch.setattr(tool_dispatch, "dispatcher_enabled", lambda sm=None: False)
    res = tc.tools_catalog_tool("enable", name="shell_exec", session_path=str(tmp_path))
    assert "следующем запросе" in res and '"parameters"' not in res


def test_dispatcher_note_has_fewshot():
    assert "call_tool(" in tool_dispatch.DISPATCHER_NOTE
    assert "arguments_json" in tool_dispatch.DISPATCHER_NOTE
