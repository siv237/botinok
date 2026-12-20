#!/usr/bin/env python3
"""Тримм по проводу, а не по всей истории (регресс 2026-12-20).

Сессия 20261220_174606_visual_run: после первого законного тримма история
(append-only) навсегда осталась больше бюджета, и арбитр «сжимал» каждый
запрос — 85 решений тримма подряд, 85 переписанных артефактов одного и
того же выреза, лента «🧹 Память подожата» каждую минуту при занятом
контексте 43%. Плюс гигантские user-ходы (95–117k ток.) вылетали целыми
сегментами, оставляя ~120k окна пустовать.

Проверяется:
  * событие тримма — только при реальном изменении выреза (дедуп);
  * рост провода в пределах бюджета не порождает тримм;
  * артефакт содержит только НОВЫЕ вырезанные сообщения;
  * остаток бюджета добирается юнитами гигантского сегмента (нет сирот);
  * компакция по запросу модели отклоняется на свободном контексте
    (COMPACT_DECLINED) и исполняется при высокой занятости.

Запуск: venv/bin/python -m pytest tests/test_wire_trim_state.py -q
"""

import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import core.textual_integration as ti


class _Cfg:
    def get(self, section, opt, fallback=None):
        return fallback


class _SM:
    def __init__(self):
        self.config = _Cfg()
        self.artifacts = {}

    def save_artifact(self, session_path, name, data):
        self.artifacts[name] = data
        return os.path.join(session_path, "artifacts", name)


def _reset():
    ti._compression_stats.update({"tokens": 0, "trims": 0, "resets": 0, "manual": 0,
                                  "last_reason": ""})


def _turn(i, chars=4000):
    return [{"role": "user", "content": f"ход {i} " + "а" * chars},
            {"role": "assistant", "content": f"отв {i} " + "б" * chars}]


def _hist(n_turns, chars=4000):
    msgs = [{"role": "system", "content": "системник"}]
    for i in range(n_turns):
        msgs += _turn(i, chars)
    return msgs


def _decisions(session):
    p = os.path.join(session, "performance.log")
    if not os.path.exists(p):
        return []
    return [json.loads(l) for l in open(p, encoding="utf-8") if "context_trim_decision" in l]


def test_second_identical_call_is_not_a_new_compression(tmp_path):
    """Второй запрос с той же историей — ноль новых триммов/артефактов/записей."""
    _reset()
    sm = _SM()
    sess = str(tmp_path)
    msgs = _hist(20)  # заведомо больше бюджета num_ctx=8000 (budget 6000)
    ti._prepare_messages_for_ollama(sm, sess, msgs, num_ctx=8000)
    assert ti._compression_stats["trims"] == 1
    n_art, n_dec = len(sm.artifacts), len(_decisions(sess))
    assert n_art == 1 and n_dec == 1

    out2 = ti._prepare_messages_for_ollama(sm, sess, msgs, num_ctx=8000)
    assert ti._compression_stats["trims"] == 1, "повторный расчёт засчитан новым сжатием"
    assert len(sm.artifacts) == n_art and len(_decisions(sess)) == n_dec
    # провод не изменился
    kept2 = [m for m in out2 if m.get("role") != "system"
             and "FORGOTTEN" not in str(m.get("content") or "")
             and "сокращён" not in str(m.get("content") or "")]
    assert kept2, "пустой провод"


def test_growth_within_budget_does_not_trim(tmp_path):
    """После тримма малый прирост (в пределах бюджета) — не сжатие вовсе."""
    _reset()
    sm = _SM()
    sess = str(tmp_path)
    msgs = _hist(20)
    ti._prepare_messages_for_ollama(sm, sess, msgs, num_ctx=8000)
    assert ti._compression_stats["trims"] == 1
    msgs += [{"role": "user", "content": "маленький ход"},
             {"role": "assistant", "content": "ок"}]
    ti._prepare_messages_for_ollama(sm, sess, msgs, num_ctx=8000)
    assert ti._compression_stats["trims"] == 1, "рост внутри бюджета породил тримм"
    assert len(_decisions(sess)) == 1


def test_next_trim_drops_more_and_artifact_has_only_new(tmp_path):
    """Новый тримм — только новые вырезанные сообщения в артефакте."""
    _reset()
    sm = _SM()
    sess = str(tmp_path)
    msgs = _hist(20)
    ti._prepare_messages_for_ollama(sm, sess, msgs, num_ctx=8000)
    first_art = json.loads(next(iter(sm.artifacts.values())))
    first_contents = {str(m.get("content"))[:40] for m in first_art}

    msgs += _hist(0)  # no-op
    for i in range(30, 40):
        msgs += _turn(i)
    time.sleep(1.05)  # уникальное имя артефакта (секундное разрешение)
    ti._prepare_messages_for_ollama(sm, sess, msgs, num_ctx=8000)
    assert ti._compression_stats["trims"] == 2, "реальный перелив не породил тримм"
    assert len(sm.artifacts) == 2
    second_art = json.loads(sorted(sm.artifacts.items())[-1][1])
    second_contents = {str(m.get("content"))[:40] for m in second_art}
    assert not (second_contents & first_contents), \
        "артефакт повторного тримма содержит уже вырезанное ранее"


def test_giant_segment_filled_by_units_not_dropped_whole(tmp_path):
    """Гигантский ход не вылетает целиком: остаток цели добирается юнитами."""
    _reset()
    sm = _SM()
    sess = str(tmp_path / "g")
    os.makedirs(sess, exist_ok=True)
    # budget=6000, цель low_water=3900. Свежий маленький ход ~100 ток.,
    # гигантский сегмент — 20 юнитов по ~400 ток. (8k). Без добирания keep
    # остановился бы на ~100 ток. (цель 3900 не собрать целым сегментом).
    msgs = [{"role": "system", "content": "системник"},
            {"role": "user", "content": "старый ход"}]
    giant = [{"role": "user", "content": "гигантский ход"}]
    for u in range(20):
        giant.append({"role": "assistant", "content": "",
                      "tool_calls": [{"id": f"c{u}", "type": "function",
                                      "function": {"name": "file_system",
                                                   "arguments": json.dumps({"p": "х" * 1500})}}]})
        giant.append({"role": "tool", "tool_call_id": f"c{u}", "content": "R" * 1500})
    msgs += giant
    msgs += [{"role": "user", "content": "свежий ход " + "с" * 300},
             {"role": "assistant", "content": "ответ " + "т" * 300}]

    out = ti._prepare_messages_for_ollama(sm, sess, msgs, num_ctx=8000)
    kept = [m for m in out if m.get("role") != "system"
            and "FORGOTTEN" not in str(m.get("content") or "")
            and "сокращён" not in str(m.get("content") or "")]
    kept_tok = sum(ti._estimate_message_tokens(m) for m in kept)
    # без добирания юнитами было бы ~250 ток.; с добиранием — близко к 3900
    assert kept_tok > 3000, f"юниты не добирают бюджет: kept={kept_tok}"
    # инвариант: ни одного tool-ответа без своего assistant.tool_calls
    declared = set()
    for m in kept:
        if m.get("role") == "assistant":
            for tc in (m.get("tool_calls") or []):
                declared.add(tc["id"])
    for m in kept:
        if m.get("role") == "tool":
            assert m.get("tool_call_id") in declared, "сирота tool без assistant"


def test_compact_declined_on_free_context(tmp_path):
    """Компакция по запросу модели на свободном контексте — отказ с цифрами."""
    _reset()
    sm = _SM()
    sess = str(tmp_path)
    msgs = _hist(2, chars=200)  # ~пара сотен токенов при num_ctx 8000 (~3%)
    with open(os.path.join(sess, "compact_request.json"), "w", encoding="utf-8") as f:
        json.dump({"blocks": "1", "note": "почисти"}, f)
    s, brief = ti.apply_pending_compacts(sm, sess, msgs, num_ctx=8000)
    assert s.startswith("COMPACT_DECLINED"), f"ожидался отказ, получено: {s!r}"
    assert "%" in s and "ток" in s, "в отказе нет честных цифр занятости"
    assert ti._compression_stats["manual"] == 0, "отказ засчитан как сжатие"
    assert not any(n.startswith("context_compact") for n in sm.artifacts)
    assert msgs[-1]["role"] == "user" and msgs[-1]["content"].startswith("COMPACT_DECLINED")
    n_notes = sum(1 for m in msgs if str(m.get("content", "")).startswith("COMPACT_DECLINED"))
    # повторный запрос подряд — заметка дедуплицируется (не плодит копии)
    with open(os.path.join(sess, "compact_request.json"), "w", encoding="utf-8") as f:
        json.dump({"blocks": "1"}, f)
    ti.apply_pending_compacts(sm, sess, msgs, num_ctx=8000)
    assert sum(1 for m in msgs if str(m.get("content", "")).startswith("COMPACT_DECLINED")) == n_notes == 1


def test_compact_executes_when_full(tmp_path):
    """При высокой занятости компакция по запросу исполняется по-прежнему."""
    _reset()
    sm = _SM()
    sess = str(tmp_path)
    msgs = _hist(12, chars=4000)  # ~>0.6·8000
    used = sum(ti._estimate_message_tokens(m) for m in msgs)
    assert used >= ti.COMPACT_MIN_USED_PCT * 8000
    with open(os.path.join(sess, "compact_request.json"), "w", encoding="utf-8") as f:
        json.dump({"blocks": "1,2"}, f)
    s, brief = ti.apply_pending_compacts(sm, sess, msgs, num_ctx=8000)
    assert s.startswith("COMPACTED_BLOCKS"), f"компакция не исполнилась: {s!r}"[:120]
    assert ti._compression_stats["manual"] == 1
    assert any(n.startswith("context_compact") for n in sm.artifacts)


def test_wire_state_absent_falls_back_to_full_history(tmp_path):
    """Нет state (новая сессия/ресет) — детерминированный пересчёт от истории."""
    _reset()
    sm = _SM()
    sess = str(tmp_path)
    msgs = _hist(20)
    out1 = ti._prepare_messages_for_ollama(sm, sess, msgs, num_ctx=8000)
    os.remove(os.path.join(sess, "wire_state.json"))
    out2 = ti._prepare_messages_for_ollama(sm, sess, msgs, num_ctx=8000)
    k1 = [m for m in out1 if m.get("role") != "system"]
    k2 = [m for m in out2 if m.get("role") != "system"]
    assert [str(m.get("content"))[:40] for m in k1] == [str(m.get("content"))[:40] for m in k2]
