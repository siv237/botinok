"""План возобновления сессии: «восстановить контекст» или «без контекста».

«Восстановить контекст» можно предлагать только когда пересобранный из
снапшота wire — строгое расширение последнего отправленного (метка
непрерывности core.wire_ledger): тогда движок примет историю из кэша. Иначе
остается «без контекста» — краткая сводка, модель поднимает детали из
записей сессии.
"""

from __future__ import annotations

from core import wire_ledger


def candidate_payload(sm, session_path, messages, model, num_ctx, tools=None):
    """Payload-кандидат для сверки с меткой: тот же тримм и tools, что у
    боевого запроса, но без побочных записей (record=False)."""
    from core.textual_integration import _prepare_messages_for_ollama
    prepared = _prepare_messages_for_ollama(
        sm, session_path, messages, num_ctx, record=False)
    pl = {"model": model, "messages": prepared, "stream": True,
          "options": {"num_ctx": num_ctx}}
    if tools:
        pl["tools"] = tools
    return pl


def plan_resume(sm, session_path, model, num_ctx, tools_provider=None):
    """Можно ли предложить «восстановить контекст» и сколько это будет стоить.

    Возвращает {can_restore, reason, tokens, prefill_s, messages}.
    """
    out = {"can_restore": False, "reason": "", "tokens": 0,
           "prefill_s": None, "messages": []}
    rest = sm.restore_session(session_path)
    if rest.get("source") != "messages.json" or not rest.get("exact"):
        out["reason"] = "нет точного снапшота messages.json"
        return out
    if rest.get("stale"):
        out["reason"] = ("прерванный ход не попал в снапшот "
                         "(context.json ушёл вперёд)")
        return out
    messages = rest.get("messages") or []
    if not messages:
        out["reason"] = "пустой снапшот сообщений"
        return out
    if tools_provider is None:
        def tools_provider():
            from core.textual_integration import build_tools_list
            from core.tool_manager import ToolManager
            return build_tools_list(ToolManager(), session_path, model)
    try:
        tools = tools_provider() or []
    except Exception:
        tools = []
    pl = candidate_payload(sm, session_path, messages, model, num_ctx, tools)
    chk = wire_ledger.check_continuity(session_path, pl)
    if not chk["ok"]:
        out["reason"] = chk["reason"]
        return out
    from core.textual_integration import (_estimate_messages_tokens,
                                          get_model_prefill_rate)
    out["tokens"] = _estimate_messages_tokens(pl["messages"])
    try:
        rate = get_model_prefill_rate(model)
    except Exception:
        rate = None
    out["prefill_s"] = round(out["tokens"] / rate, 1) if rate else None
    out["can_restore"] = True
    out["messages"] = messages
    return out
