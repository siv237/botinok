"""Реконструкция трассы сессии из её папки (для trace_view и веб-зеркала)."""
import ast
import base64
import glob
import json
import os
import re
import sys
from datetime import datetime


def iso_ms(s):
    try:
        return int(datetime.fromisoformat(s).timestamp() * 1000)
    except (ValueError, TypeError):
        return None


def extract_image(res_str, assets_dir, cid):
    """Достаёт image_data из результата инструмента в файл, возвращает (url, kb, текст)."""
    if "image_data" not in res_str:
        return None, 0, res_str
    obj = None
    try:
        obj = json.loads(res_str)
    except (json.JSONDecodeError, ValueError):
        try:
            obj = ast.literal_eval(res_str)
        except (ValueError, SyntaxError, MemoryError):
            obj = None
    if not isinstance(obj, dict) or not obj.get("image_data"):
        return None, 0, res_str
    raw = base64.b64decode("".join(str(obj["image_data"]).split()), validate=False)
    ext = "png"
    if raw[:3] == b"\xff\xd8\xff":
        ext = "jpg"
    elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        ext = "webp"
    elif raw[:4] == b"GIF8":
        ext = "gif"
    os.makedirs(assets_dir, exist_ok=True)
    url = f"trace_assets/{cid}.{ext}"
    dest = os.path.join(assets_dir, f"{cid}.{ext}")
    if not os.path.exists(dest):
        with open(dest, "wb") as f:
            f.write(raw)
    note = " ".join(f"{k}: {str(v)[:120]}" for k, v in obj.items() if k != "image_data")
    return url, round(len(raw) / 1024, 1), note or "изображение"


def load_session(path, assets_dir=None):
    with open(os.path.join(path, "messages.json"), encoding="utf-8") as f:
        meta = json.load(f)
    with open(os.path.join(path, "context.json"), encoding="utf-8") as f:
        ctx = json.load(f)

    user_turns = []
    for e in ctx.get("history", []):
        if e.get("role") == "user":
            t = iso_ms(e.get("timestamp"))
            if t:
                user_turns.append({"t": t, "s": str(e.get("content") or "")[:400]})

    calls, open_calls = [], {}
    tools_log = os.path.join(path, "tools.log")
    if not os.path.exists(tools_log):
        tools_log = os.path.join(path, "tools_calls.log")
    if os.path.exists(tools_log):
        with open(tools_log, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                t = iso_ms(ev.get("timestamp"))
                cid = ev.get("call_id")
                if t is None or not cid:
                    continue
                if ev.get("status") == "running":
                    open_calls[cid] = {"t0": t, "tool": ev.get("tool", "?"),
                                       "args": json.dumps(ev.get("arguments") or {}, ensure_ascii=False)[:400]}
                elif ev.get("status") in ("completed", "aborted"):
                    st = open_calls.pop(cid, {"t0": t, "tool": ev.get("tool", "?"), "args": ""})
                    res_full = str(ev.get("full_result") or "")
                    img, ikb, note = (None, 0, res_full)
                    if assets_dir:
                        img, ikb, note = extract_image(res_full, assets_dir, cid)
                    res = (note or res_full)[:1200]
                    calls.append({"t": st["t0"], "d": max(0, t - st["t0"]), "tool": st["tool"],
                                  "sz": float(ev.get("size_kb") or 0), "st": ev.get("status"),
                                  "args": st["args"], "res": res, "img": img, "ikb": ikb})

    samples = []
    with open(os.path.join(path, "performance.log"), encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "token_calibration" and ev.get("prompt_eval_count"):
                t = iso_ms(ev.get("time"))
                if t:
                    samples.append({"t": t, "n": ev["prompt_eval_count"]})

    resets, trims = [], []
    for p in glob.glob(os.path.join(path, "artifacts", "context_overflow_full_*.json")):
        try:
            resets.append(int(os.path.basename(p).rsplit("_", 1)[1].split(".")[0]) * 1000)
        except ValueError:
            pass
    for p in glob.glob(os.path.join(path, "artifacts", "context_trim_*.json")):
        try:
            trims.append(int(os.path.basename(p).rsplit("_", 1)[1].split(".")[0]) * 1000)
        except ValueError:
            pass

    stages = []
    sig_p = os.path.join(path, "signatures.json")
    if os.path.exists(sig_p):
        try:
            with open(sig_p, encoding="utf-8") as f:
                for s in json.load(f):
                    t = iso_ms(s.get("ts"))
                    if t:
                        stages.append({"t": t, "goal": str(s.get("goal") or ""),
                                       "done": str(s.get("done") or ""),
                                       "status": str(s.get("status") or ""),
                                       "entities": [str(x) for x in (s.get("entities") or [])][:12]})
        except (json.JSONDecodeError, OSError):
            pass
    if not stages:
        for c in calls:
            if c["tool"] != "sign_step":
                continue
            try:
                a = json.loads(c["args"])
            except (json.JSONDecodeError, ValueError):
                a = {}
            stages.append({"t": c["t"], "goal": str(a.get("goal") or ""),
                           "done": str(a.get("done") or ""),
                           "status": str(a.get("status") or ""),
                           "entities": [str(x) for x in (a.get("entities") or [])][:12]})

    data = {
        "id": ctx.get("session_id") or os.path.basename(path.rstrip("/")),
        "model": meta.get("model", "?"),
        "limit": meta.get("context_limit") or 0,
        "calls": sorted(calls, key=lambda c: c["t"]),
        "users": sorted(user_turns, key=lambda u: u["t"]),
        "samples": sorted(samples, key=lambda s: s["t"]),
        "stages": sorted(stages, key=lambda s: s["t"]),
        "resets": sorted(resets),
        "trims": sorted(trims),
    }
    return data


