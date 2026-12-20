#!/usr/bin/env python3
"""
Тесты core/openai_compat.parse_reasoning_error: разбор перечня уровней
рассуждения из сообщений API об ошибке значения.

Главный регресс: litellm-формулировка «use off, low, high or xhigh» с
хвостом «LiteLLM: model group 'test-model' failed…» — раньше не распознавалась
вовсе (ни один маркер), а при наивном маркере «use» кавычный хвост подмешивал
имя модельной группы в уровни.

Запуск: venv/bin/python -u tests/test_parse_reasoning_error.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.openai_compat import parse_reasoning_error  # noqa: E402

FAILURES = []


def check(name: str, cond: bool, extra: str = "") -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {extra}" if extra and not cond else ""))
    if not cond:
        FAILURES.append(name)


LITELLM = ("litellm.BadRequestError: OpenAIException - unknown reasoning effort "
           "'__probe__': use off, low, high or xhigh\n\n"
           "LiteLLM: model group 'test-model' failed with the error above. "
           "No fallback was attempted.")

CASES = [
    # (имя, текст, ожидаемые уровни, ожидаемый default)
    ("litellm_use", LITELLM, ['off', 'low', 'high', 'xhigh'], None),
    ("litellm_use_json_escaped_nl",
     "unknown reasoning effort '__probe__': use off, low, high or xhigh\\n\\n"
     "LiteLLM: model group \\\"test-model\\\" failed.",
     ['off', 'low', 'high', 'xhigh'], None),
    ("litellm_use_oneline_tail",
     "unknown reasoning effort '__probe__': use off, low, high or xhigh. "
     "LiteLLM: model group 'test-model' failed.",
     ['off', 'low', 'high', 'xhigh'], None),
    ("quoted_one_of",
     'Invalid value: expected one of: "low", "medium", "high".',
     ['low', 'medium', 'high'], None),
    ("bare_with_default",
     "must be xhigh (default), medium, and low.. received model group=xx",
     ['xhigh', 'medium', 'low'], 'xhigh'),
    ("openai_supported_values",
     "Unsupported value: 'reasoning_effort' does not support 'xhigh' with this "
     "model. Supported values are: 'minimal', 'low', 'medium', and 'high'.",
     ['minimal', 'low', 'medium', 'high'], None),
    ("ollama_bool_echo",
     "invalid type: boolean `\"__probe__\"`, expected a boolean",
     [], None),
    ("no_marker", "server exploded", [], None),
    ("multiline_list",
     "must be one of:\n'low'\n'medium'\n\nTail: 'junk-model' failed",
     ['low', 'medium'], None),
    ("echo_not_leaked",
     "Invalid value '__probe__': must be one of: 'low', 'high'",
     ['low', 'high'], None),
    ("stop_words_filtered",
     "must be one of: 'low', 'medium' or 'high'. Expected one of the following values.",
     ['low', 'medium', 'high'], None),
    # Будущие формулировки и имена уровней — без правок кода:
    ("future_phrasing_turbo",
     "supported levels: turbo, quantum, zen",
     ['turbo', 'quantum', 'zen'], None),
    ("future_pipe_sep",
     "thinking budget pick from: fast|balanced|deep",
     ['fast', 'balanced', 'deep'], None),
    ("future_adjacent_quoted",
     "reasoning_effort must be one of 'none' 'low' 'medium'",
     ['none', 'low', 'medium'], None),
    ("future_pick_from",
     "reasoning_effort 'ultra' is not valid. Pick from: minimal, low, high",
     ['minimal', 'low', 'high'], None),
    ("longest_run_wins",
     "model group 'test-model' failed. use off, low, high or xhigh",
     ['off', 'low', 'high', 'xhigh'], None),
    ("single_word_not_trusted",
     "LiteLLM: model group 'test-model' failed",
     [], None),
]

print("parse_reasoning_error:")
for name, text, exp_levels, exp_default in CASES:
    levels, default = parse_reasoning_error(text)
    check(name, levels == exp_levels and default == exp_default,
          f"got={(levels, default)} want={(exp_levels, exp_default)}")

if FAILURES:
    print(f"\nFAILED: {len(FAILURES)}: {FAILURES}")
    sys.exit(1)
print("\nALL PASS")
