#!/usr/bin/env python3
"""model_char_rate: скорость по символам модельского вывода (net_meter).

Запуск: venv/bin/python -u tests/test_net_meter_model_rate.py
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import net_meter  # noqa: E402

FAILURES = []


def check(name, cond, extra=""):
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" — {extra}" if extra and not cond else ""))
    if not cond:
        FAILURES.append(name)


def main():
    check("empty_is_zero", net_meter.model_char_rate() == 0.0)
    net_meter.add_model_chars(0)
    check("zero_ignored", len(net_meter._model_samples) == 0)
    for _ in range(10):
        net_meter.add_model_chars(24)
        time.sleep(0.02)
    rate = net_meter.model_char_rate(window=3.0)
    check("flowing_positive", rate > 100.0, f"rate={rate:.0f}")
    # Пачка из 3000 символов за миллисекунды (буферизация сети) не должна
    # давать десятки тысяч: делитель не меньше min_span.
    net_meter._model_samples.clear()
    for _ in range(3):
        net_meter.add_model_chars(1000)
    burst = net_meter.model_char_rate(window=3.0, min_span=1.0)
    check("burst_bounded", burst <= 3000.0 + 1.0, f"burst={burst:.0f}")
    # Редкие сэмплы: окно расширяется назад до min_span по имеющимся данным.
    net_meter._model_samples.clear()
    t = time.time()
    net_meter._model_samples.append((t - 2.0, 500))
    net_meter._model_samples.append((t - 1.0, 500))
    net_meter._model_samples.append((t, 500))
    wide = net_meter.model_char_rate(window=0.5, min_span=1.0)
    check("window_extends_back", 900.0 <= wide <= 1100.0, f"wide={wide:.0f}")
    net_meter._model_samples.clear()
    net_meter._model_samples.append((time.time() - 10.0, 500))
    check("stale_expired", net_meter.model_char_rate(window=3.0) == 0.0)
    # Регресс IndexError: оба сэмпла старше окна — recent пуст.
    net_meter._model_samples.clear()
    t = time.time()
    net_meter._model_samples.append((t - 8.0, 1))
    net_meter._model_samples.append((t - 3.05, 1))
    check("all_outside_window_zero", net_meter.model_char_rate(window=3.0) == 0.0)
    print("\n" + ("OK" if not FAILURES else "FAILED: " + ", ".join(FAILURES)))
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
