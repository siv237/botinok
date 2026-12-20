#!/usr/bin/env python3
"""
Тесты core/openai_compat.probe_reasoning (openai-ветка) на локальном
mock-сервере: перечень из 400 litellm-видa, шаг 2 подтверждает уровни
ответом 200,rejected-кандидаты отсекаются, порядок — как в перечне API.

Проверяются также ускорение (шаг 2 параллельный: суммарное время меньше
последовательного) и колбэк progress(done, total, label).

Запуск: venv/bin/python -u tests/test_probe_reasoning.py
"""

import http.server
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.openai_compat import probe_reasoning  # noqa: E402

FAILURES = []
VALID = {'off', 'low', 'high'}  # 'xhigh' сервер отклоняет на уровне моделей
SLEEP = 0.35
LIST_MSG = ("litellm.BadRequestError: OpenAIException - unknown reasoning effort "
            "'%s': use off, low, high or xhigh\n\n"
            "LiteLLM: model group 'test-model' failed with the error above.")


def check(name: str, cond: bool, extra: str = "") -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {extra}" if extra and not cond else ""))
    if not cond:
        FAILURES.append(name)


class Handler(http.server.BaseHTTPRequestHandler):
    hits = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
        val = body.get('reasoning_effort')
        Handler.hits.append(val)
        if val == '__probe__':
            code, msg = 400, LIST_MSG % '__probe__'
        elif val in VALID:
            time.sleep(SLEEP)
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            payload = json.dumps({'choices': [{'message': {'content': 'ok'}}]}).encode()
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        else:
            code, msg = 400, LIST_MSG % val
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        payload = json.dumps({'error': {'message': msg}}).encode()
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def main():
    httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}"

    events = []
    lock = threading.Lock()

    def progress(done, total, label):
        with lock:
            events.append((done, total, label))

    t0 = time.monotonic()
    info = probe_reasoning('openai', url, '', 'test-model', verify=True, progress=progress)
    elapsed = time.monotonic() - t0
    httpd.shutdown()

    print("probe_reasoning (mock litellm):")
    check("levels_valid_only", info == {'levels': ['off', 'low', 'high'], 'default': None},
          f"got={info}")
    check("order_as_in_list", (info or {}).get('levels') == ['off', 'low', 'high'])
    check("all_candidates_checked", set(Handler.hits) >= {'__probe__', 'off', 'low', 'high', 'xhigh'},
          f"hits={Handler.hits}")
    # Параллельность: 3 валидных кандидата спят по SLEEP; последовательно было
    # бы >= 3*SLEEP. Даем щедрый запас на медленных машинах.
    check("step2_parallel", elapsed < 3 * SLEEP, f"elapsed={elapsed:.2f}s serial>={3*SLEEP:.2f}s")
    with lock:
        evs = list(events)
    check("progress_started", evs and evs[0][0] == 0 and evs[0][1] == 1, f"evs={evs[:3]}")
    check("progress_total_set", any(t == 5 for _, t, _ in evs), f"evs={evs}")
    dones = [d for d, _, _ in evs]
    check("progress_monotonic", dones == sorted(dones) and dones[-1] == 5, f"dones={dones}")
    labels = [l for _, _, l in evs]
    check("progress_labels_named", {'off', 'low', 'high', 'xhigh'} <= set(labels), f"labels={labels}")

    if FAILURES:
        print(f"\nFAILED: {len(FAILURES)}: {FAILURES}")
        sys.exit(1)
    print("\nALL PASS")


if __name__ == '__main__':
    main()
