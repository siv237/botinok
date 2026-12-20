import os
import json
import time
import base64
import copy
import hashlib
import shutil
import configparser
from datetime import datetime
from typing import Optional
import requests
import re

_INSTALL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def apply_env_overrides(config) -> None:
    """Переопределения бэкенда из окружения (BOTINOK_BACKEND/BASE_URL/API_KEY).

    CLI-флаги ботинок прокидывает в env, чтобы их видели ВСЕ экземпляры
    SessionManager (stealth-цикл и TUI создают свои), а config.cfg не портился.
    """
    env_backend = os.getenv("BOTINOK_BACKEND", "").strip().lower()
    env_base = os.getenv("BOTINOK_BASE_URL", "").strip()
    env_key = os.getenv("BOTINOK_API_KEY", "").strip()
    env_reasoning = os.getenv("BOTINOK_REASONING", "").strip().lower()
    if not (env_backend or env_base or env_key or env_reasoning):
        return
    if not config.has_section('Ollama'):
        config.add_section('Ollama')
    if env_backend:
        config.set('Ollama', 'Backend', env_backend)
    if env_base:
        config.set('Ollama', 'BaseUrl', env_base.rstrip('/'))
    if env_key:
        config.set('Ollama', 'ApiKey', env_key)
    if env_reasoning:
        # auto — явно «не отправлять параметр», перебивает даже прописанный
        # в конфиге ReasoningEffort; прочие значения — как есть (API сам
        # скажет, поддерживает ли он их).
        if env_reasoning == 'auto':
            if config.has_option('Ollama', 'ReasoningEffort'):
                config.remove_option('Ollama', 'ReasoningEffort')
        else:
            config.set('Ollama', 'ReasoningEffort', env_reasoning)


class SessionManager:
    def __init__(self):
        self.config = configparser.ConfigParser()
        
        # Приоритет конфигов: персональный > локальный > системный
        personal_config = os.path.expanduser("~/.config/botinok/config.cfg")
        local_config = os.path.join(_INSTALL_DIR, "config.cfg")
        system_config = os.getenv("BOTINOK_CONFIG", "/opt/botinok/config.cfg")
        
        self.config_path = None
        self.config_source = None
        
        if os.path.exists(personal_config):
            self.config_path = personal_config
            self.config_source = "personal"
        elif os.path.exists(local_config):
            self.config_path = local_config
            self.config_source = "local"
        else:
            self.config_path = system_config
            self.config_source = "system"
            
        if os.path.exists(self.config_path):
            self.config.read(self.config_path, encoding='utf-8')
        else:
            # Дефолтные значения, если конфиг не найден
            self.config['Ollama'] = {'BaseUrl': 'http://localhost:11434', 'DefaultModel': 'qwen3.5:9b', 'DefaultContext': '8192'}
            self.config['Storage'] = {'SessionsDir': '~/.botinok/sessions', 'StepsSubDir': 'steps'}

        apply_env_overrides(self.config)
            
        self.base_path = self.config.get('Storage', 'SessionsDir', fallback='sessions')
        # Явное переопределение (тесты/скрипты), чтобы не сорить в рабочих сессиях.
        env_dir = os.getenv("BOTINOK_SESSIONS_DIR")
        if env_dir:
            self.base_path = env_dir
        # Разворачиваем ~ и $HOME для текущего пользователя
        self.base_path = os.path.expanduser(self.base_path)
        self.base_path = os.path.expandvars(self.base_path)
        # Относительный SessionsDir привязан к папке установки (как раньше),
        # а не к cwd запуска — иначе сессии сваливались бы в проект пользователя.
        if not os.path.isabs(self.base_path):
            self.base_path = os.path.join(_INSTALL_DIR, self.base_path)
        self.last_chunk_time = None
        if not os.path.exists(self.base_path):
            try:
                os.makedirs(self.base_path)
            except PermissionError as e:
                parent = os.path.dirname(self.base_path)
                raise PermissionError(
                    f"Cannot create sessions directory: {self.base_path}\n"
                    f"Parent directory exists: {os.path.exists(parent)}\n"
                    f"If {parent} was created by root earlier, run:\n"
                    f"  sudo chown $(id -u):$(id -g) {parent}\n"
                    f"Or remove it: sudo rm -rf {parent}"
                ) from e

    @staticmethod
    def _session_marker_mtime(session_path: str) -> float:
        """«Честное» время последней активности сессии.

        mtime САМОГО КАТАЛОГА использовать нельзя: оно меняется при создании
        любого файла внутри (например .index/session_memory.idx, который пишет
        инструмент session_memory — в т.ч. для ЧУЖИХ сессий), но НЕ меняется
        при дозаписи в уже существующие файлы (context.json, tools.log,
        session_raw.log). Из-за этого свежесозданная пустая сессия могла
        оказаться «новее» реально активной и перехватить «Продолжить последнюю».

        Поэтому берём mtime самого значимого файла: context.json обновляется
        на каждом сообщении (update_context). Фоллбэки — response.md, tools.log,
        session_raw.log, и только потом mtime каталога.
        """
        for fname in ("context.json", "response.md", "tools.log", "session_raw.log"):
            try:
                return os.path.getmtime(os.path.join(session_path, fname))
            except OSError:
                continue
        try:
            return os.path.getmtime(session_path)
        except OSError:
            return 0

    # Файлы/папки, появление которых означает «в сессии был реальный диалог».
    # Скелет create_session (context.json с history=[], prompts/, пустые
    # steps/artifacts/project/proofreader) содержимым не считается.
    _CONTENT_FILES = ("response.md", "thinking.md", "tools.log", "session_raw.log",
                      "messages.json", "signatures.json", "performance.log")
    _CONTENT_DIRS = ("steps", "artifacts", "project", "proofreader", "downloads")

    def session_is_empty(self, session_path: str) -> bool:
        """True, если сессия — только скелет: ни истории, ни следов работы.

        Дёшево: смотрим начало context.json (у пустой сессии `"history": []`
        в первых байтах) и наличие содержательных файлов. Полный разбор
        мегабайтных context.json не делаем.
        """
        ctx = os.path.join(session_path, "context.json")
        try:
            with open(ctx, "r", encoding="utf-8", errors="ignore") as f:
                head = f.read(4096)
        except OSError:
            head = ""
        if head and not re.search(r'"history"\s*:\s*\[\s*\]', head):
            return False
        for fname in self._CONTENT_FILES:
            try:
                if os.path.getsize(os.path.join(session_path, fname)) > 0:
                    return False
            except OSError:
                pass
        for sub in self._CONTENT_DIRS:
            try:
                if os.listdir(os.path.join(session_path, sub)):
                    return False
            except OSError:
                pass
        return True

    def prune_empty_session(self, session_path: str) -> bool:
        """Удаляет папку сессии, если в ней так и не началось общение."""
        try:
            if session_path and os.path.isdir(session_path) and self.session_is_empty(session_path):
                shutil.rmtree(session_path, ignore_errors=True)
                return True
        except Exception:
            pass
        return False

    def prune_stale_empty_sessions(self, min_age_sec: int = 600) -> list:
        """Прибирает пустые сессии старше min_age_sec.

        Свежие пустые папки не трогаем: в них мог прямо сейчас сидеть
        другой запущенный экземпляр, ещё не получивший первое сообщение.
        """
        pruned = []
        try:
            names = os.listdir(self.base_path)
        except OSError:
            return pruned
        now = time.time()
        for name in names:
            p = os.path.join(self.base_path, name)
            if not os.path.isdir(p):
                continue
            try:
                if now - os.path.getmtime(p) < min_age_sec:
                    continue
            except OSError:
                continue
            if self.session_is_empty(p):
                try:
                    shutil.rmtree(p, ignore_errors=True)
                    pruned.append(p)
                except OSError:
                    pass
        return pruned

    def list_sessions(self):
        """Возвращает список сессий с содержимым в base_path (новые сверху).

        Пустые сессии (скелет без диалога) не показываем: они создаются при
        старте «Начать новую» и остаются мёртвыми, если пользователь вышел,
        так и не написав ни слова.
        """
        try:
            if not os.path.exists(self.base_path):
                return []
            items = []
            for name in os.listdir(self.base_path):
                p = os.path.join(self.base_path, name)
                if os.path.isdir(p) and not self.session_is_empty(p):
                    items.append({
                        "name": name,
                        "path": p,
                        "mtime": self._session_marker_mtime(p),
                    })
            items.sort(key=lambda x: x.get("mtime", 0), reverse=True)
            return items
        except Exception:
            return []

    def get_latest_session(self):
        sessions = self.list_sessions()
        return sessions[0] if sessions else None

    def ensure_session_structure(self, session_path: str):
        """Гарантирует наличие стандартных подпапок в уже существующей сессии."""
        try:
            steps_subdir = self.config.get('Storage', 'StepsSubDir', fallback='steps')
            os.makedirs(os.path.join(session_path, steps_subdir), exist_ok=True)
            os.makedirs(os.path.join(session_path, "artifacts"), exist_ok=True)
            os.makedirs(os.path.join(session_path, "project"), exist_ok=True)
            os.makedirs(os.path.join(session_path, "proofreader"), exist_ok=True)
        except Exception:
            pass

    @staticmethod
    def _clean_answer(text: str) -> str:
        """Убирает из текста сессии YAML-метаданные и разделители ходов."""
        if not text:
            return ""
        s = str(text)
        s = re.sub(r"```yaml\s*\ntype:\s*BOTINOK_SESSION_METADATA.*?```", "", s, flags=re.S)
        s = re.sub(r"#{3,}\s*\n#\s*NEW TURN:.*?\n#{3,}\s*\n", "", s, flags=re.S)
        s = re.sub(r"^[ \t]*---[ \t]*$", "", s, flags=re.M)
        return s.strip()

    @staticmethod
    def _last_final_assistant(history: list) -> str:
        """Последний *завершённый* ответ ассистента (без tool_calls)."""
        for e in reversed(history):
            if e.get("role") != "assistant" or e.get("tool_calls"):
                continue
            content = str(e.get("content") or "").strip()
            if content:
                return content
        # Фолбэк: любой непустой ответ (в т.ч. промежуточный).
        for e in reversed(history):
            if e.get("role") == "assistant":
                content = str(e.get("content") or "").strip()
                if content:
                    return content
        return ""

    def load_last_assistant_answer(self, session_path: str, max_chars: int = 6000) -> str:
        """Пытается достать последний завершённый ответ ассистента.

        Приоритет:
        1) context.json — последний assistant без tool_calls (реальный финал);
        2) конец response.md (очищенный от YAML-метаданных турнов).
        """
        context_path = os.path.join(session_path, "context.json")
        try:
            if os.path.exists(context_path):
                with open(context_path, "r", encoding="utf-8", errors="ignore") as f:
                    ctx = json.load(f)
                hist = ctx.get("history", []) if isinstance(ctx, dict) else []
                content = self._clean_answer(self._last_final_assistant(hist))
                if content:
                    if len(content) > max_chars:
                        content = content[-max_chars:]
                    return content
        except Exception:
            pass

        response_path = os.path.join(session_path, "response.md")
        try:
            if os.path.exists(response_path):
                with open(response_path, "r", encoding="utf-8", errors="ignore") as f:
                    data = self._clean_answer(f.read())
                if data:
                    if len(data) > max_chars:
                        data = data[-max_chars:]
                    return data
        except Exception:
            pass

        return ""

    @staticmethod
    def _fast_first_user_prompt(context_path: str, max_chars: int) -> str:
        """Быстрое извлечение первого user-текста из начала context.json без разбора
        всего файла (сессии бывают на мегабайты)."""
        try:
            with open(context_path, "r", encoding="utf-8", errors="ignore") as f:
                head = f.read(262144)
        except Exception:
            return ""
        match = re.search(
            r'"role"\s*:\s*"user".*?"content"\s*:\s*"((?:[^"\\]|\\.)*)"',
            head, re.DOTALL,
        )
        if not match:
            return ""
        raw = match.group(1)
        try:
            content = json.loads('"' + raw + '"')
        except Exception:
            content = raw
        content = re.sub(r"\s+", " ", str(content)).strip()
        if not content:
            return ""
        if len(content) > max_chars:
            content = content[:max_chars] + "..."
        return content

    def load_first_user_prompt(self, session_path: str, max_chars: int = 120) -> str:
        context_path = os.path.join(session_path, "context.json")
        try:
            if os.path.exists(context_path):
                # Быстрый путь: не парсим весь context.json (он бывает в мегабайты),
                # а ищем первый user-текст по началу файла регуляркой.
                fast = self._fast_first_user_prompt(context_path, max_chars)
                if fast:
                    return fast
                with open(context_path, "r", encoding="utf-8", errors="ignore") as f:
                    ctx = json.load(f)
                hist = ctx.get("history", []) if isinstance(ctx, dict) else []
                for entry in hist:
                    if isinstance(entry, dict) and entry.get("role") == "user":
                        content = str(entry.get("content") or "").strip()
                        if content:
                            content = re.sub(r"\s+", " ", content)
                            if len(content) > max_chars:
                                content = content[:max_chars] + "..."
                            return content
        except Exception:
            pass

        response_path = os.path.join(session_path, "response.md")
        try:
            if os.path.exists(response_path):
                with open(response_path, "r", encoding="utf-8", errors="ignore") as f:
                    head = f.read(60_000)
                m = re.search(r"^\s*prompt:\s*\|\s*\n(?P<body>(?:\s{2}.*\n)+)", head, re.MULTILINE)
                if m:
                    body = m.group("body")
                    lines = []
                    for ln in body.splitlines():
                        lines.append(ln[2:] if ln.startswith("  ") else ln)
                    content = "\n".join(lines).strip()
                    content = re.sub(r"\s+", " ", content)
                    if content:
                        if len(content) > max_chars:
                            content = content[:max_chars] + "..."
                        return content
        except Exception:
            pass

        return ""

    _SIGN_ICONS = {"answered": "✓", "progress": "▸", "blocked": "⚠", "decision": "◆"}

    def load_last_sign_note(self, session_path: str, max_chars: int = 160) -> str:
        """Краткая строка последней подписи sign_step: «иконка done/goal».

        signatures.json — хронология шагов модели; берём последнюю запись,
        она описывает, чем бот занимался в сессии на момент выхода.
        """
        try:
            with open(os.path.join(session_path, "signatures.json"),
                      "r", encoding="utf-8", errors="ignore") as f:
                records = json.load(f)
        except Exception:
            return ""
        if not isinstance(records, list) or not records:
            return ""
        last = records[-1] if isinstance(records[-1], dict) else {}
        text = str(last.get("done") or last.get("goal") or "").strip()
        text = re.sub(r"\s+", " ", text)
        if not text:
            return ""
        if len(text) > max_chars:
            text = text[:max_chars].rstrip() + "…"
        icon = self._SIGN_ICONS.get(str(last.get("status") or ""), "▸")
        return f"{icon} {text}"

    def ensure_session_subdir(self, session_path: str, subdir_name: str) -> str:
        subdir_path = os.path.join(session_path, subdir_name)
        if not os.path.exists(subdir_path):
            os.makedirs(subdir_path, exist_ok=True)
        return subdir_path

    def save_artifact(self, session_path: str, file_name: str, content: str) -> str:
        artifacts_dir = self.ensure_session_subdir(session_path, "artifacts")
        artifact_path = os.path.join(artifacts_dir, file_name)
        with open(artifact_path, "w", encoding="utf-8", errors="ignore") as f:
            f.write(str(content))
        return artifact_path
            
    def save_config(self):
        """Сохраняет текущую конфигурацию в файл."""
        try:
            with open(self.config_path, 'w', encoding='utf-8') as configfile:
                self.config.write(configfile)
            return True
        except Exception as e:
            print(f"Error saving config: {e}")
            return False

    def create_session(self, name=""):
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        session_name = f"{timestamp}_{name}" if name else timestamp
        session_path = os.path.join(self.base_path, session_name)
        
        steps_subdir = self.config.get('Storage', 'StepsSubDir', fallback='steps')
        os.makedirs(session_path)
        os.makedirs(os.path.join(session_path, steps_subdir))
        os.makedirs(os.path.join(session_path, "artifacts"))
        os.makedirs(os.path.join(session_path, "project"))
        os.makedirs(os.path.join(session_path, "proofreader"))
        
        # Копируем системные промпты в сессию
        self._copy_prompts_to_session(session_path)
        
        # Начальный контекст
        context = {
            "session_id": session_name,
            "created_at": timestamp,
            "history": []
        }
        
        self._atomic_write_json(os.path.join(session_path, "context.json"), context, indent=4)
            
        return session_path

    def _copy_prompts_to_session(self, session_path: str):
        """Копирует системные промпты из глобальной папки в сессию."""
        import shutil
        # Определяем путь к глобальным промптам
        if os.path.exists("prompts"):
            global_prompts = "prompts"
        else:
            # Ищем рядом с конфигом
            global_prompts = os.path.join(os.path.dirname(self.config_path), "prompts")
        
        session_prompts = os.path.join(session_path, "prompts")
        os.makedirs(session_prompts, exist_ok=True)
        
        if os.path.exists(global_prompts):
            for filename in os.listdir(global_prompts):
                if filename.endswith('.txt'):
                    src = os.path.join(global_prompts, filename)
                    dst = os.path.join(session_prompts, filename)
                    try:
                        shutil.copy2(src, dst)
                    except Exception:
                        pass

    def append_turn_time_note(self, session_path: str, messages: list) -> None:
        """Живое время — постоянным сообщением в конец истории, раз на ход.

        В голове промпта timestamp ломал prompt-cache на каждый пользовательский
        ход, а мимолётный хвостовой блок ломает strict-extension переиспользование
        KV у Strata/llama.cpp-движков (прошлый запрос обязан быть полным префиксом
        нового). Роль — user: openai-совместимая конвертация склеивает все
        system-сообщения в один блок в голове, и system-заметка уехала бы обратно.
        Добавляем только когда последнее сообщение — user (начало хода), чтобы
        внутри tool-раундов wire оставался строгим расширением без лишнего мусора.
        """
        if not messages or messages[-1].get("role") != "user":
            return
        if str(messages[-1].get("content") or "").startswith("Текущее системное время"):
            return
        try:
            now = datetime.now().astimezone()
            note = self.load_prompt(session_path, "system_time",
                                    TIMESTAMP=now.isoformat(),
                                    TZNAME=now.tzname() or "unknown")
        except Exception:
            note = ""
        if note:
            messages.append({"role": "user", "content": note})
            try:
                self.update_context(session_path, "user", note)
            except Exception:
                pass

    def load_prompt(self, session_path: str, prompt_name: str, **variables) -> str:
        """Загружает промпт из папки сессии и подставляет переменные."""
        prompt_file = os.path.join(session_path, "prompts", f"{prompt_name}.txt")
        
        # Fallback на глобальные промпты
        if not os.path.exists(prompt_file):
            install_prompt = os.path.join(_INSTALL_DIR, "prompts", f"{prompt_name}.txt")
            if os.path.exists(install_prompt):
                prompt_file = install_prompt
            else:
                global_file = os.path.join(os.path.dirname(self.config_path), "prompts", f"{prompt_name}.txt")
                if os.path.exists(global_file):
                    prompt_file = global_file
                else:
                    return ""
        
        try:
            with open(prompt_file, "r", encoding="utf-8") as f:
                content = f.read()
            
            # Подставляем переменные {{VAR_NAME}}
            for var_name, var_value in variables.items():
                content = content.replace(f"{{{{{var_name}}}}}", str(var_value))
            
            return content
        except Exception:
            return ""

    def get_ollama_status(self, base_url=None):
        if base_url is None:
            base_url = self.config.get('Ollama', 'BaseUrl', fallback='http://localhost:11434')
        # Для OpenAI-совместимого бэкенда статус Ollama недоступен
        try:
            if self.config.get('Ollama', 'Backend', fallback='ollama').strip().lower() == 'openai':
                return None
        except Exception:
            pass
        verify_ssl = self.config.getboolean('Ollama', 'VerifySSL', fallback=True)
        try:
            response = requests.get(f"{base_url}/api/ps", timeout=5, verify=verify_ssl)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            pass
        return None

    def unload_models(self, base_url=None):
        """Выгружает все модели из памяти Ollama"""
        if base_url is None:
            base_url = self.config.get('Ollama', 'BaseUrl', fallback='http://localhost:11434')
        verify_ssl = self.config.getboolean('Ollama', 'VerifySSL', fallback=True)
        status = self.get_ollama_status(base_url)
        if status and "models" in status:
            for m in status["models"]:
                try:
                    requests.post(f"{base_url}/api/generate", json={
                        "model": m["name"],
                        "keep_alive": 0
                    }, timeout=5, verify=verify_ssl)
                except Exception:
                    pass

    def log_chunk(self, session_path, chunk_type, content, metrics=None):
        """Логирует каждый отдельный чанк ответа в реальном времени с замером дельты."""
        log_file = os.path.join(session_path, "session_raw.log")
        now = datetime.now()
        
        delta = 0
        if self.last_chunk_time:
            delta = (now - self.last_chunk_time).total_seconds()
        self.last_chunk_time = now

        entry = {
            "timestamp": now.isoformat(),
            "delta_sec": round(delta, 4),
            "type": chunk_type,
            "content": content
        }
        if metrics:
            entry["metrics"] = metrics
            
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

        # Инкрементальная запись в файлы thinking.md и response.md
        if chunk_type == "thinking":
            with open(os.path.join(session_path, "thinking.md"), "a", encoding="utf-8") as f:
                f.write(content)
        elif chunk_type == "response":
            with open(os.path.join(session_path, "response.md"), "a", encoding="utf-8") as f:
                f.write(content)

    def write_file_header(self, session_path, file_name, model, num_ctx, prompt):
        """Записывает технический заголовок в файл в формате Markdown. Если файл существует, добавляет разделитель."""
        file_path = os.path.join(session_path, file_name)
        exists = os.path.exists(file_path)
        
        mode = "a" if exists else "w"
        header = ""
        
        if exists:
            header += "\n\n" + "#" * 40 + "\n"
            header += f"# NEW TURN: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            header += "#" * 40 + "\n\n"

        header += (
            f"```yaml\n"
            f"type: BOTINOK_SESSION_METADATA\n"
            f"status: START\n"
            f"timestamp: {datetime.now().isoformat()}\n"
            f"model: {model}\n"
            f"context_limit: {num_ctx}\n"
            f"prompt: |\n"
            f"  {prompt}\n"
            f"```\n\n"
            f"---\n\n"
        )
        with open(file_path, mode, encoding="utf-8") as f:
            f.write(header)

    def write_file_footer(self, session_path, file_name, stats):
        """Записывает технический футер в файл в формате Markdown."""
        file_path = os.path.join(session_path, file_name)
        footer = (
            f"\n\n---\n\n"
            f"```yaml\n"
            f"type: BOTINOK_SESSION_METADATA\n"
            f"status: END\n"
            f"metrics:\n"
            f"  total_tokens: {stats.get('total_tokens')}\n"
            f"  thinking_tokens: {stats.get('thinking_tokens')}\n"
            f"  response_tokens: {stats.get('response_tokens')}\n"
            f"  average_tps: {stats.get('tps'):.2f}\n"
            f"  ttft: {stats.get('ttft'):.2f}s\n"
            f"  total_duration: {stats.get('duration'):.2f}s\n"
            f"files:\n"
            f"  thinking: \"./thinking.log\"\n"
            f"  response: \"./response.md\"\n"
            f"  raw_log: \"./session_raw.log\"\n"
            f"```\n"
        )
        with open(file_path, "a", encoding="utf-8") as f:
            f.write(footer)

    def log_tool_call(self, session_path, tool_name, arguments, result, status="success", call_id=None):
        """Записывает подробный лог вызова инструмента в отдельный файл.

        Аргументы и результат попадают в лог с замаскированными секретами
        (токены в заголовках Authorization/Cookie и т.п.): лог читается
        агентом через session_memory и не должен хранить чужие ключи открыто.
        """
        from core.redact import redact
        tool_log_file = os.path.join(session_path, "tools.log")
        
        # Вычисляем размер результата в КБ
        result_size_kb = len(str(result).encode('utf-8')) / 1024
        
        entry = {
            "timestamp": datetime.now().isoformat(),
            "tool": tool_name,
            "arguments": redact(arguments),
            "status": status,
            "size_kb": round(result_size_kb, 2),
            "full_result": redact(str(result))
        }
        if call_id:
            entry["call_id"] = call_id
        with open(tool_log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    @staticmethod
    def _atomic_write_json(path, obj, **kwargs):
        """Атомарная запись JSON: tmp + fsync + os.replace, с бэкапом прежней версии."""
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f, **kwargs)
            try:
                f.flush()
                os.fsync(f.fileno())
            except Exception:
                pass
        if os.path.exists(path):
            try:
                shutil.copy2(path, path + ".bak")
            except Exception:
                pass
        os.replace(tmp, path)
        # Подчистить возможный «хвост» от прежней аварийной записи.
        for junk in (path + ".tmp",):
            if os.path.exists(junk):
                try:
                    os.remove(junk)
                except Exception:
                    pass

    @staticmethod
    def _read_json_with_backup(path):
        """Прочитать JSON, при повреждении — из .bak. -> (data | None, источник)."""
        for cand in (path, path + ".bak"):
            if not os.path.exists(cand):
                continue
            try:
                with open(cand, "r", encoding="utf-8", errors="ignore") as f:
                    return json.load(f), cand
            except Exception:
                continue
        return None, None

    @staticmethod
    def _salvage_history(path):
        """Мягко вычитать максимум записей из обрезанного/битого JSON.

        Ничего не перезаписывает: идёт по массиву "history" и парсит каждый
        завершённый объект `{...}` по балансу скобок. Обрыв файла означает лишь
        потерю последней незакрытой записи, предыдущие сохраняются.
        """
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        except Exception:
            return []
        key = text.find('"history"')
        if key == -1:
            return []
        start_arr = text.find("[", key)
        if start_arr == -1:
            return []
        entries = []
        depth = 0
        start = None
        in_str = False
        esc = False
        for i in range(start_arr + 1, len(text)):
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                if depth == 0:
                    start = i
                depth += 1
            elif ch == "}":
                if depth > 0:
                    depth -= 1
                    if depth == 0 and start is not None:
                        try:
                            obj = json.loads(text[start:i + 1])
                            if isinstance(obj, dict):
                                entries.append(obj)
                        except Exception:
                            pass
                        start = None
            elif ch == "]" and depth == 0:
                break
        return entries

    @staticmethod
    def _merge_history(*histories):
        """Склеить истории без потерь: сохраняет порядок, убирает точные дубли."""
        seen = set()
        merged = []
        for hist in histories:
            for e in (hist or []):
                if not isinstance(e, dict):
                    continue
                key = (
                    str(e.get("timestamp") or ""),
                    str(e.get("role") or ""),
                    str(e.get("tool_call_id") or ""),
                    str(e.get("content") or "")[:300],
                    len(e.get("tool_calls") or []),
                )
                if key in seen:
                    continue
                seen.add(key)
                merged.append(e)
        return merged

    def _read_history_soft(self, session_path):
        """Мягкое чтение истории: context.json → salvage → .bak → messages.json.

        Ничего не удаляет и не перезаписывает. Возвращает максимум, что удалось
        прочитать, объединяя источники без потери записей.
        """
        context_path = os.path.join(session_path, "context.json")
        data, _src = self._read_json_with_backup(context_path)
        parts = []
        if isinstance(data, dict) and isinstance(data.get("history"), list):
            parts.append(data["history"])
        if os.path.exists(context_path):
            parts.append(self._salvage_history(context_path))
        hist = self._merge_history(*parts)
        if hist:
            return hist
        try:
            msgs = self.load_messages_snapshot(session_path)
            if msgs:
                return msgs
        except Exception:
            pass
        return []

    def load_history_entries(self, session_path):
        """Надёжно получить историю: context.json → salvage → .bak → messages.json."""
        return self._read_history_soft(session_path)

    def update_context(self, session_path, role, content, thinking="", tool_calls=None,
                       tool_call_id=None, name=None, extra=None):
        context_path = os.path.join(session_path, "context.json")
        try:
            context, _src = self._read_json_with_backup(context_path)
            if not isinstance(context, dict):
                context = {}
            if not isinstance(context.get("history"), list):
                # МЯГКОЕ восстановление: вычитываем максимум из самого файла
                # (обрезанный JSON → завершённые записи) и, при необходимости,
                # из снапшота. Исходный файл НЕ трогаем и НЕ переименовываем,
                # историю НЕ обнуляем — только дописываем поверх прочитанного.
                context["history"] = self._read_history_soft(session_path)

            entry = {
                "timestamp": datetime.now().isoformat(),
                "role": role,
                "content": content
            }
            if thinking:
                entry["thinking"] = thinking
            if tool_calls:
                entry["tool_calls"] = tool_calls
            if tool_call_id:
                entry["tool_call_id"] = tool_call_id
            if name:
                entry["name"] = name
            if extra:
                for k, v in extra.items():
                    if v is not None:
                        entry[k] = v

            history = context.setdefault("history", [])

            # Дедуп user-реплик (этап 8): повтор той же реплики, на которую модель
            # ещё не дала содержательного ответа, — артефакт auto-continue/resume,
            # а не новый запрос. Настоящий повтор после ответа остаётся в raw.
            if role == "user" and content and not tool_calls:
                for prev in reversed(history):
                    if (prev.get("role") == "assistant"
                            and str(prev.get("content") or "").strip()):
                        break
                    if prev.get("role") == "user" and prev.get("content") == content:
                        return

            # Дедупликация подряд идущих одинаковых записей (напр. повторный
            # логинг одного и того же user-запроса при auto-continue/resume).
            # Не трогаем assistant-записи с tool_calls — они значимы сами по себе.
            if history and not tool_calls:
                last = history[-1]
                if (last.get("role") == role
                        and last.get("content") == content
                        and last.get("tool_call_id") == tool_call_id
                        and not last.get("tool_calls")):
                    return

            history.append(entry)

            self._atomic_write_json(context_path, context, indent=4, ensure_ascii=False)
        except Exception:
            pass

    def log_step(self, session_path, step_name, request_data, response_data, metrics):
        steps_subdir = self.config.get('Storage', 'StepsSubDir', fallback='steps')
        steps_dir = os.path.join(session_path, steps_subdir)
        os.makedirs(steps_dir, exist_ok=True)

        # Коллизии: несколько вызовов одного инструмента в пределах одной секунды
        # раньше писались в один и тот же файл (int(time.time())) и затирали друг
        # друга. Даём уникальное имя, не удаляя предыдущие шаги.
        step_file = os.path.join(steps_dir, f"{step_name}.json")
        if os.path.exists(step_file):
            i = 1
            while os.path.exists(os.path.join(steps_dir, f"{step_name}_{i}.json")):
                i += 1
            step_file = os.path.join(steps_dir, f"{step_name}_{i}.json")

        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "request": request_data,
            "response": response_data,
            "metrics": metrics
        }
        
        with open(step_file, "w") as f:
            json.dump(log_entry, f, indent=4, ensure_ascii=False)
            
        # Обновляем общий лог производительности
        perf_file = os.path.join(session_path, "performance.log")
        with open(perf_file, "a", encoding="utf-8") as f:
            # Компактный JSON в одну строку для удобства tail -f
            perf_entry = {
                "step": step_name,
                "time": datetime.now().isoformat(),
                "tps": response_data.get("tps") if isinstance(response_data, dict) else None,
                "vram": response_data.get("vram_gb") if isinstance(response_data, dict) else None,
                "ctx": metrics.get("context_used") if isinstance(metrics, dict) else None
            }
            f.write(json.dumps(perf_entry, ensure_ascii=False) + "\n")

    def load_proofreader_history(self, session_path: str) -> list:
        """Загружает историю сообщений корректора."""
        path = os.path.join(session_path, "proofreader", "context.json")
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("history", [])
            except Exception:
                return []
        return []

    def save_proofreader_history(self, session_path: str, history: list):
        """Сохраняет историю сообщений корректора."""
        path = os.path.join(session_path, "proofreader", "context.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            self._atomic_write_json(path, {"history": history}, indent=4, ensure_ascii=False)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Канонический снапшот сообщений (100% восстановление сессии)
    # ------------------------------------------------------------------
    _MEDIA_EXT = {
        "image/png": "png",
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/webp": "webp",
        "image/gif": "gif",
        "audio/wav": "wav",
        "audio/x-wav": "wav",
        "audio/mpeg": "mp3",
        "audio/mp3": "mp3",
        "audio/ogg": "ogg",
        "audio/webm": "webm",
    }

    @staticmethod
    def _decode_media_blob(data):
        """Возвращает (bytes, mime|None) для data-url / base64 / bytes."""
        mime = None
        if isinstance(data, (bytes, bytearray)):
            return bytes(data), None
        if isinstance(data, str):
            s = data.strip()
            if s.startswith("data:"):
                head, _, payload = s.partition(",")
                mime = head[5:].split(";")[0] or None
                try:
                    return base64.b64decode(payload), mime
                except Exception:
                    return s.encode("utf-8", errors="ignore"), mime
            try:
                return base64.b64decode(s, validate=False), None
            except Exception:
                return s.encode("utf-8", errors="ignore"), None
        return None, None

    def save_media(self, session_path: str, data, mime: str = "", kind: str = "media") -> str:
        """Сохраняет медиа-блоб в artifacts и возвращает путь (или '' при неудаче)."""
        blob, detected = self._decode_media_blob(data)
        if not blob:
            return ""
        mime = mime or detected or ""
        ext = self._MEDIA_EXT.get(mime, "bin")
        # Имя по хэшу содержимого: повторное сохранение того же блоба не плодит
        # дубликаты (снапшот пишется каждый turn, медиа в нём то же самое).
        digest = hashlib.sha256(blob).hexdigest()[:16]
        name = f"media_{kind}_{digest}.{ext}"
        try:
            path = self.save_artifact(session_path, name, blob if isinstance(blob, str) else "")
            if not isinstance(blob, str):
                # save_artifact пишет текст; для бинарных данных пишем сами.
                artifacts_dir = self.ensure_session_subdir(session_path, "artifacts")
                path = os.path.join(artifacts_dir, name)
                with open(path, "wb") as f:
                    f.write(blob)
            return path
        except Exception:
            return ""

    def _externalize_media(self, session_path: str, messages: list) -> list:
        """Копия messages, где images/audios заменены на ссылки на файлы."""
        out = copy.deepcopy(messages)
        for msg in out:
            if not isinstance(msg, dict):
                continue
            for key, kind in (("images", "image"), ("audios", "audio")):
                items = msg.get(key)
                if not items or not isinstance(items, list):
                    continue
                refs = []
                for item in items:
                    if isinstance(item, dict) and item.get("media_ref"):
                        refs.append(item)
                        continue
                    mime = msg.get("mime_type", "") if key == "audios" else ""
                    path = self.save_media(session_path, item, mime=mime, kind=kind)
                    refs.append({"media_ref": path} if path else {"media_dropped": True})
                msg[key] = refs
        return out

    @staticmethod
    def _load_media_ref(ref: dict):
        path = ref.get("media_ref") or ""
        if not path or not os.path.isfile(path):
            return ref
        try:
            with open(path, "rb") as f:
                blob = f.read()
            # MIME по магическим байтам: артефакты исторически пишутся как
            # .bin, расширение ничего не говорит, а octet-stream в image_url
            # сервер (litellm) отвергает 400 — MIME терялся при круге
            # снапшот→rehydrate (регресс 2026-12-20, визуальная сессия).
            mime = SessionManager._sniff_mime(blob)
            if mime == "application/octet-stream":
                ext = os.path.splitext(path)[1].lstrip(".").lower()
                mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                        "webp": "image/webp", "gif": "image/gif", "wav": "audio/wav",
                        "mp3": "audio/mpeg", "ogg": "audio/ogg", "webm": "audio/webm"}.get(ext, mime)
            return f"data:{mime};base64," + base64.b64encode(blob).decode("ascii")
        except Exception:
            return ref

    @staticmethod
    def _sniff_mime(blob: bytes) -> str:
        if blob[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if blob[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if blob[:4] == b"RIFF" and blob[8:12] == b"WEBP":
            return "image/webp"
        if blob[:6] in (b"GIF87a", b"GIF89a"):
            return "image/gif"
        if blob[:4] == b"OggS":
            return "audio/ogg"
        if blob[:4] == b"RIFF" and blob[8:12] == b"WAVE":
            return "audio/wav"
        if blob[:3] == b"ID3" or blob[:2] == b"\xff\xfb" or blob[:2] == b"\xff\xf3":
            return "audio/mpeg"
        if blob[:4] == b"\x1a\x45\xdf\xa3":
            return "audio/webm"
        return "application/octet-stream"

    def save_messages_snapshot(self, session_path: str, messages: list, model: str = "", num_ctx=None) -> str:
        """Пишет канонический снапшот входного массива сообщений (messages.json).

        Медиа выносится в artifacts, чтобы снапшот оставался компактным, но
        полностью восстанавливаемым. Возвращает путь к файлу ('' при ошибке).
        """
        try:
            serializable = self._externalize_media(session_path, messages)
            payload = {
                "version": 1,
                "saved_at": datetime.now().isoformat(),
                "model": model,
                "context_limit": num_ctx,
                "messages": serializable,
            }
            path = os.path.join(session_path, "messages.json")
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2, default=str)
            os.replace(tmp, path)
            return path
        except Exception:
            return ""

    def load_messages_snapshot(self, session_path: str):
        """Читает messages.json и восстанавливает медиа-ссылки. None если нет."""
        path = os.path.join(session_path, "messages.json")
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except Exception:
            return None
        messages = payload.get("messages", []) if isinstance(payload, dict) else []
        # Самопочинка повреждённых снапшотов: исторически памятки-напоминания
        # писались на каждый tool-раунд и накапливались сотнями копий
        # (регресс 2026-10-10). При восстановлении оставляем по одной копии
        # каждой идентичной system-реплики (первую).
        seen_system = set()
        deduped = []
        for msg in messages:
            if isinstance(msg, dict) and msg.get("role") == "system":
                key = str(msg.get("content", ""))
                if key in seen_system:
                    continue
                seen_system.add(key)
            deduped.append(msg)
        messages = deduped
        for msg in messages:
            if not isinstance(msg, dict):
                continue
            for key in ("images", "audios"):
                items = msg.get(key)
                if isinstance(items, list):
                    msg[key] = [self._load_media_ref(it) if isinstance(it, dict) else it for it in items]
        return messages

    def load_context_messages(self, session_path: str):
        """Восстанавливает LLM-сообщения из сессии.

        Приоритет: messages.json (канонический снапшот) → context.json.
        Для старых сессий (без tool_call_id и без messages.json) пары
        «tool_call ↔ tool_result» восстанавливаются по порядку, а недостающие
        результаты добираются из tools.log. Возвращает валидный список
        сообщений, пригодный для продолжения диалога.
        """
        snapshot = self.load_messages_snapshot(session_path)
        if snapshot is not None:
            return snapshot

        history = self._read_history_soft(session_path)
        if not history:
            return []
        tools_log = self.load_tools_log(session_path)
        messages = self.reconstruct_messages(history, tools_log=tools_log)
        # Рехидратация медиа-ссылок в data-url/base64 для API.
        for msg in messages:
            for key in ("images", "audios"):
                items = msg.get(key)
                if isinstance(items, list):
                    msg[key] = [self._load_media_ref(it) if isinstance(it, dict) else it
                                for it in items]
        return messages

    @staticmethod
    def _jc(v):
        """Канонический ключ сравнения аргументов (для матчинга tools.log)."""
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except Exception:
                return str(v).strip()
        try:
            return json.dumps(v, sort_keys=True, ensure_ascii=False)
        except Exception:
            return str(v)

    def load_tools_log(self, session_path: str) -> list:
        """Читает tools.log (list[dict]); [] если файла/строк нет."""
        path = os.path.join(session_path, "tools.log")
        entries = []
        if not os.path.exists(path):
            return entries
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        entries.append(json.loads(line))
                    except Exception:
                        continue
        except Exception:
            pass
        return entries

    @staticmethod
    def reconstruct_messages(history: list, tools_log: list = None):
        """Собирает валидные messages из записей context.json.

        Совместимо со старым форматом: если у tool-записи нет `tool_call_id`,
        он берётся из ближайшего assistant.tool_calls (по порядку и имени).
        Недостающие результаты добираются из tools.log; если и там пусто —
        подставляется явная заглушка, чтобы последовательность tool_calls →
        tool-результат осталась корректной.
        """
        messages = []
        pending = []  # [(call_id, name, args_json)] из последнего assistant.tool_calls
        # остатки tools.log, ещё не использованные: очередь по (name, args)
        log_index = {}
        if tools_log:
            for e in tools_log:
                if not isinstance(e, dict):
                    continue
                key = (str(e.get("tool", "")), SessionManager._jc(e.get("arguments")))
                log_index.setdefault(key, []).append(e)

        def _take_log_result(call_id, name, args_json):
            q = log_index.get((name, args_json))
            if q:
                e = q.pop(0)
                return str(e.get("full_result", ""))
            return ""

        def _flush_pending():
            # assistant.tool_calls остались без tool-записей — добавляем
            # синтетические tool-сообщения, чтобы диалог был валиден.
            nonlocal pending
            for (pid, pname, pargs) in pending:
                content = _take_log_result(pid, pname, pargs) or "[результат не сохранён]"
                messages.append({
                    "role": "tool",
                    "tool_call_id": pid,
                    "name": pname,
                    "content": content,
                })
            pending = []

        for entry in history:
            if not isinstance(entry, dict):
                continue
            role = entry.get("role")
            if role not in ("system", "user", "assistant", "tool"):
                continue

            if role != "tool" and pending:
                _flush_pending()

            msg = {"role": role, "content": entry.get("content", "")}

            if role == "assistant" and entry.get("tool_calls"):
                msg["tool_calls"] = entry["tool_calls"]
                pending = []
                for tc in entry["tool_calls"]:
                    if not isinstance(tc, dict):
                        continue
                    fn = tc.get("function") or {}
                    pending.append((tc.get("id"), fn.get("name", ""),
                                    SessionManager._jc(fn.get("arguments"))))

            if role == "tool":
                tid = entry.get("tool_call_id")
                name = entry.get("name", "")
                if not tid and pending:
                    # старый формат: связываем по имени, иначе — по порядку
                    idx = next((i for i, (_, pn, _) in enumerate(pending) if name and pn == name), 0)
                    tid, pname, pargs = pending.pop(idx)
                    name = name or pname
                elif tid and pending:
                    idx = next((i for i, (p, _, _) in enumerate(pending) if p == tid), None)
                    if idx is not None:
                        pending.pop(idx)
                if tid:
                    msg["tool_call_id"] = tid
                if name:
                    msg["name"] = name

            if entry.get("media_kind"):
                msg["media_kind"] = entry["media_kind"]
            for key in ("images", "audios"):
                if entry.get(key):
                    msg[key] = entry[key]
            messages.append(msg)

        if pending:
            _flush_pending()
        return messages

    @staticmethod
    def strip_skills_mandate(text: str) -> str:
        """Убирает из промпта обязательную проверку skills/experience.

        Используется при возобновлении сессии: на восстановлении инструкции про
        проверку навыков модели не отправляются (а не «отменяются» другой
        инструкцией).
        """
        if not text:
            return text
        markers = (
            "skills action=list",
            "experience action=list",
            "проверяю наличие навыков",
            "обязан сначала проверить",
            "запрещено использовать",
            "обязательно: начни с",
        )
        kept = [ln for ln in text.splitlines()
                if not any(m in ln.lower() for m in markers)]
        result = "\n".join(kept)
        return re.sub(r"\n{3,}", "\n\n", result)

    @staticmethod
    def _human_duration(seconds) -> str:
        if seconds is None:
            return "неизвестно"
        seconds = int(max(0, seconds))
        d, rem = divmod(seconds, 86400)
        h, rem = divmod(rem, 3600)
        m, s = divmod(rem, 60)
        if d:
            return f"{d}д {h}ч {m}м"
        if h:
            return f"{h}ч {m}м"
        if m:
            return f"{m}м {s}с"
        return f"{s}с"

    def build_resume_brief(self, session_path: str, now: Optional[datetime] = None) -> dict:
        """Собирает компактную сводку для промпта восстановления сессии."""
        history = self._read_history_soft(session_path)

        def _parse(ts):
            try:
                return datetime.fromisoformat(str(ts))
            except Exception:
                return None

        last_dt = None
        for e in history:
            t = _parse(e.get("timestamp"))
            if t and (last_dt is None or t > last_dt):
                last_dt = t
        if last_dt is None:
            for fname in ("context.json", "response.md", "tools.log", "session_raw.log"):
                p = os.path.join(session_path, fname)
                if os.path.exists(p):
                    t = datetime.fromtimestamp(os.path.getmtime(p))
                    if last_dt is None or t > last_dt:
                        last_dt = t

        now = now or datetime.now()
        elapsed = (now - last_dt).total_seconds() if last_dt else None

        # Ход считается завершённым только если последняя запись — финальный
        # ответ ассистента без tool_calls. Иначе сессия прервана (в т.ч. если
        # последняя запись — assistant с tool_calls, tool или user).
        last_entry = history[-1] if history else {}
        last_is_final = (last_entry.get("role") == "assistant"
                         and not last_entry.get("tool_calls")
                         and str(last_entry.get("content", "")).strip())
        state = ("завершена (последний ход закрыт)"
                 if last_is_final else "прервана на середине хода")

        first_user = next((str(e.get("content", "")) for e in history
                           if e.get("role") == "user" and str(e.get("content", "")).strip()), "")
        last_user = next((str(e.get("content", "")) for e in reversed(history)
                          if e.get("role") == "user" and str(e.get("content", "")).strip()), "")
        last_assistant = self._last_final_assistant(history)

        call_ids = [tc.get("id") for e in history if e.get("role") == "assistant"
                    for tc in (e.get("tool_calls") or []) if isinstance(tc, dict)]
        call_ids = [c for c in call_ids if c]
        tool_entries = sum(1 for e in history if e.get("role") == "tool")
        # Старые сессии не хранят tool_call_id, поэтому "пропажу" считаем по
        # числу tool-записей, а не по id (id-пары восстанавливаются на чтении).
        missing = max(0, len(call_ids) - tool_entries)

        def _clip(s, n=600):
            s = (s or "").strip().replace("\r", "")
            return s if len(s) <= n else s[:n] + "…"

        return {
            "SESSION_NAME": os.path.basename(os.path.normpath(session_path)),
            "SESSION_PATH": session_path,
            "RESUME_STATE": state,
            "LAST_ACTIVITY": last_dt.isoformat() if last_dt else "неизвестно",
            "NOW": now.isoformat(),
            "ELAPSED": self._human_duration(elapsed),
            "ORIGINAL_TASK": _clip(first_user),
            "LAST_USER_PROMPT": _clip(last_user),
            # Последний финальный ответ даём целиком (до 4000), иначе агент
            # начинает перечитывать свой отчёт из файлов вместо продолжения.
            "LAST_ASSISTANT_ANSWER": _clip(last_assistant, 4000),
            "HISTORY_LEN": len(history),
            "TOOL_CALLS": len([c for c in call_ids if c]),
            "TOOL_CALLS_MISSING": missing,
        }

    def restore_session(self, session_path: str) -> dict:
        """Формализованное точное восстановление контекста сессии.

        Источник истины — канонический снапшот `messages.json` (exact=True).
        Если его нет (старая сессия) — реконструкция из `context.json`
        (exact=False, derived). Возвращает сам массив сообщений, поэтому
        вызывающий может отличить точный результат от наметки.
        """
        snap_path = os.path.join(session_path, "messages.json")
        payload = None
        if os.path.exists(snap_path):
            try:
                with open(snap_path, "r", encoding="utf-8") as f:
                    payload = json.load(f)
            except Exception:
                payload = None
        if isinstance(payload, dict) and isinstance(payload.get("messages"), list):
            messages = self.load_messages_snapshot(session_path) or []
            saved_at = payload.get("saved_at") or ""
            # Снапшот пишется в конце хода: прерванный ход в него не попадает.
            # Помечаем, что context.json ушёл вперёд, чтобы не считать снапшот
            # полным на момент прерывания.
            last_ctx_ts = ""
            hist = self._read_history_soft(session_path)
            if hist:
                last_ctx_ts = str(hist[-1].get("timestamp") or "")
            return {
                "source": "messages.json",
                "exact": True,
                "model": payload.get("model"),
                "context_limit": payload.get("context_limit"),
                "saved_at": payload.get("saved_at"),
                "stale": bool(saved_at and last_ctx_ts and last_ctx_ts > saved_at),
                "last_context_timestamp": last_ctx_ts or None,
                "messages": messages,
            }
        messages = self.load_context_messages(session_path)
        return {
            "source": "context.json",
            "exact": False,
            "model": None,
            "context_limit": None,
            "saved_at": None,
            "messages": messages,
        }

    def audit_context(self, session_path: str) -> dict:
        """Проверка восстановимости: сколько tool-вызовов без пары/результата."""
        history = self._read_history_soft(session_path)
        call_ids = []
        for e in history:
            if e.get("role") == "assistant":
                for tc in (e.get("tool_calls") or []):
                    if isinstance(tc, dict):
                        call_ids.append(tc.get("id"))
        result_ids = [e.get("tool_call_id") for e in history
                      if e.get("role") == "tool" and e.get("tool_call_id")]
        missing_ids = [c for c in call_ids if c and c not in result_ids]
        return {
            "tool_calls": len(call_ids),
            "tool_results_with_id": len(result_ids),
            "tool_calls_without_result": len(missing_ids),
            "missing_ids": missing_ids,
        }
