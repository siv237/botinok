#!/usr/bin/env python3
"""Арбитр контекста: адаптивная модель скорости + гистерезис тримма.

Скорость префилла нигде не захардкожена: EMA из (prompt−cached)/prompt_ms
собственных замеров (performance.log), как k-оценщик токенов.
См. wiki/concepts/prompt_cache_fall_plan.md.

Запуск: venv/bin/python -m pytest tests/test_context_arbitrator.py -q
"""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import core.textual_integration as ti


def _reset_state():
    ti._speed_state["by_model"].clear()
    ti._speed_state["current"] = None
    ti._token_k_state["by_model"].clear()
    ti._token_k_state["current"] = 1.0


def test_speed_ema_and_guards():
    _reset_state()
    assert ti._update_prefill_speed("m", 1000, 0, 1000) == 1000.0
    assert ti.get_model_prefill_rate("m") == 1000.0
    # EMA: следующее наблюдение 2000 → 0.7·1000 + 0.3·2000 = 1300
    ti._update_prefill_speed("m", 2000, 0, 1000)
    assert abs(ti.get_model_prefill_rate("m") - 1300.0) < 1e-6
    # слишком мало свежих токенов — не наблюдение
    assert ti._update_prefill_speed("m", 1000, 990, 500) is None
    # нет времени / нет токенов / мусор по диапазону
    assert ti._update_prefill_speed("m", 1000, 0, 0) is None
    assert ti._update_prefill_speed("m", 0, 0, 100) is None
    assert ti._update_prefill_speed("m", 10_000_000, 0, 1000) is None
    # неизвестная модель — фолбэк на последнее известное (current)
    assert ti.get_model_prefill_rate("другая") == 1300.0
    ti._speed_state["current"] = None
    assert ti.get_model_prefill_rate("другая") is None


def test_calibrate_logs_speed_and_restores(tmp_path):
    _reset_state()
    msgs = [{"role": "user", "content": "x" * 400}]  # оценка ~100 токенов
    # prompt_eval_count=200 (k_obs=2, в допуске), cached=0, prompt_ms=200
    # → 200 свежих за 0.2 с = 1000 fresh tok/s
    ti.calibrate_token_estimator("м1", 200, msgs,
                                 persist_path=str(tmp_path / "performance.log"),
                                 cached_count=0, prompt_ms=200)
    log = (tmp_path / "performance.log").read_text(encoding="utf-8")
    ev = json.loads(log.strip().splitlines()[-1])
    assert ev["type"] == "token_calibration"
    assert ev["prompt_ms"] == 200
    assert ev["fresh_tok_s"] == 1000.0
    _reset_state()
    assert ti.restore_token_calibration(str(tmp_path / "performance.log"), "м1")
    assert ti.get_model_prefill_rate("м1") == 1000.0


class _Cfg:
    def __init__(self, low=None):
        self.low = low

    def get(self, section, opt, fallback=None):
        if opt.lower() == "contextlowwater" and self.low is not None:
            return self.low
        return fallback


class _SM:
    def __init__(self, low=None):
        self.config = _Cfg(low)


def _mk_msgs(n_turns, turn_chars=4000):
    msgs = [{"role": "system", "content": "системник"}]
    for i in range(n_turns):
        msgs.append({"role": "user", "content": f"ход {i} " + "а" * turn_chars})
        msgs.append({"role": "assistant", "content": f"отв {i} " + "б" * turn_chars})
    return msgs


def test_hysteresis_cuts_deep():
    msgs = _mk_msgs(20)
    # бюджет ~ 0.9·num_ctx−reserve; num_ctx=8000 → budget=7200−1200=6000
    out = ti._prepare_messages_for_ollama(_SM(), "/nonexistent-sess", msgs, num_ctx=8000)
    kept_hist = [m for m in out if m.get("role") != "system"]
    kept_tok = sum(ti._estimate_message_tokens(m) for m in kept_hist)
    # гистерезис: остаток обязан лечь заметно ниже бюджета (цель ~0.65·6000=3900),
    # а не впритык к 6000, как при откусывании перелива
    assert kept_tok <= 6000
    fresh = ti._prepare_messages_for_ollama(_SM(low="0.95"), "/nonexistent-sess", msgs, num_ctx=8000)
    kept_shallow = sum(ti._estimate_message_tokens(m) for m in fresh if m.get("role") != "system")
    assert kept_tok < kept_shallow  # низкая планка режет глубже высокой


def test_trim_decision_logged(tmp_path):
    _reset_state()
    msgs = _mk_msgs(20)
    ti._prepare_messages_for_ollama(_SM(), str(tmp_path), msgs, num_ctx=8000)
    lines = [json.loads(l) for l in (tmp_path / "performance.log").read_text(encoding="utf-8").splitlines() if l.strip()]
    dec = [l for l in lines if l.get("type") == "context_trim_decision"]
    assert dec, "нет записи о решении арбитра"
    assert dec[-1]["low_water"] == 0.65
    assert dec[-1]["kept_tokens"] > 0
    assert dec[-1]["est_refill_s"] is None  # замеров скорости в тесте нет — честно None


def test_no_trim_no_decision(tmp_path):
    msgs = _mk_msgs(2, turn_chars=100)
    ti._prepare_messages_for_ollama(_SM(), str(tmp_path), msgs, num_ctx=8000)
    p = tmp_path / "performance.log"
    assert not p.exists() or "context_trim_decision" not in p.read_text(encoding="utf-8")


def test_user_guarantee_survives_hysteresis():
    msgs = _mk_msgs(30)
    msgs.append({"role": "assistant", "content": "голый ассистент без user"})
    out = ti._prepare_messages_for_ollama(_SM(), "/nonexistent-sess", msgs, num_ctx=8000)
    assert any(m.get("role") == "user" and str(m.get("content") or "").strip() for m in out)


def test_openai_stream_prompt_ms():
    from core.openai_compat import OpenAIStreamResponse
    import time

    class _Resp:
        status_code = 200

        def iter_lines(self):
            yield b'data: {"choices":[{"delta":{"content":"hi"}}]}'
            yield b'data: {"choices":[{"delta":{"content":" there"}}],"finish_reason":"stop"}'
            yield b'data: {"usage":{"prompt_tokens":123,"completion_tokens":2}}'
            yield b'data: [DONE]'

    st = time.monotonic() - 0.05
    sr = OpenAIStreamResponse(_Resp(), t_start=st)
    done = None
    for line in sr.iter_lines():
        d = json.loads(line)
        if d.get("done"):
            done = d
    assert done and done["prompt_eval_count"] == 123
    assert done.get("prompt_ms", 0) >= 40  # ≥ 45ms назад отравили t_start, минус люфт
