"""Режим «диспетчер инструментов» (ToolDispatch=dispatcher).

Motivation (исследование prompt-cache, 2026-12-19): движок Strata рендерит
схемы tools в САМОЕ НАЧАЛО промпта, а кэш — строгий token-префикс. Любое
tools(enable) меняет голову и обнуляет reused всего диалога. В режиме
диспетчера tools-поле статично навсегда (базовые инструменты + call_tool),
а полная схема включённого инструмента приезжает в истории (результат
tools(enable)) — append-only, кэш не трогается. Тот же принцип, что
defer_loading/tool_reference у Anthropic, воспроизведённый на OpenAI-дорожке.

Режим: [Ollama] ToolDispatch = native|dispatcher (по умолчанию native).
"""

import ast
import json
import re

DISPATCH_TOOL = "call_tool"

# Базовые инструменты, которые всегда остаются нативными в tools-поле.
CORE_TOOLS = ("session_memory", "sign_step", "tools")

CALL_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": DISPATCH_TOOL,
        "description": (
            "Вызвать инструмент из каталога. arguments_json — строка с "
            "JSON-объектом аргументов этого инструмента (схема — в ответе "
            "tools(action=enable, name=…))."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "имя инструмента"},
                "arguments_json": {
                    "type": "string",
                    "description": "аргументы инструмента как JSON-строка",
                },
            },
            "required": ["name", "arguments_json"],
        },
    },
}

DISPATCHER_NOTE = (
    "РЕЖИМ ДИСПЕТЧЕРА: поле tools статично. Любой инструмент каталога "
    "вызывается через call_tool: "
    "call_tool(name=\"shell_exec\", arguments_json='{\"action\": \"exec\", \"command\": \"ls\"}'). "
    "arguments_json — JSON-строка с объектом аргументов; полная схема "
    "инструмента — в ответе tools(action=enable, name=…), там же и enum "
    "действий. Инструменты tools, sign_step, session_memory вызываются "
    "напрямую, как обычно."
)

_enabled_cache = {}


def dispatcher_enabled(sm=None):
    """Читает [Ollama] ToolDispatch; вызов без sm кэшируется на процесс."""
    if sm is None and 0 in _enabled_cache:
        return _enabled_cache[0]
    own = sm is None
    try:
        if own:
            from core.session_manager import SessionManager
            sm = SessionManager()
        val = sm.config.get('Ollama', 'ToolDispatch', fallback='native')
    except Exception:
        val = 'native'
    enabled = str(val).strip().lower() == 'dispatcher'
    if own:
        _enabled_cache[0] = enabled
    return enabled


def reset_cache():
    _enabled_cache.clear()


def soft_parse_dict(s):
    """Мягкий разбор аргументов в dict. Возвращает (dict|None, error|None).

    Порядок: json.loads → снятие markdown-ограждения → починка висячих
    запятых → ast.literal_eval (одинарные кавычки, True/False/None) →
    двойная сериализация (JSON-строка с JSON).
    """
    if isinstance(s, dict):
        return s, None
    if s is None:
        return {}, None
    if not isinstance(s, str):
        return None, "аргументы не строка и не объект"
    t = s.strip()
    if not t:
        return {}, None
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, re.DOTALL)
    if fence:
        t = fence.group(1).strip()
    val = None
    try:
        val = json.loads(t)
    except Exception:
        try:
            val = json.loads(re.sub(r",\s*([}\]])", r"\1", t))
        except Exception:
            try:
                val = ast.literal_eval(t)
            except Exception:
                val = None
    if isinstance(val, str):
        try:
            inner = json.loads(val)
            if isinstance(inner, dict):
                val = inner
        except Exception:
            pass
    if not isinstance(val, dict):
        return None, "аргументы не разбираются как JSON-объект"
    return val, None


def unwrap_call_tool(args):
    """Распаковать call_tool → (имя инструмента, аргументы) или (None, ошибка)."""
    args, err = soft_parse_dict(args)
    if err:
        return None, f"Error: call_tool: {err}"
    name = str(args.get("name") or "").strip()
    if not name:
        return None, "Error: call_tool: укажи name=имя_инструмента (каталог: tools(action=list))"
    inner, err = soft_parse_dict(args.get("arguments_json"))
    if err:
        return None, f"Error: call_tool arguments_json для '{name}': {err}"
    return name, inner


def build_tools_payload(tm, session_path=None):
    """Статичное tools-поле режима диспетчера: базовые инструменты + call_tool."""
    defs = tm.get_tool_definitions()
    items = defs.items() if isinstance(defs, dict) else [
        (d.get("function", {}).get("name"), d) for d in (defs or [])
    ]
    by_name = {n: d for n, d in items if n}
    out = [by_name[n] for n in CORE_TOOLS if n in by_name]
    out.append(CALL_TOOL_SCHEMA)
    return out


def schema_hint(tm, name):
    """Полная схема инструмента (JSON-строка) для результата tools(enable)."""
    defs = tm.get_tool_definitions()
    d = None
    if isinstance(defs, dict):
        d = defs.get(name)
    else:
        for x in (defs or []):
            if (x or {}).get("function", {}).get("name") == name:
                d = x
                break
    fn = (d or {}).get("function") or {}
    if not fn:
        return ""
    return json.dumps(
        {"name": fn.get("name"), "description": fn.get("description", ""),
         "parameters": fn.get("parameters", {})},
        ensure_ascii=False,
    )
