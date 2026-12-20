#!/usr/bin/env python3
"""Режимы возобновления сессии: «восстановить контекст» vs «без контекста».

Восстановление НЕ all-or-nothing: wire — цепочка блоков с хешами, движок сам
берёт наибольший общий префикс. plan_resume предлагает восстановление всегда,
когда есть сообщения, с честной ценой (reuse из кэша / дозаполнение). Отказ
только при отсутствии данных. Хвост прерванного хода доклеивается из
context.json.

Запуск: venv/bin/python -m pytest tests/test_resume_modes.py -q
"""

import json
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
    return pl


def _plan(sm, session, model="m1", num_ctx=8192):
    from core.resume_modes import plan_resume
    return plan_resume(sm, session, model=model, num_ctx=num_ctx,
                       tools_provider=lambda: [])


def test_no_data_offers_brief_only(tmp_path):
    os.environ["BOTINOK_SESSIONS_DIR"] = str(tmp_path)
    from core.session_manager import SessionManager
    sm = SessionManager()
    session = sm.create_session("без-данных")
    plan = _plan(sm, session)
    assert plan["can_restore"] is False
    assert "сообщен" in plan["reason"].lower()


def test_no_ledger_restorable_with_zero_reuse(tmp_path):
    """Нет метки — восстанавливать всё равно можно, просто reuse=0 (полный
    префил): движок принимает что сможет, all-or-nothing — бред."""
    sm, session = _setup(tmp_path)
    plan = _plan(sm, session)
    assert plan["can_restore"] is True, plan["reason"]
    assert plan["reuse_tokens"] == 0
    assert plan["tokens"] > 0
    assert "метк" in plan["note"].lower()


def test_matching_ledger_full_reuse(tmp_path):
    sm, session = _setup(tmp_path)
    _record(sm, session)
    plan = _plan(sm, session)
    assert plan["can_restore"] is True, plan["reason"]
    assert plan["shared_blocks"] == plan["recorded_blocks"]
    assert plan["reuse_tokens"] == plan["tokens"], \
        "полное совпадение метки должно давать reuse == tokens"
    assert plan["prefill_s"] in (None, 0) or plan["prefill_s"] == 0


def test_model_mismatch_restorable_but_no_reuse(tmp_path):
    sm, session = _setup(tmp_path)
    _record(sm, session)
    plan = _plan(sm, session, model="другая-модель")
    assert plan["can_restore"] is True, "смена модели — не отказ, а reuse=0"
    assert plan["reuse_tokens"] == 0
    assert "модел" in plan["note"].lower()


def test_stale_tail_spliced_and_restorable(tmp_path):
    """Прерванный ход: снапшот отстаёт от context.json — хвост доклеивается,
    восстановление предлагается."""
    sm, session = _setup(tmp_path)
    _record(sm, session)
    time.sleep(1.1)
    sm.update_context(session, "assistant", "прерванный ход не в снапшоте")
    plan = _plan(sm, session)
    assert plan["can_restore"] is True, plan["reason"]
    assert "доклеен" in plan["note"]
    assert any("прерванный ход" in str(m.get("content") or "")
               for m in plan["messages"]), "хвост не попал в сообщения"
    # метка соответствует снапшоту без хвоста — кандидат с хвостом всё равно
    # строгое расширение: reuse = весь записанный префикс
    assert plan["reuse_tokens"] > 0


def test_mutated_head_restorable_with_zero_reuse(tmp_path):
    """Голова кандидата не совпала с меткой — не отказ: reuse=0, полный префил."""
    sm, session = _setup(tmp_path)
    _record(sm, session, msgs=[{"role": "system", "content": "ДРУГАЯ голова"}]
            + MSGS[1:])
    plan = _plan(sm, session)
    assert plan["can_restore"] is True
    assert plan["reuse_tokens"] == 0
    assert "разошёлся" in plan["note"]


def test_trimmed_session_candidate_matches_battle_wire(tmp_path):
    """Тримнутая сессия: кандидат обязан считаться с wire_state — иначе
    «восстановить контекст» не предложили бы никогда (провед-кандидат режется
    глубже боевого провода, префикс расходится на нулевом блоке)."""
    os.environ["BOTINOK_SESSIONS_DIR"] = str(tmp_path)
    from core.session_manager import SessionManager
    sm = SessionManager()
    session = sm.create_session("trimmed")
    msgs = [{"role": "system", "content": "системник"}]
    for i in range(20):
        msgs.append({"role": "user", "content": f"ход {i} " + "а" * 4000})
        msgs.append({"role": "assistant", "content": f"отв {i} " + "б" * 4000})
    sm.save_messages_snapshot(session, msgs, model="m1", num_ctx=8000)
    # прод-подобие: есть реестр забытого → хвостовой блок стабилен с обеих сторон
    with open(os.path.join(session, "forgotten_index.json"), "w",
              encoding="utf-8") as f:
        json.dump([{"k": "w1:1", "l": ["окно 1 · file_system · turn_id=t1"]}], f)
    # боевой запрос: тримм пишет wire_state; метка — по фактическому проводу
    from core.textual_integration import _prepare_messages_for_ollama
    prepared = _prepare_messages_for_ollama(sm, session, msgs, num_ctx=8000)
    _record(sm, session, msgs=prepared, num_ctx=8000)
    plan = _plan(sm, session, num_ctx=8000)
    assert plan["can_restore"] is True, plan["reason"]
    # Эфемерный хвост (notice/FORGOTTEN-блок) живёт только в раунде тримма;
    # кандидат — следующий запрос — обязан совпасть со всем остальным.
    assert plan["shared_blocks"] >= plan["recorded_blocks"] - 1, \
        f"кандидат не совпал с боевым проводом: {plan['note']}"
    assert plan["reuse_tokens"] >= plan["tokens"] * 0.9


def test_merged_messages_resumes_from_wire_position(tmp_path):
    """Не «все блоки подряд»: head, отрезанный триммом, в восстановление
    не входит — контекст берётся с позиции последнего боевого провода."""
    os.environ["BOTINOK_SESSIONS_DIR"] = str(tmp_path)
    from core.session_manager import SessionManager
    from core.textual_integration import _prepare_messages_for_ollama
    from core.resume_modes import merged_messages
    sm = SessionManager()
    session = sm.create_session("pos")
    msgs = [{"role": "system", "content": "системник"}]
    for i in range(20):
        msgs.append({"role": "user", "content": f"ход {i} " + "а" * 4000})
        msgs.append({"role": "assistant", "content": f"отв {i} " + "б" * 4000})
    sm.save_messages_snapshot(session, msgs, model="m1", num_ctx=8000)
    _prepare_messages_for_ollama(sm, session, msgs, num_ctx=8000)  # пишет wire_state
    merged, _ = merged_messages(sm, session)
    assert len(merged) < len(msgs), "вернулась вся история — head не отрезан"
    assert merged[0]["role"] == "system", "голова обязана остаться"
    non_sys = [m for m in merged if m.get("role") != "system"]
    assert "ход 19" in str(non_sys[-2].get("content")) or \
        "отв 19" in str(non_sys[-1].get("content")), "хвост истории потерян"
    # первый не-system восстановленного — самый свежий провод, а не «ход 0»
    assert "ход 0" not in str(non_sys[0].get("content"))


if __name__ == "__main__":
    raise SystemExit("run: python -m pytest tests/test_resume_modes.py -q")


def test_media_ref_rehydrates_with_sniffed_mime(tmp_path):
    """Медиа из .bin-артефакта обязано возвращаться с настоящим MIME (по
    магическим байтам): octet-stream в image_url сервер карает 400."""
    os.environ["BOTINOK_SESSIONS_DIR"] = str(tmp_path)
    from core.session_manager import SessionManager
    sm = SessionManager()
    session = sm.create_session("media")
    png = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
    path = os.path.join(session, "artifacts", "media_image_deadbeef.bin")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    url = SessionManager._load_media_ref({"media_ref": path})
    assert url.startswith("data:image/png;base64,")
    import base64
    assert base64.b64decode(url.split(",", 1)[1]) == png
    # аудио тоже понюхаем
    wav = b"RIFF$\x00\x00\x00WAVEfmt " + b"\x00" * 50
    p2 = os.path.join(session, "artifacts", "media_audio_cafe.bin")
    with open(p2, "wb") as f:
        f.write(wav)
    assert SessionManager._load_media_ref({"media_ref": p2}).startswith("data:audio/wav;base64,")
