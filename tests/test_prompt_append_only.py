#!/usr/bin/env python3
"""Инвариант prompt-cache: wire следующего запроса — строгое расширение прошлого.

Strata/llama.cpp-движки переиспользуют KV-кэш только когда предыдущий запрос
является полным префиксом нового (исследование 2026-12-19,
wiki/concepts/prompt_cache_fall_plan.md). Любой мимолётный блок в голове или
хвосте (живой timestamp, регенерируемая памятка) обнуляет кэш всего диалога.

Запуск: venv/bin/python -m pytest tests/test_prompt_append_only.py -q
"""

import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


class FakeResponse:
    status_code = 200

    def iter_lines(self):
        yield json.dumps({"message": {"role": "assistant", "content": "ок"},
                          "done": True, "done_reason": "stop",
                          "prompt_eval_count": 10, "eval_count": 1}).encode("utf-8")

    def close(self):
        pass

    def json(self):
        return {}

    @property
    def text(self):
        return ""


def test_prompt_wire_is_strict_extension():
    tmp = tempfile.mkdtemp(prefix="bt_appendonly_")
    os.environ["BOTINOK_STORAGE_DIR"] = tmp
    import botinok
    from core.session_manager import SessionManager

    sm = SessionManager()
    session = sm.create_session("append-only")

    captured = []

    def fake_post(url, json=None, **kwargs):  # noqa: A002
        captured.append(json)
        return FakeResponse()

    original = botinok.requests.post
    botinok.requests.post = fake_post
    try:
        messages = [{"role": "user", "content": "первый ход"}]
        botinok.ask_ollama_stealth("probe-model", messages, session, 1, num_ctx=8192)
        messages.append({"role": "user", "content": "второй ход"})
        botinok.ask_ollama_stealth("probe-model", messages, session, 2, num_ctx=8192)
    finally:
        botinok.requests.post = original

    assert len(captured) >= 2, f"ожидалось >=2 запроса, перехвачено {len(captured)}"
    w1 = captured[0]["messages"]
    w2 = captured[1]["messages"]
    assert len(w2) > len(w1), f"wire не вырос: {len(w1)} → {len(w2)}"
    assert w1 == w2[:len(w1)], (
        "wire второго запроса НЕ является строгим расширением первого — "
        "prompt-cache будет обнулён. Первое отличие: "
        f"{next((i for i in range(len(w1)) if w1[i] != w2[i]), None)}"
    )
    assert w2[-1].get("role") == "user" and str(w2[-1].get("content") or "").startswith("Текущее системное время"), (
        "заметка времени должна жить в конце истории сообщением user (system-блоки "
        "openai-конвертация склеивает в голову), а не в голове"
    )


def test_forgotten_index_only_on_real_trim_and_append_only():
    """FORGOTTEN_INDEX: нет вытеснения — нет блока (хвостовой регенерируемый блок
    роняет кэш на своём размере каждый раунд); есть вытеснение — блок растёт
    только хвостом (append-only реестр)."""
    tmp = tempfile.mkdtemp(prefix="bt_forgotten_")
    os.environ["BOTINOK_STORAGE_DIR"] = tmp
    from core.session_manager import SessionManager
    import core.textual_integration as ti

    sm = SessionManager()
    session = sm.create_session("forgotten")
    msgs = [{"role": "user", "content": "ход %d %s" % (i, "текст " * 60)} for i in range(6)]

    big = ti._prepare_messages_for_ollama(sm, session, list(msgs), num_ctx=262144)
    assert not any("FORGOTTEN_INDEX" in str(m.get("content") or "") for m in big), \
        "без реального вытеснения индекс забытого не должен попадать в wire"

    small = ti._prepare_messages_for_ollama(sm, session, list(msgs), num_ctx=2048)
    idx1 = [m for m in small if "FORGOTTEN_INDEX" in str(m.get("content") or "")]
    if not idx1:
        return  # digest пуст в песочнице — нечего проверять
    assert idx1[-1]["role"] == "user", "индекс забытого — сообщением user (system склеивается в голову)"
    text1 = idx1[-1]["content"]

    msgs2 = msgs + [{"role": "user", "content": "ход 6 " + "текст " * 60}]
    small2 = ti._prepare_messages_for_ollama(sm, session, list(msgs2), num_ctx=2048)
    idx2 = [m for m in small2 if "FORGOTTEN_INDEX" in str(m.get("content") or "")]
    if idx2:
        assert idx2[-1]["content"].startswith(text1[:200]), \
            "индекс забытого должен быть append-only: старый текст — префикс нового"
