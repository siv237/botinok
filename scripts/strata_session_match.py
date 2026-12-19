#!/usr/bin/env python3
"""Сопоставление шагов сессии ботинка с журналом запросов страты.

Страта отдаёт per-request журнал по HTTP:
    GET {engine}/metrics?requests=all  (Bearer-ключ в STRATA_TOKEN)
Поле time — unix epoch. Логи сессии (~/.botinok/sessions/*/performance.log)
пишут naive локальное время (Asia/Vladivostok, UTC+10).

Скрипт приводит оба источника к UTC+10, склеивает calib-события сессии с
запросами движка по prompt_tokens и печатает, где reused перестаёт
догонять предыдущий prompt (strict extension сломан).

Использование:
    python3 scripts/strata_session_match.py [DIR_СЕССИИ] [--engine URL] [--token KEY] [--tz 10]
Без аргумента — последняя сессия в ~/.botinok/sessions.
"""
import argparse
import datetime as dt
import glob
import json
import os
import urllib.request

# Эндпоинт движка и ключ не хардкодим: они в /etc/strata-exporter.json на
# сервере-экспортёре (Grafana), либо в переменных окружения ниже.
DEFAULT_ENGINE = os.environ.get("STRATA_ENGINE", "")
DEFAULT_TOKEN = os.environ.get("STRATA_TOKEN", "")


def fetch_requests(engine, token):
    req = urllib.request.Request(engine.rstrip("/") + "/metrics?requests=all")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=15) as r:
        return sorted(json.loads(r.read())["requests"], key=lambda x: x["time"])


def load_session_events(session_dir):
    events = []
    with open(os.path.join(session_dir, "performance.log")) as f:
        for line in f:
            j = json.loads(line)
            t = dt.datetime.fromisoformat(j["time"])
            if j.get("type") == "token_calibration":
                events.append((t, j["prompt_eval_count"], "LLM-ответ", j))
            else:
                events.append((t, None, "шаг: " + str(j.get("step")), j))
    return events


def latest_session():
    dirs = [d for d in glob.glob(os.path.expanduser("~/.botinok/sessions/*")) if os.path.isdir(d)]
    return max(dirs, key=os.path.getmtime)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session", nargs="?", default=None)
    ap.add_argument("--engine", default=DEFAULT_ENGINE)
    ap.add_argument("--token", default=DEFAULT_TOKEN)
    ap.add_argument("--tz", type=int, default=10, help="смещение локального времени, часов (Владивосток=10)")
    args = ap.parse_args()

    session_dir = args.session or latest_session()
    tz = dt.timezone(dt.timedelta(hours=args.tz))
    events = load_session_events(session_dir)
    if not events:
        raise SystemExit("пустой performance.log")
    t0 = events[0][0].replace(tzinfo=tz).timestamp() - 300
    t1 = events[-1][0].replace(tzinfo=tz).timestamp() + 5

    reqs = [r for r in fetch_requests(args.engine, args.token) if t0 <= r["time"] <= t1]
    used = set()

    print(f"сессия: {session_dir}")
    print(f"движок: {args.engine}  запросов в окне: {len(reqs)}\n")
    hdr = f"{'время(+%d)' % args.tz:<10} {'prompt':>7} {'reused':>7} {'hit%':>5} {'dur,s':>7} {'prev':>7} {'утечка':>7}  событие"
    print(hdr)
    print("-" * len(hdr))
    prev_prompt = None
    for t, ptok, label, _ in events:
        r = None
        if ptok is not None:
            for cand in reqs:
                if id(cand) in used:
                    continue
                if abs(cand["prompt_tokens"] - ptok) <= 2 and abs(cand["time"] - t.replace(tzinfo=tz).timestamp()) < 300:
                    r = cand
                    used.add(id(cand))
                    break
        if r is None:
            print(f"{t.strftime('%H:%M:%S'):<10} {'':>7} {'':>7} {'':>5} {'':>7} {'':>7} {'':>7}  {label}")
            continue
        leak = (prev_prompt - r["reused"]) if prev_prompt is not None else r["prompt_tokens"]
        flag = "  <== РАЗРЫВ" if leak > 0 and prev_prompt is not None else ""
        print(
            f"{dt.datetime.fromtimestamp(r['time'], tz).strftime('%H:%M:%S'):<10} "
            f"{r['prompt_tokens']:>7} {r['reused']:>7} {100*r['reused']/max(r['prompt_tokens'],1):>5.0f} "
            f"{r['duration_s']:>7.1f} {prev_prompt if prev_prompt else 0:>7} {leak:>7}  {label}{flag}"
        )
        prev_prompt = r["prompt_tokens"]


if __name__ == "__main__":
    main()
