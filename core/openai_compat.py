# -*- coding: utf-8 -*-
"""Адаптер OpenAI-совместимых API (llama-server, vLLM, OpenAI и т.д.) для botinok.

Включается в config.cfg:

    [Ollama]
    backend = openai
    baseurl = http://localhost:8080

При backend = openai все запросы идут на {baseurl}/v1/chat/completions,
стрим конвертируется из SSE в формат Ollama /api/chat на лету.
"""
import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests


def is_openai_backend(sm):
    try:
        return sm.config.get('Ollama', 'Backend', fallback='ollama').strip().lower() in ('openai', 'openai-compatible')
    except Exception:
        return False


# Единственный захардкоженный режим — клиентский auto: не отправлять параметр.
REASONING_AUTO = 'auto'


def _chat_probe_status(path, api_key, model, verify=True, timeout=15):
    """Статус реального chat-запроса к модели (max_tokens=1) или None при
    сетевой ошибке."""
    headers = {'Content-Type': 'application/json'}
    if api_key:
        headers['Authorization'] = f'Bearer {api_key}'
    try:
        r = requests.post(path, headers=headers, verify=verify, timeout=timeout,
                          json={'model': model,
                                'messages': [{'role': 'user', 'content': '.'}],
                                'max_tokens': 1})
        return r.status_code
    except Exception:
        return None


def classify_chat_models(backend, url, api_key, entries, verify=True, progress=None):
    """Определяет совместимость моделей с ботинком (чат-LLM) по ФАКТИЧЕСКОМУ
    типу, а не по именам:

    - Ollama: собственные capabilities сервера (embedding-модели не имеют
      'completion') — авторитетно, без запросов;
    - OpenAI-совместимые: объявленные mode/type врут (litellm пишет 'chat'
      и эмбеддингам), поэтому каждая модель проверяется настоящим чат-запросом
      (max_tokens=1): 200 — чат, 4xx «does not support chat/generate» — не чат.
      Сетевые сбои модель не исключают (chat=True).

    progress(done, total, label) — необязательный колбэк живого прогресса.

    Каждой записи добавляется флаг 'chat'."""
    out = []
    for e in (entries or []):
        ent = dict(e) if isinstance(e, dict) else {'id': str(e)}
        caps = ent.get('capabilities')
        if isinstance(caps, list) and caps:
            ent['chat'] = any(c in caps for c in ('completion', 'tools', 'thinking'))
        out.append(ent)
    if backend not in ('openai', 'openai-compatible'):
        return out
    need = [e for e in out if 'chat' not in e and e.get('id')]
    if not need:
        return out
    base = (url or '').rstrip('/')
    paths = []
    if base.endswith('/v1'):
        paths.append(f"{base}/chat/completions")
    paths.append(f"{base}/v1/chat/completions")
    paths.append(f"{base}/chat/completions")
    # Найти рабочий путь на первой модели (404 = путь неверный).
    if progress is not None:
        try:
            progress(0, len(need), 'ищу рабочий путь')
        except Exception:
            pass
    path = None
    first_st = None
    for p in dict.fromkeys(paths):
        st = _chat_probe_status(p, api_key, need[0]['id'], verify)
        if st in (200, 400, 422):
            path, first_st = p, st
            break
    if path is None:
        for e in need:
            e['chat'] = True  # сервер недоступен — не исключаем вслепую
        return out
    # Параллельно: при десятках моделей последовательный перебор с
    # таймаутами выглядит как зависание мастера.
    def _probe(item):
        i, e = item
        return i, (first_st if i == 0
                   else _chat_probe_status(path, api_key, e['id'], verify, timeout=10))

    done = 0
    with ThreadPoolExecutor(max_workers=min(8, len(need))) as pool:
        for i, st in pool.map(_probe, list(enumerate(need))):
            e = need[i]
            e['chat'] = (st == 200) if st in (200, 400, 422) else True
            done += 1
            if progress is not None:
                try:
                    progress(done, len(need), e['id'])
                except Exception:
                    pass
    return out


def filter_chat_models(entries):
    """Оставить только chat-совместимые (по флагу classify_chat_models /
    capabilities). Если фильтр не оставил ничего — отдаём исходный список."""
    entries = list(entries or [])
    kept = [e for e in entries if (e.get('chat', True) if isinstance(e, dict) else True)]
    return kept or entries
# Служебные слова перечислений API, не являющиеся уровнями.
_REASONING_STOP = {'and', 'or', 'the', 'of', 'following', 'value', 'values',
                   'type', 'types', 'expected', 'input', 'default', 'one',
                   'ctx', 'msg', 'loc', 'error', 'code', 'param', 'null'}


def parse_reasoning_error(text):
    """Разбирает сообщение API об ошибочном значении рассуждения: возвращает
    (уровни, дефолт_или_None). Ни формулировки, ни уровни не захардкожены:
    сообщение сканируется целиком и берётся САМАЯ ДЛИННАЯ цепочка токенов,
    соединённых разделителями (запятая/точка с запятой/слэш/and/or), —
    кавычные токены могут стоять и подряд. Поэтому перечни разобратся в
    любой будущей формулировке («use …», «pick from …», «supported levels
    …» — что угодно) и с любыми будущими именами уровней: что API сам
    перечислил, то и попадает в список. Зондируемое значение '__probe__'
    не проходит форму токена и эхом в список не попадает. Цепочка из одного
    слова не заслуживает доверия (чаще это мусор сообщения, чем перечень).
    true/false (Ollama) отображаются в on/none. Единственный хардкод —
    auto (клиентский режим «не отправлять»)."""
    import re as _re
    # Экранированные кавычки JSON-обёртки (\"high\") иначе рвут пары кавычек.
    tl = (text or '').lower().replace('\\"', '"')
    tok_re = _re.compile(r'^[a-z][a-z0-9_-]{1,15}$')
    # Кавычный токен принимается только если его содержимое само похоже на
    # имя уровня: иначе JSON-обёртка ошибки («{"message": "…"}») схлопнулась
    # бы в один гигантский токен и проглотила перечень внутри сообщения.
    pat = _re.compile(
        r"'(?P<q1>[a-z][a-z0-9_-]{1,15})'|\"(?P<q2>[a-z][a-z0-9_-]{1,15})\""
        r"|(?P<sep>[,;/|]|\band\b|\bor\b)"
        r"|(?P<bare>[a-z][a-z0-9_-]{1,15})"
        r"|(?P<ws>\s+)"
    )
    runs = []  # (уровни, default) всех достоверных перечней сообщения
    cur, cur_def, last_quoted, sep_seen = [], None, False, True

    def flush():
        nonlocal cur, cur_def
        if len(cur) >= 2:
            runs.append((cur, cur_def))
        cur, cur_def = [], None

    pos, n = 0, len(tl)
    while pos < n:
        m = pat.match(tl, pos)
        if m is None:
            # Любой посторонний символ (буква «я», цифра, точка, скобка) —
            # конец цепочки: хвост JSON-ошибки в перечень не попадает.
            flush()
            last_quoted, sep_seen = False, True
            pos += 1
            continue
        pos = m.end()
        if m.lastgroup == 'ws':
            continue
        if m.lastgroup == 'sep':
            sep_seen = True
            continue
        word = m.group('q1') if m.group('q1') is not None else m.group('q2')
        quoted = word is not None
        if word is None:
            word = m.group('bare')
        word = {'false': 'none', 'true': 'on'}.get(word, word)
        if not tok_re.match(word) or word in _REASONING_STOP:
            flush()
            last_quoted, sep_seen = False, True
            continue
        is_def = False
        dm = _re.match(r'\s*\(default\)', tl[pos:])
        if dm:
            is_def = True
            pos += dm.end()
        if cur and (sep_seen or (quoted and last_quoted)):
            if word not in cur:
                cur.append(word)
        else:
            flush()
            cur.append(word)
        if is_def:
            cur_def = word
        last_quoted, sep_seen = quoted, False
    flush()
    if not runs:
        return [], None
    levels, default = max(runs, key=lambda r: len(r[0]))
    if default not in levels:
        default = None
    return levels, default


def probe_reasoning(backend, url, api_key, model, verify=True, progress=None):
    """Определяет реально поддерживаемые данной моделью уровни рассуждения.

    Двухступенчатый зонд, потому что «поддержка» бывает на двух слоях:
    валидатор прокси может принимать значение синтаксически (например
    'minimal'), а группа моделей отклонять его на исполнении. Шаг 1 —
    заведомо неверное значение: ответ 400 даёт синтаксический перечень
    кандидатов. Шаг 2 — каждое кандидатное значение отправляется НА САМОМ
    СЕБЕ (max_tokens=1, генерация ничтожна) ПАРАЛЛЕЛЬНО (иначе визард
    висит по секунде на каждый уровень): 200 — уровень действительно
    работает, 400 — нет, а текст 400 даёт авторитетный список уровня
    моделей и пометку (default). Итог — объединение подтверждённых 200;
    порядок — как в перечне API.

    progress(done, total, label) — необязательный колбэк для живого
    отображения проверки (вызывается из рабочего потока).

    Возвращает {'levels': [...], 'default': str|None}; levels пуст, если
    API принимает любое значение молча; None, если данных получить не
    удалось. Отсутствие настройки — не ошибка, а дефолт auto."""
    headers = {'Content-Type': 'application/json'}
    if api_key:
        headers['Authorization'] = f'Bearer {api_key}'

    def _notify(done, total, label):
        if progress is not None:
            try:
                progress(done, total, label)
            except Exception:
                pass

    def _ask(path, value, stream_off=False):
        pl = {'model': model,
              'messages': [{'role': 'user', 'content': '.'}],
              'max_tokens': 1}
        if stream_off:
            pl['stream'] = False
        pl['reasoning_effort'] = value
        return requests.post(path, headers=headers, verify=verify, timeout=15, json=pl)

    if backend in ('openai', 'openai-compatible'):
        base = (url or '').rstrip('/')
        paths = []
        if base.endswith('/v1'):
            paths.append(f"{base}/chat/completions")
        paths.append(f"{base}/v1/chat/completions")
        paths.append(f"{base}/chat/completions")
        for path in dict.fromkeys(paths):
            _notify(0, 1, 'ищу перечень уровней')
            try:
                r = _ask(path, '__probe__')
            except Exception:
                continue
            if r.status_code == 200:
                # Прокси молча принимает всё — реальный перечень неизвестен.
                return {'levels': [], 'default': None}
            if r.status_code != 400:
                continue
            candidates, default = parse_reasoning_error(r.text)
            if not candidates:
                continue
            # Шаг 2: проверяем каждый кандидат на самой модели. В список
            # поддержки попадают ТОЛЬКО значения, подтверждённые ответом
            # 200; текст 400 используется лишь для пометки дефолта.
            total = 1 + len(candidates)
            _notify(1, total, candidates[0])
            ok, model_default, done = set(), default, 1
            with ThreadPoolExecutor(max_workers=min(4, len(candidates))) as pool:
                futures = {pool.submit(_ask, path, cand): cand for cand in candidates}
                for fut in as_completed(futures):
                    cand = futures[fut]
                    done += 1
                    try:
                        r2 = fut.result()
                    except Exception:
                        _notify(done, total, cand)
                        continue
                    if r2.status_code == 200:
                        ok.add(cand)
                    elif r2.status_code == 400:
                        _, dflt = parse_reasoning_error(r2.text)
                        if dflt:
                            model_default = dflt
                    _notify(done, total, cand)
            supported = [c for c in candidates if c in ok]
            if model_default not in supported:
                model_default = None
            return {'levels': supported, 'default': model_default}
        return None
    try:
        _notify(0, 1, 'опрашиваю ollama')
        r = requests.post(f"{(url or '').rstrip('/')}/api/chat", headers=headers,
                          verify=verify, timeout=15, json={
                              'model': model,
                              'messages': [{'role': 'user', 'content': '.'}],
                              'stream': False,
                              'options': {'num_predict': 1},
                              'think': '__probe__',
                          })
        _notify(1, 1, 'готово')
        if r.status_code == 400:
            levels, default = parse_reasoning_error(r.text)
            return {'levels': levels, 'default': default}
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Кэш определённых уровней рассуждения: медленный зонд (проверка каждого
# значения на модели) выполняется один раз, результат хранится на диске
# рядом с config.cfg и мгновенно питает визард и горячее меню в TUI.
# ---------------------------------------------------------------------------

_REASONING_CACHE_TTL = 30 * 24 * 3600  # месяц; устаревание лечится рантайм-фолбэком


def _reasoning_cache_path(sm):
    cfg = getattr(sm, 'config_path', None) or os.path.expanduser('~/.config/botinok/config.cfg')
    return os.path.join(os.path.dirname(cfg) or '.', 'reasoning_cache.json')


def reasoning_cache_key(backend, url, model):
    return f"{backend}|{(url or '').rstrip('/')}|{model}"


def load_cache_entry(sm, key, ttl=_REASONING_CACHE_TTL):
    """Общая запись кэша (reasoning_cache.json) по ключу или None."""
    try:
        with open(_reasoning_cache_path(sm), encoding='utf-8') as f:
            data = json.load(f)
        ent = data.get(key)
        if not isinstance(ent, dict):
            return None
        if time.time() - float(ent.get('ts', 0)) > ttl:
            return None
        return ent
    except Exception:
        return None


def save_cache_entry(sm, key, payload):
    try:
        path = _reasoning_cache_path(sm)
        data = {}
        try:
            with open(path, encoding='utf-8') as f:
                data = json.load(f)
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
        data[key] = dict(payload)
        data[key]['ts'] = time.time()
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def load_reasoning_cache(sm, key):
    """Закэшированный {'levels', 'default'} по ключу или None."""
    ent = load_cache_entry(sm, key)
    if not isinstance(ent, dict) or 'levels' not in ent:
        return None
    return {'levels': list(ent.get('levels') or []), 'default': ent.get('default')}


def save_reasoning_cache(sm, key, info):
    save_cache_entry(sm, key, {
        'levels': list((info or {}).get('levels') or []),
        'default': (info or {}).get('default'),
    })


def probe_reasoning_cached(sm, backend, url, api_key, model, verify=True, force=False,
                           progress=None):
    """probe_reasoning с дисковым кэшем: быстрый путь для визарда и меню."""
    key = reasoning_cache_key(backend, url, model)
    if not force:
        cached = load_reasoning_cache(sm, key)
        if cached is not None:
            return cached
    info = probe_reasoning(backend, url, api_key, model, verify=verify, progress=progress)
    if info is not None:
        save_reasoning_cache(sm, key, info)
    return info


def get_reasoning_effort(sm):
    """Настроенный уровень рассуждения или None (= auto, параметр не шлём)."""
    try:
        eff = (sm.config.get('Ollama', 'ReasoningEffort', fallback='auto') or '').strip().lower()
    except Exception:
        return None
    return eff if eff and eff != 'auto' else None


def apply_native_think(sm, payload):
    """Для нативного Ollama /api/chat: добавляет 'think' по настройке.

    none -> false, on/true -> true, low/medium/high/max -> строка-уровень.
    При auto (не задано) payload не меняется — текущее поведение.
    """
    eff = get_reasoning_effort(sm)
    if eff is None:
        return payload
    if eff == 'none':
        payload['think'] = False
    elif eff in ('on', 'true'):
        payload['think'] = True
    else:
        payload['think'] = eff
    return payload


def _api_url(sm, path='/v1/chat/completions'):
    base = sm.config.get('Ollama', 'BaseUrl', fallback='http://localhost:11434').rstrip('/')
    return f"{base}{path}"


def _api_headers(sm, extra=None):
    headers = {'Content-Type': 'application/json'}
    api_key = sm.config.get('Ollama', 'ApiKey', fallback='').strip()
    if api_key:
        headers['Authorization'] = f'Bearer {api_key}'
    if extra:
        headers.update(extra)
    return headers


def _parse_tool_args(raw):
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return {'_raw': raw}


def to_openai_messages(messages):
    out = []
    counter = 0
    for m in messages:
        role = m.get('role')
        if role not in ('system', 'user', 'assistant', 'tool'):
            continue
        msg = {'role': role}
        content = m.get('content')
        if isinstance(content, list):
            content = ' '.join(
                p.get('text', '') for p in content if isinstance(p, dict)
            )
        # Мультимодальный контент: аудио (input_audio) или изображения (image_url).
        # Нативный Ollama-транспорт для аудио — поле `audios` (base64 WAV, см. PR #15243);
        # здесь по маркеру media_kind распознаём его и переводим в OpenAI-формат.
        images = m.get('images') or []
        audios = m.get('audios') or []
        if m.get('media_kind') == 'audio' and audios:
            msg['content'] = [
                {'type': 'text', 'text': content or ''},
                {
                    'type': 'input_audio',
                    'input_audio': {
                        'data': audios[0],
                        'format': 'wav',
                    },
                },
            ]
        elif images:
            parts = [{'type': 'text', 'text': content or ''}]
            for img in images:
                parts.append({
                    'type': 'image_url',
                    'image_url': {'url': _image_data_url(img, m.get('mime_type', 'image/jpeg'))},
                })
            msg['content'] = parts
        else:
            msg['content'] = content or ''
        if role == 'assistant' and m.get('tool_calls'):
            tcs = []
            for tc in m['tool_calls']:
                fn = tc.get('function', {}) or {}
                args = fn.get('arguments', {})
                if not isinstance(args, str):
                    args = json.dumps(args or {}, ensure_ascii=False)
                counter += 1
                tcs.append({
                    'id': tc.get('id') or f'call_{counter}',
                    'type': 'function',
                    'function': {'name': fn.get('name'), 'arguments': args},
                })
            msg['tool_calls'] = tcs
        if role == 'tool':
            if m.get('tool_call_id'):
                msg['tool_call_id'] = m['tool_call_id']
            if m.get('name'):
                msg['name'] = m['name']
        # Поле thinking в историю OpenAI API не передается
        out.append(msg)
    return out


def _to_openai_payload(ollama_payload, sm=None):
    msgs = to_openai_messages(ollama_payload.get('messages', []))
    # Многие шаблоны чата (Qwen и др.) допускают только один system-блок
    # в начале. Склеиваем все системные сообщения в одно.
    system_parts = [m['content'] for m in msgs
                    if m.get('role') == 'system' and m.get('content')]
    if len(system_parts) > 1:
        merged = "\n\n".join(system_parts)
        msgs = ([{'role': 'system', 'content': merged}] +
                [m for m in msgs if m.get('role') != 'system'])
    pl = {
        'model': ollama_payload.get('model'),
        'messages': msgs,
        'stream': bool(ollama_payload.get('stream')),
    }
    tools = ollama_payload.get('tools')
    if tools:
        pl['tools'] = tools  # определения инструментов уже в OpenAI-формате
    opts = ollama_payload.get('options') or {}
    if opts.get('num_predict'):
        pl['max_tokens'] = opts['num_predict']
    if pl['stream']:
        pl['stream_options'] = {'include_usage': True}
    if sm is not None:
        eff = get_reasoning_effort(sm)
        if eff:
            pl['reasoning_effort'] = eff
    return pl


class OpenAIStreamResponse:
    """Обертка над SSE-стримом /v1/chat/completions.

    Имитирует requests.Response с iter_lines(), отдающим NDJSON-чанки в
    формате Ollama /api/chat, чтобы код botinok работал без изменений.
    """

    def __init__(self, resp, t_start=None):
        self._resp = resp
        self.status_code = resp.status_code
        # Замер TTFT: t_start — момент до POST. prompt_ms ≈ очередь + префилл:
        # время до первого видимого токена. Нужен адаптивной оценке скорости.
        self._t_start = t_start
        self._first_tok_t = None

    def close(self):
        try:
            self._resp.close()
        except Exception:
            pass

    def json(self):
        return self._resp.json()

    @property
    def text(self):
        return getattr(self._resp, 'text', '')

    def iter_lines(self):
        tool_calls_acc = {}
        usage = {}
        finish_reason = None

        for raw in self._resp.iter_lines():
            if not raw:
                continue
            line = raw.decode('utf-8', errors='replace') if isinstance(raw, bytes) else raw
            if line.startswith('event:'):
                continue
            data = line[5:].strip() if line.startswith('data:') else line.strip()
            if not data:
                continue
            if data == '[DONE]':
                break
            try:
                chunk = json.loads(data)
            except json.JSONDecodeError:
                continue

            u = chunk.get('usage')
            if isinstance(u, dict) and u:
                usage = u

            choices = chunk.get('choices') or []
            delta = {}
            if choices:
                c = choices[0] or {}
                delta = c.get('delta') or {}
                fr = c.get('finish_reason')
                if fr:
                    finish_reason = fr
                # НЕ выходим по finish_reason: чанк с usage приходит следующим

            for tc in delta.get('tool_calls') or []:
                idx = tc.get('index', 0)
                acc = tool_calls_acc.setdefault(idx, {
                    'id': '',
                    'function': {'name': '', 'arguments': ''},
                })
                if tc.get('id'):
                    acc['id'] = tc['id']
                fn = tc.get('function') or {}
                if fn.get('name'):
                    acc['function']['name'] += fn['name']
                if fn.get('arguments'):
                    acc['function']['arguments'] += fn['arguments']

            thought = (delta.get('reasoning_content') or delta.get('reasoning')
                       or delta.get('thinking') or '')
            token = delta.get('content') or ''
            tool_arg_chars = 0
            for tc in delta.get('tool_calls') or []:
                fa = (tc.get('function') or {}).get('arguments')
                if fa:
                    tool_arg_chars += len(fa)
            if (thought or token or delta.get('tool_calls')) and self._first_tok_t is None:
                self._first_tok_t = time.monotonic()
            if thought or token:
                out = {
                    'message': {
                        'role': 'assistant',
                        'content': token,
                        'thinking': thought,
                    },
                }
                if tool_arg_chars:
                    out['tool_delta_chars'] = tool_arg_chars
                yield json.dumps(out, ensure_ascii=False).encode('utf-8')
            elif delta.get('tool_calls'):
                # Пульс активности: модель стримит аргументы инструмента
                # (может идти минуты без единого «видимого» токена). Строка
                # нужна, чтобы харнес видел жизнь в потоке и не кричал «зависло».
                # tool_delta_chars — длина аргументов в этом чанке: единый
                # счётчик «Скорости приёма» ведёт TUI-цикл, здесь только
                # передаём метрику, чтобы не считать дважды.
                yield json.dumps({
                    'message': {'role': 'assistant'},
                    'tool_delta': True,
                    'tool_delta_chars': tool_arg_chars,
                }, ensure_ascii=False).encode('utf-8')

        final_msg = {'role': 'assistant'}
        if tool_calls_acc:
            tcs = []
            for idx in sorted(tool_calls_acc):
                tc = tool_calls_acc[idx]
                tcs.append({
                    'id': tc['id'] or f'call_{idx}',
                    'type': 'function',
                    'function': {
                        'name': tc['function']['name'],
                        'arguments': _parse_tool_args(tc['function']['arguments'] or '{}'),
                    },
                })
            final_msg['tool_calls'] = tcs
        done_payload = {
            'message': final_msg,
            'done': True,
            'done_reason': finish_reason or 'stop',
            # аргументы tool_calls уже засчитаны по дельтам в потоке —
            # TUI-цикл не должен считать их второй раз на done-чанке
            'tool_args_streamed': bool(tool_calls_acc),
            'prompt_eval_count': usage.get('prompt_tokens', 0),
            'eval_count': usage.get('completion_tokens', 0),
            'prompt_eval_cached_count': (usage.get('prompt_tokens_details') or {}).get(
                'cached_tokens', 0),
            'reasoning_tokens': (usage.get('completion_tokens_details') or {}).get(
                'reasoning_tokens', 0),
            'eval_duration': 0,
            'total_duration': 0,
        }
        if self._t_start is not None and self._first_tok_t is not None:
            done_payload['prompt_ms'] = int((self._first_tok_t - self._t_start) * 1000)
        yield json.dumps(done_payload, ensure_ascii=False).encode('utf-8')


def _is_reasoning_rejection(status, text):
    """400, вызванная неприменимым значением рассуждения (модель отклонила
    уровень, который синтаксически прошёл валидатор прокси)."""
    tl = (text or '').lower()
    return (status == 400 and 'reasoning' in tl
            and ('unexpected' in tl or 'not supported' in tl
                 or 'unsupported' in tl or 'invalid' in tl
                 or 'effort' in tl))


def _drop_bad_reasoning(sm):
    """Настройка ReasoningEffort отклонена сервером — убираем её (auto),
    чтобы не ловить 400 на каждом запросе, и сохраняем."""
    try:
        if sm is not None and sm.config.has_option('Ollama', 'ReasoningEffort'):
            sm.config.remove_option('Ollama', 'ReasoningEffort')
            sm.save_config()
    except Exception:
        pass


def _image_data_url(img, mime: str) -> str:
    """Единый вид image_url.url: data-URL как есть, голый base64 — обернуть,
    dict-media_ref — регидратировать. Двойная обёртка data:...;base64,data:...
    ломает base64-парсер сервера (400 Incorrect padding, регресс 2026-12-20:
    rehydrate снапшота отдаёт data URL, а сериализатор ждал голый base64)."""
    if isinstance(img, dict) and img.get("media_ref"):
        from core.session_manager import SessionManager
        img = SessionManager._load_media_ref(img)
    if isinstance(img, str) and img.startswith("data:"):
        return img
    return f"data:{mime};base64,{img}"


def block_hashes(pl):
    """Хеши блоков итогового wire-промпта в порядке следования: system-склейка,
    tools, затем каждое не-system сообщение. Префикс-инвариант кэша: список
    хешей раунда N обязан быть префиксом списка раунда N+1; первое расхождение
    — мутатор prompt-cache."""
    msgs = pl.get('messages') or []
    sys_blk = "\n\n".join(str(m.get('content') or '') for m in msgs if m.get('role') == 'system')
    out = []
    if sys_blk:
        out.append('S:' + hashlib.sha256(sys_blk.encode('utf-8')).hexdigest()[:16])
    if pl.get('tools'):
        out.append('T:' + hashlib.sha256(json.dumps(pl['tools'], ensure_ascii=False).encode('utf-8')).hexdigest()[:16])
    for m in msgs:
        if m.get('role') != 'system':
            out.append(hashlib.sha256(json.dumps(m, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()[:16])
    return out


_block_hashes = block_hashes  # совместимость прежних ссылок


def _record_block_hashes(pl):
    """Если задан BOTINOK_PROMPT_BLOCKS — JSONL с хешами блоков каждого wire."""
    path = os.environ.get('BOTINOK_PROMPT_BLOCKS')
    if not path:
        return
    try:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps({'t': time.time(), 'model': pl.get('model'),
                                'blocks': block_hashes(pl)}, ensure_ascii=False) + '\n')
    except OSError:
        pass


def chat_stream_request(sm, ollama_payload, timeout=300, verify_ssl=True):
    """POST на /v1/chat/completions со стримингом. Возвращает OpenAIStreamResponse."""
    pl = _to_openai_payload(ollama_payload, sm)
    _record_block_hashes(pl)
    t_start = time.monotonic()
    resp = requests.post(
        _api_url(sm),
        json=pl,
        headers=_api_headers(sm),
        stream=True,
        timeout=timeout,
        verify=verify_ssl,
    )
    if resp.status_code == 400 and pl.get('reasoning_effort'):
        body = resp.text
        resp.close()
        if _is_reasoning_rejection(400, body):
            # Модель не знает такой уровень — один раз повторяем без него
            # и сбрасываем настройку, чтобы не повторять ошибку каждый ход.
            pl.pop('reasoning_effort', None)
            _drop_bad_reasoning(sm)
            t_start = time.monotonic()
            resp = requests.post(
                _api_url(sm), json=pl, headers=_api_headers(sm), stream=True,
                timeout=timeout, verify=verify_ssl)
    return OpenAIStreamResponse(resp, t_start=t_start)


def chat_once(sm, ollama_payload, timeout=300, verify_ssl=True):
    """Нестриминговый запрос. Ответ в формате Ollama: {"message": {...}, ...}."""
    pl = _to_openai_payload(ollama_payload, sm)
    pl['stream'] = False
    pl.pop('stream_options', None)
    res = requests.post(_api_url(sm), json=pl, headers=_api_headers(sm), timeout=timeout, verify=verify_ssl)
    if res.status_code == 400 and pl.get('reasoning_effort') and \
            _is_reasoning_rejection(400, res.text):
        pl.pop('reasoning_effort', None)
        _drop_bad_reasoning(sm)
        res = requests.post(_api_url(sm), json=pl, headers=_api_headers(sm),
                            timeout=timeout, verify=verify_ssl)
    res.raise_for_status()
    data = res.json()
    choice = (data.get('choices') or [{}])[0]
    msg = choice.get('message') or {}
    ollama_tcs = []
    for tc in msg.get('tool_calls') or []:
        fn = tc.get('function') or {}
        args = fn.get('arguments')
        if not isinstance(args, dict):
            args = _parse_tool_args(args or '{}')
        ollama_tcs.append({
            'id': tc.get('id'),
            'type': 'function',
            'function': {'name': fn.get('name'), 'arguments': args},
        })
    out_msg = {'role': 'assistant', 'content': msg.get('content') or ''}
    thought = msg.get('reasoning_content') or msg.get('reasoning')
    if thought:
        out_msg['thinking'] = thought
    if ollama_tcs:
        out_msg['tool_calls'] = ollama_tcs
    usage = data.get('usage') or {}
    return {
        'message': out_msg,
        'done': True,
        'prompt_eval_count': usage.get('prompt_tokens', 0),
        'eval_count': usage.get('completion_tokens', 0),
        'prompt_eval_cached_count': (usage.get('prompt_tokens_details') or {}).get(
            'cached_tokens', 0),
        'reasoning_tokens': (usage.get('completion_tokens_details') or {}).get(
            'reasoning_tokens', 0),
    }
