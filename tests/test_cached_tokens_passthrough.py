#!/usr/bin/env python3
"""Проброс usage.prompt_tokens_details.cached_tokens в done-чанк (openai_compat).

Без этого performance.log пишет cached_pct: 0 даже при живом кэше движка
(регресс живой сессии 2026-12-19: reused 86% при cached_pct 0).

Запуск: venv/bin/python -u tests/test_cached_tokens_passthrough.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import openai_compat  # noqa: E402
from core.openai_compat import OpenAIStreamResponse  # noqa: E402

FAILURES = []


def check(name: str, cond: bool, extra: str = "") -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {extra}" if extra and not cond else ""))
    if not cond:
        FAILURES.append(name)


class FakeResp:
    status_code = 200

    def __init__(self, lines):
        self._lines = lines

    def iter_lines(self):
        return iter(self._lines)


def sse(obj):
    return ("data: " + json.dumps(obj) + "\n\n").encode("utf-8")


def main() -> int:
    lines = [
        sse({"choices": [{"delta": {"content": "ок"}, "index": 0, "finish_reason": "stop"}]}),
        sse({"choices": [], "usage": {
            "prompt_tokens": 8325, "completion_tokens": 581,
            "prompt_tokens_details": {"cached_tokens": 7170},
        }}),
        b"data: [DONE]\n\n",
    ]
    out = [json.loads(l.decode("utf-8")) for l in OpenAIStreamResponse(FakeResp(lines)).iter_lines()]
    final = out[-1]
    check("stream_cached_mapped", final.get("prompt_eval_cached_count") == 7170, str(final)[:200])
    check("stream_prompt_mapped", final.get("prompt_eval_count") == 8325)

    lines_nodet = [
        sse({"choices": [{"delta": {"content": "ок"}, "index": 0, "finish_reason": "stop"}]}),
        sse({"choices": [], "usage": {"prompt_tokens": 100, "completion_tokens": 5}}),
        b"data: [DONE]\n\n",
    ]
    out2 = [json.loads(l.decode("utf-8")) for l in OpenAIStreamResponse(FakeResp(lines_nodet)).iter_lines()]
    check("stream_no_details_zero", out2[-1].get("prompt_eval_cached_count") == 0, str(out2[-1])[:200])

    class Cfg:
        @staticmethod
        def get(sec, key, fallback=None):
            return fallback

    class FakeSM:
        config = Cfg()

    class FakePost:
        def post(self, *a, **kw):
            class R:
                status_code = 200
                text = ""

                @staticmethod
                def json():
                    return {"choices": [{"message": {"role": "assistant", "content": "ок"}}],
                            "usage": {"prompt_tokens": 500, "completion_tokens": 9,
                                      "prompt_tokens_details": {"cached_tokens": 480}}}

                @staticmethod
                def raise_for_status():
                    pass
            return R()

    orig_requests = openai_compat.requests
    openai_compat.requests = FakePost()
    try:
        r = openai_compat.chat_once(FakeSM(), {"model": "m", "messages": []})
    finally:
        openai_compat.requests = orig_requests
    check("nonstream_cached_mapped", r.get("prompt_eval_cached_count") == 480, str(r)[:200])

    print(f"\n{'OK' if not FAILURES else 'FAILED: ' + ', '.join(FAILURES)}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())


def test_image_data_url_not_double_wrapped():
    """Готовый data URL (после rehydrate снапшота) не должен оборачиваться
    вторично — двойная обёртка даёт 400 Incorrect padding на сервере."""
    from core.openai_compat import _image_data_url
    full = "data:image/png;base64,iVBORw0KGgo="
    assert _image_data_url(full, "image/jpeg") == full
    assert _image_data_url("iVBORw0KGgo=", "image/png") == "data:image/png;base64,iVBORw0KGgo="
