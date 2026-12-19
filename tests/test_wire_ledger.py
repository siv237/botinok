#!/usr/bin/env python3
"""Метка непрерывности wire (wire_ledger.json).

Хеши блоков wire (block_hashes) делались для проверки инварианта «строгое
расширение» (test_prompt_append_only.py). Здесь они становятся постоянной
меткой сессии: последний отправленный wire записывается в сессию, а перед
восстановлением контекста кандидат сверяется с меткой — можно ли слать
историю в надежде на переиспользование кэша движка.

Запуск: venv/bin/python -m pytest tests/test_wire_ledger.py -q
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _mk_session(tmp):
    os.environ["BOTINOK_SESSIONS_DIR"] = tmp
    from core.session_manager import SessionManager
    sm = SessionManager()
    return sm, sm.create_session("ledger")


def _payload(msgs, model="m1", num_ctx=8192, tools=None):
    pl = {"model": model, "messages": msgs, "stream": True,
          "options": {"num_ctx": num_ctx}}
    if tools is not None:
        pl["tools"] = tools
    return pl


def test_record_and_last(tmp_path):
    from core import wire_ledger
    sm, session = _mk_session(str(tmp_path))
    msgs = [{"role": "system", "content": "голова"},
            {"role": "user", "content": "ход"}]
    wire_ledger.record_request(session, _payload(msgs))
    rec = wire_ledger.last_record(session)
    assert rec is not None
    assert rec["model"] == "m1"
    assert rec["num_ctx"] == 8192
    assert len(rec["blocks"]) == 2  # S: + user


def test_extension_is_restorable(tmp_path):
    from core import wire_ledger
    sm, session = _mk_session(str(tmp_path))
    msgs = [{"role": "system", "content": "голова"},
            {"role": "user", "content": "ход1"}]
    wire_ledger.record_request(session, _payload(msgs))
    cand = msgs + [{"role": "assistant", "content": "ответ1"},
                   {"role": "user", "content": "ход2"}]
    res = wire_ledger.check_continuity(session, _payload(cand))
    assert res["ok"] is True
    assert res["shared"] == res["recorded_len"]


def test_head_mutation_breaks(tmp_path):
    from core import wire_ledger
    sm, session = _mk_session(str(tmp_path))
    msgs = [{"role": "system", "content": "голова"},
            {"role": "user", "content": "ход1"}]
    wire_ledger.record_request(session, _payload(msgs))
    cand = [{"role": "system", "content": "голова (другая)"},
            {"role": "user", "content": "ход1"},
            {"role": "user", "content": "ход2"}]
    res = wire_ledger.check_continuity(session, _payload(cand))
    assert res["ok"] is False
    assert res["shared"] == 0


def test_model_and_ctx_mismatch(tmp_path):
    from core import wire_ledger
    sm, session = _mk_session(str(tmp_path))
    msgs = [{"role": "user", "content": "ход"}]
    wire_ledger.record_request(session, _payload(msgs))
    assert wire_ledger.check_continuity(
        session, _payload(msgs, model="other"))["ok"] is False
    assert wire_ledger.check_continuity(
        session, _payload(msgs, num_ctx=4096))["ok"] is False


def test_no_ledger_not_restorable(tmp_path):
    from core import wire_ledger
    sm, session = _mk_session(str(tmp_path))
    res = wire_ledger.check_continuity(
        session, _payload([{"role": "user", "content": "x"}]))
    assert res["ok"] is False
    assert "метк" in res["reason"].lower()


def test_trailing_tail_allowed(tmp_path):
    """Хвост-реплики (forgotten-блок, памятки) после точки метки не ломают её:
    метка — префикс кандидата, а не равенство."""
    from core import wire_ledger
    sm, session = _mk_session(str(tmp_path))
    msgs = [{"role": "system", "content": "S"},
            {"role": "user", "content": "u1"}]
    wire_ledger.record_request(session, _payload(msgs))
    cand = msgs + [{"role": "user", "content": "FORGOTTEN_INDEX ..."}]
    assert wire_ledger.check_continuity(session, _payload(cand))["ok"] is True


def test_rolling_checksum_matches(tmp_path):
    """Накопительная контрольная сумма: равные префиксы → равные H на той же
    глубине; расхождение блока меняет H и все последующие."""
    from core import wire_ledger
    a = ["b1", "b2", "b3"]
    b = ["b1", "b2", "b3", "b4"]
    ra, rb = wire_ledger.rolling_chain(a), wire_ledger.rolling_chain(b)
    assert ra == rb[:3]
    assert ra[-1] != rb[-1]
    c = ["b1", "X", "b3"]
    rc = wire_ledger.rolling_chain(c)
    assert rc[0] == ra[0] and rc[1] != ra[1]
    # метка хранит накопительную сумму последнего wire
    sm, session = _mk_session(str(tmp_path))
    msgs = [{"role": "user", "content": "ход"}]
    wire_ledger.record_request(session, _payload(msgs))
    rec = wire_ledger.last_record(session)
    assert rec["rolling"] == wire_ledger.rolling_chain(rec["blocks"])[-1]


if __name__ == "__main__":
    raise SystemExit("run: python -m pytest tests/test_wire_ledger.py -q")
