"""План возобновления сессии: «восстановить контекст» или «без контекста».

Wire — цепочка блоков с хешами (core.wire_ledger). Движок с префикс-кэшем
сам принимает наибольший общий префикс, поэтому восстановление НЕ
all-or-nothing: пересобранный wire сверяется с меткой, и предлагается
всегда, когда есть сообщения — с честной ценой (что движок возьмёт из
кэша, что придётся дозаполнить). Отказ только при отсутствии данных.
Хвост прерванного хода (снапшот отстал от context.json) доклеивается из
context.json — он супсет снапшота.
"""

from __future__ import annotations

from core import wire_ledger


def merged_messages(sm, session_path):
    """Сообщения для восстановления: контекст НА МОМЕНТ ПРЕРЫВАНИЯ.

    Это не вся история: head, отрезанный триммом, уже не жил в проводе —
    позиция первого сохранённого сообщения берётся из wire_state (метка
    последнего боевого провода), всё до неё не пересылается. messages.json
    пишется в конце хода; context.json дописывается в реальном времени и при
    прерывании уходит вперёд — хвост (записи новее saved_at) реконструируется
    из context.json и доклеивается. Нет wire_state (старая сессия) — вся
    история, arbitrator обрежет сам. Возвращает (messages, note).
    """
    rest = sm.restore_session(session_path)
    if rest.get("source") == "messages.json" and rest.get("exact"):
        messages = list(rest.get("messages") or [])
        if rest.get("stale"):
            saved_at = str(rest.get("saved_at") or "")
            hist = sm._read_history_soft(session_path) or []
            tail_src = [h for h in hist
                        if str(h.get("timestamp") or "") > saved_at]
            if tail_src:
                try:
                    tail = sm.reconstruct_messages(
                        tail_src, tools_log=sm.load_tools_log(session_path))
                except Exception:
                    tail = []
                if tail:
                    messages += tail
                    return _apply_wire_start(session_path, messages), (
                        f"хвост прерванного хода доклеен из context.json "
                        f"({len(tail)} реплик)")
        return _apply_wire_start(session_path, messages), ""
    return _apply_wire_start(session_path,
                             list(sm.load_context_messages(session_path) or [])), ""


def _apply_wire_start(session_path, messages):
    """Отбрасывает не-system реплики до начала последнего боевого провода.

    То, что тримм уже вырезал из провода, нечего пересылать «всем скопом»:
    это раздувает первый запрос за пределы окна и провоцирует повторное
    сжатие вместо продолжения. Система остаётся целиком (голова промпта).
    """
    try:
        from core.textual_integration import _load_wire_start
        other = [m for m in messages if m.get("role") != "system"]
        start = _load_wire_start(session_path, other)
    except Exception:
        return messages
    if start <= 0:
        return messages
    out, seen = [], 0
    for m in messages:
        if m.get("role") == "system":
            out.append(m)
            continue
        if seen >= start:
            out.append(m)
        seen += 1
    return out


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
    """Стоимость «восстановить контекст» для выбранной сессии.

    Возвращает {can_restore, reason, tokens, reuse_tokens, prefill_s,
    shared_blocks, recorded_blocks, messages, note}.
    can_restore=False — только когда восстанавливать нечего.
    """
    out = {"can_restore": False, "reason": "", "tokens": 0,
           "prefill_s": None, "messages": [], "shared_blocks": 0,
           "recorded_blocks": 0, "reuse_tokens": 0, "note": ""}
    messages, note = merged_messages(sm, session_path)
    if not messages:
        out["reason"] = "нет сообщений для восстановления"
        return out
    out["note"] = note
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
    out["shared_blocks"] = int(chk.get("shared") or 0)
    out["recorded_blocks"] = int(chk.get("recorded_len") or 0)
    if chk.get("reason"):
        out["note"] = (out["note"] + "; " if out["note"] else "") + chk["reason"]

    from core.textual_integration import (_estimate_messages_tokens,
                                          _estimate_message_tokens,
                                          get_model_prefill_rate)
    prepared = pl["messages"]
    out["tokens"] = _estimate_messages_tokens(prepared)

    # Оценка переиспользования: блоки метки = [S:][T:] + по хешу на каждое
    # не-system сообщение кандидата. Смена модели или num_ctx обнуляет кэш
    # движка — reuse не считается.
    rec = wire_ledger.last_record(session_path)
    reuse_tok = 0
    if rec and str(rec.get("model") or "") == str(model or ""):
        cand_ctx = (pl.get("options") or {}).get("num_ctx")
        ctx_ok = rec.get("num_ctx") is None or cand_ctx is None \
            or int(rec["num_ctx"]) == int(cand_ctx)
        if ctx_ok:
            hdr = (1 if any(m.get("role") == "system" for m in prepared) else 0) \
                + (1 if tools else 0)
            ns = [m for m in prepared if m.get("role") != "system"]
            matched = out["shared_blocks"] - hdr
            if matched >= 0:
                reuse_tok = sum(_estimate_message_tokens(m) for m in ns[:matched])
                if hdr:
                    reuse_tok += sum(_estimate_message_tokens(m)
                                     for m in prepared
                                     if m.get("role") == "system")
    out["reuse_tokens"] = int(reuse_tok)
    refill = max(0, out["tokens"] - reuse_tok)
    try:
        rate = get_model_prefill_rate(model)
    except Exception:
        rate = None
    out["prefill_s"] = round(refill / rate, 1) if rate else None
    out["can_restore"] = True
    out["messages"] = messages
    return out
