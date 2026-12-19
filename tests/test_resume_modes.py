#!/usr/bin/env python3
"""Режимы возобновления сессии: «восстановить контекст» vs «без контекста».

plan_resume решает, можно ли предложить «восстановить контекст»: нужен точный
снапшот messages.json (не stale) и метка непрерывности wire, чья накопительная
контрольная сумма подтверждает: отправляемый кандидат — строгое расширение
последнего wire, значит движок примет его из кэша.

Запуск: venv/bin/python -m pytest tests/test_resume_modes.py -q
"""

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

MSGS = [
    {"role": "system", "content": "BOTINOK identity"},
    {"role": "user", "content": "первый ход"},
    {"role": "assistant", "content": "ответ1"},
    {"role": "user", "content": "второй ход"},
]


def _setup(tmp):
    os.environ["BOTINOK_SESSIONS_DIR"] = str(tmp)
    from core.session_manager import SessionManager
    sm = SessionManager()
    session = sm.create_session("resume")
    sm.save_messages_snapshot(session, MSGS, model="m1", num_ctx=8192)
    return sm, session


def _record(sm, session, msgs=None, model="m1", num_ctx=8192):
    from core import wire_ledger
    pl = {"model": model, "messages": msgs if msgs is not None else MSGS,
          "stream": True, "options": {"num_ctx": num_ctx}}
    wire_ledger.record_request(session, pl)


def _plan(sm, session, model="m1", num_ctx=8192):
    from core.resume_modes import plan_resume
    return plan_resume(sm, session, model=model, num_ctx=num_ctx,
                       tools_provider=lambda: [])


def test_no_snapshot_offers_brief_only(tmp_path):
    os.environ["BOTINOK_SESSIONS_DIR"] = str(tmp_path)
    from core.session_manager import SessionManager
    sm = SessionManager()
    session = sm.create_session("без-снапшота")
    plan = _plan(sm, session)
    assert plan["can_restore"] is False
    assert "снапшот" in plan["reason"].lower()


def test_snapshot_without_ledger_not_restorable(tmp_path):
    sm, session = _setup(tmp_path)
    plan = _plan(sm, session)
    assert plan["can_restore"] is False
    assert "метк" in plan["reason"].lower()


def test_snapshot_with_matching_ledger_restorable(tmp_path):
    sm, session = _setup(tmp_path)
    _record(sm, session)
    plan = _plan(sm, session)
    assert plan["can_restore"] is True, plan["reason"]
    assert plan["tokens"] > 0
    assert plan["messages"]


def test_model_mismatch_not_restorable(tmp_path):
    sm, session = _setup(tmp_path)
    _record(sm, session)
    plan = _plan(sm, session, model="другая-модель")
    assert plan["can_restore"] is False
    assert "модел" in plan["reason"].lower()


def test_stale_snapshot_not_restorable(tmp_path):
    sm, session = _setup(tmp_path)
    _record(sm, session)
    time.sleep(1.1)
    sm.update_context(session, "assistant", "прерванный ход не в снапшоте")
    plan = _plan(sm, session)
    assert plan["can_restore"] is False
    assert "прерван" in plan["reason"].lower()


def test_mutated_head_not_restorable(tmp_path):
    """Снапшот цел, но кандидат не совпадает с меткой (голова изменилась)."""
    sm, session = _setup(tmp_path)
    _record(sm, session, msgs=[{"role": "system", "content": "ДРУГАЯ голова"}]
            + MSGS[1:])
    plan = _plan(sm, session)
    assert plan["can_restore"] is False


if __name__ == "__main__":
    raise SystemExit("run: python -m pytest tests/test_resume_modes.py -q")
