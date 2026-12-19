"""Метка непрерывности wire-промпта (wire_ledger.json в папке сессии).

Движки с префикс-кэшем (Strata/llama.cpp) переиспользуют KV только когда
прошлый запрос — полный префикс нового. Перед «восстановлением контекста»
после рестарта клиента надо знать: будет ли пересобранный wire строгим
расширением последнего отправленного. Для этого каждый запрос пишет в сессию
метку — хеши блоков wire (core.openai_compat.block_hashes) и накопительную
контрольную сумму цепочки H_i = sha256(H_{i-1} ‖ block_i).

Хранится только последний wire-снимок (цепочка блоков сама является полной
историей префикса). check_continuity сверяет кандидата: ok=True означает
«метка — префикс кандидата, кэш движка переиспользуется».
"""

from __future__ import annotations

import hashlib
import json
import os
import time

LEDGER_NAME = "wire_ledger.json"


def block_hashes(payload: dict) -> list:
    """Хеши блоков payload в порядке следования (S:, T:, по сообщению)."""
    from core.openai_compat import block_hashes as _bh
    return _bh(payload)


def rolling_chain(blocks: list) -> list:
    """Накопительная контрольная сумма: H_i = sha256(H_{i-1} ‖ block_i)."""
    out = []
    prev = ""
    for b in blocks:
        prev = hashlib.sha256((prev + str(b)).encode("utf-8")).hexdigest()
        out.append(prev)
    return out


def _path(session_path: str) -> str:
    return os.path.join(session_path, LEDGER_NAME)


def record_request(session_path: str, payload: dict) -> None:
    """Записать метку фактически отправленного wire (вызывать перед POST)."""
    try:
        blocks = block_hashes(payload)
        rolling = rolling_chain(blocks)
        entry = {
            "t": time.time(),
            "model": str(payload.get("model") or ""),
            "num_ctx": (payload.get("options") or {}).get("num_ctx"),
            "blocks": blocks,
            "rolling": rolling[-1] if rolling else "",
        }
        tmp = _path(session_path) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
        os.replace(tmp, _path(session_path))
    except Exception:
        pass


def last_record(session_path: str):
    try:
        with open(_path(session_path), encoding="utf-8") as f:
            rec = json.load(f)
        if isinstance(rec, dict) and isinstance(rec.get("blocks"), list):
            return rec
    except (OSError, json.JSONDecodeError):
        pass
    return None


def common_prefix_len(a: list, b: list) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def check_continuity(session_path: str, candidate_payload: dict) -> dict:
    """Сверяет кандидат с меткой. Возвращает ok/shared/reason.

    ok=True ⇔ модель и num_ctx те же и блоки метки — префикс блоков кандидата
    (тогда движок переиспользует кэш всего записанного префикса).
    """
    res = {"ok": False, "shared": 0, "recorded_len": 0, "candidate_len": 0,
           "reason": ""}
    rec = last_record(session_path)
    if rec is None:
        res["reason"] = "нет метки непрерывности (wire_ledger.json)"
        return res
    cand_blocks = block_hashes(candidate_payload)
    res["recorded_len"] = len(rec["blocks"])
    res["candidate_len"] = len(cand_blocks)
    res["shared"] = common_prefix_len(rec["blocks"], cand_blocks)
    cand_model = str(candidate_payload.get("model") or "")
    if rec.get("model") and cand_model and rec["model"] != cand_model:
        res["reason"] = f"модель сменилась: {rec['model']} → {cand_model}"
        return res
    cand_ctx = (candidate_payload.get("options") or {}).get("num_ctx")
    if rec.get("num_ctx") is not None and cand_ctx is not None \
            and int(rec["num_ctx"]) != int(cand_ctx):
        res["reason"] = ("размер контекста сменился: "
                         f"{rec['num_ctx']} → {cand_ctx}")
        return res
    if res["shared"] < res["recorded_len"]:
        res["reason"] = (f"префикс разошёлся на блоке {res['shared']} "
                         f"из {res['recorded_len']}")
        return res
    res["ok"] = True
    return res
