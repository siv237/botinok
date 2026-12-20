#!/usr/bin/env python3
"""
Тесты ускорения мастера: _probe_paths и discover_model_endpoints опрашивают
точки входа ПАРАЛЛЕЛЬНО (иначе N путей × таймаут = «зависание») и отдают
живой progress(done, total, path). Приоритет при успехе нескольких путей —
за порядком кандидатов (канонический важнее угаданного).

Запуск: venv/bin/python -u tests/test_wizard_parallel_probe.py
"""

import http.server
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.config_wizard import ConfigWizard  # noqa: E402

FAILURES = []
DELAY = 0.35
# Рабочие точки входа: /v1/models (канонический) и /inference/v1/models.
WORKING = {'/v1/models', '/inference/v1/models'}


def check(name: str, cond: bool, extra: str = "") -> None:
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {extra}" if extra and not cond else ""))
    if not cond:
        FAILURES.append(name)


class Handler(http.server.BaseHTTPRequestHandler):
    hits = []

    def log_message(self, *args):
        pass

    def do_GET(self):
        Handler.hits.append(self.path)
        time.sleep(DELAY)
        if self.path in WORKING:
            payload = json.dumps({'data': [{'id': 'm1', 'max_input_tokens': 4096}]}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        else:
            self.send_response(404)
            self.send_header('Content-Length', '0')
            self.end_headers()


def main():
    httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}"

    w = ConfigWizard.__new__(ConfigWizard)  # без SessionManager: только сетевые методы

    print("_probe_paths / discover_model_endpoints (mock, 8 путей × DELAY):")

    events = []
    t0 = time.monotonic()
    models, api_base, cert_err, net_err = w._probe_paths(
        [f"{url}/v1/models", f"{url}/nope/models", f"{url}/models"],
        '', True, progress=lambda d, t, p: events.append((d, t, p)))
    el = time.monotonic() - t0
    # api_base — корень без /v1 (рантайм дописывает сам) — сверяем с url.
    check("probe_paths_success", models and api_base.rstrip('/') == url,
          f"api_base={api_base} models={models}")
    # Последовательно было бы >= 3*DELAY (пути) + DELAY (чат-проб) + DELAY
    # (/props); параллельно пути дают один DELAY, дальше фазы идущие.
    check("probe_paths_fast", el < 3 * DELAY,
          f"elapsed={el:.2f}s seq>={5*DELAY:.2f}s")
    check("probe_paths_progress", any(d == 3 and t == 3 for d, t, _ in events),
          f"evs={events}")

    Handler.hits.clear()
    events.clear()
    t0 = time.monotonic()
    found = w.discover_model_endpoints(url, '', True,
                                       progress=lambda d, t, p: events.append((d, t, p)))
    el = time.monotonic() - t0
    bases = [b for b, _ in found]
    check("discover_found_both", len(found) == 2, f"found={bases}")
    # Канонический /v1/models идёт раньше угаданного /inference/v1/models —
    # порядок кандидатов сохранён, несмотря на параллельный опрос.
    check("discover_order_canonical_first", bases[0].rstrip('/') == url, f"bases={bases}")
    n = len(w._candidate_model_urls(url))
    check("discover_parallel", el < n * DELAY * 0.7, f"elapsed={el:.2f}s seq>={n*DELAY:.2f}s")
    check("discover_progress_complete", events and events[-1][0] == events[-1][1],
          f"evs={events[-2:]}")

    httpd.shutdown()
    if FAILURES:
        print(f"\nFAILED: {len(FAILURES)}: {FAILURES}")
        sys.exit(1)
    print("\nALL PASS")


if __name__ == '__main__':
    main()
