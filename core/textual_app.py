"""
Textual приложение для Botinok — стриминг в Static, спойлеры Collapsible в общем потоке.
"""

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import (Input, Static as _TextualStatic, Collapsible, OptionList, Button,
                             Markdown, ProgressBar, TextArea, Checkbox, Label)
from textual.widgets._progress_bar import Bar, ETAStatus
from textual.reactive import reactive
from textual.widgets.option_list import Option
from textual.containers import Vertical, Horizontal, VerticalScroll
# rich.text.Text используется только как renderable для ANSI-вывода (логотип,
# лог терминала) — Rich является внутренним движком Textual. Панели/таблицы/
# прогресс/разметка переведены на нативные виджеты Textual.
from rich.text import Text
from rich.console import Console as RichConsole
from rich.markdown import Markdown as RichMarkdown
from rich.theme import Theme as RichTheme
# Код в пейджере — без фона и через ANSI-палитру терминала, иначе на светлой
# теме он получается почти-белым на светлом и «исчезает».
_PAGER_THEME = RichTheme({"markdown.code": "bold", "markdown.code_block": "none"})
_PAGER_CODE_THEME = "ansi_light"
from core.image_block import ImageBlock, refresh_visible_images
from core import themes as botinok_themes
from core.slash_commands import (prefix_matches as slash_prefix_matches,
                                 command_label as slash_command_label,
                                 command_completion as slash_command_completion)
from core.openai_compat import (get_reasoning_effort, probe_reasoning_cached,
                                is_openai_backend, load_reasoning_cache,
                                reasoning_cache_key, load_cache_entry,
                                save_cache_entry, classify_chat_models)
from typing import Optional, Callable, List
import asyncio
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import threading
from datetime import datetime
_SGR_RE = re.compile(r"\x1b\[([0-9;]*)m")


class Static(_TextualStatic):
    """Textual Static, адаптирующий rich-разметку под активную тему.

    Теним оригинал на уровне модуля: ANY Static(...) / .update(...) в этом
    файле получает WCAG-цвета темы автоматически — новые места не смогут
    «проскочить» (жёлтая версия на белом фоне в баннере именно так и
    проскакивала)."""

    def __init__(self, content="", **kwargs):
        if isinstance(content, str) and kwargs.get("markup", True):
            content = botinok_themes.adapt_markup(content)
        super().__init__(content, **kwargs)

    def update(self, content="", **kwargs):
        if isinstance(content, str) and kwargs.get("markup", True):
            content = botinok_themes.adapt_markup(content)
        return super().update(content, **kwargs)


def filter_mouse_motion(data):
    """Заменить `?1003h` (любое движение мыши) на `?1002h` (кнопки + колесо).

    Textual включает any-event mouse: терминал шлёт MouseMove на каждый пиксель,
    и на каждое движение происходит рендер контента под курсором — на большой
    chafa-картинке это лавина событий и залипание UI. Прокрутка колесом и клики
    работают и в режиме 1002, а «чистое движение» перестаёт приходить.

    На выходе Textual гасит только то, что включал (`?1003l`), — про наш
    подменённый `?1002h` он не знает. Гасим 1002 вместе с 1003, иначе
    mouse-tracking переживает выход из приложения и клики в шелле печатают
    escape-последовательности.
    """
    if not isinstance(data, str):
        return data
    if "\x1b[?1003h" in data:
        data = data.replace("\x1b[?1003h", "\x1b[?1002h")
    if "\x1b[?1003l" in data:
        data = data.replace("\x1b[?1003l", "\x1b[?1003l\x1b[?1002l")
    return data


class ChatScroll(Vertical):
    """Колонка чата: при прокрутке подтягиваем видимые изображения.

    Картинки в чате — ленивые `ImageBlock`: рисуется только попавшее на экран,
    поэтому прокрутка длинной истории с сотнями картинок остаётся быстрой.
    """

    _images_timer = None

    def watch_scroll_y(self, old_value, new_value) -> None:
        # ВАЖНО: базовый наблюдатель двигает ползунок (vertical_scrollbar.position).
        # Без super() полоса прокрутки всегда оставалась бы наверху.
        super().watch_scroll_y(old_value, new_value)
        # НЕ работаем прямо в наблюдателе: монтирование/обновление виджетов во
        # время события скролла сбивает полосу прокрутки. Откладываем на тик.
        try:
            if self._images_timer is not None:
                self._images_timer.stop()
            self._images_timer = self.set_timer(0.03, self._refresh_images)
        except Exception:
            pass

    def _refresh_images(self) -> None:
        self._images_timer = None
        try:
            refresh_visible_images(self)
        except Exception:
            pass


def strip_ansi_backgrounds(text: str) -> str:
    """Убрать фоновые цвета из ANSI (SGR 40–49, 100–107 и 48;…), оставив
    цвет текста, жирность и прочее. Нужно, т.к. палитра терминала может быть
    иной, а фон у inline-кода Rich ломает вид."""
    def repl(match: "re.Match") -> str:
        params = match.group(1)
        if params == "":
            return match.group(0)  # полный сброс — оставляем
        parts = params.split(";")
        kept = []
        i = 0
        while i < len(parts):
            part = parts[i]
            if part == "48":
                nxt = parts[i + 1] if i + 1 < len(parts) else ""
                if nxt == "5":
                    i += 3
                    continue
                if nxt == "2":
                    i += 5
                    continue
                i += 1
                continue
            if part.isdigit() and (40 <= int(part) <= 49 or 100 <= int(part) <= 107):
                i += 1
                continue
            kept.append(part)
            i += 1
        return ("\x1b[" + ";".join(kept) + "m") if kept else ""

    return _SGR_RE.sub(repl, text)


from core.text_width import normalize_cells, cell_truncate, cell_width
from core.shell_screen import format_shell_command
from core.file_kinds import syntax_renderable
from core.clipboard import read_primary_selection
import core.net_meter as net_meter

# Ленивая загрузка истории: сразу рисуем только хвост сессии, остальное — по
# кнопке/прокрутке. На длинной сессии полная отрисовка — десятки секунд и
# подвешивает UI (тысячи виджетов x CSS Textual).
HISTORY_INITIAL_ENTRIES = 200
HISTORY_BATCH_ENTRIES = 200

try:
    from core import process_control as _pc
except Exception:  # pragma: no cover
    _pc = None

SPOILER_PREVIEW = 80
# Для прилипания «вниз» требуется буквальная позиция в самом низу (допуск 1px),
# иначе любой прокрут вверх колесом будет неправильно считаться «я всё ещё внизу»
# и автопрокрутка вернёт к выводу, мешая чтению.
SCROLL_BOTTOM_EPS = 1


class ReasoningScreen(ModalScreen):
    """Модалка переключения режима рассуждения.

    auto — фиксированный дефолт ботинка (параметр не отправляется); остальной
    список диктует сам API (probe_reasoning читает его перечисление из ответа
    400), поэтому новые уровни поддерживаются без изменений кода."""

    def __init__(self, current: str, levels: List[str], default_level=None,
                 on_resolve: Optional[Callable] = None, probing: bool = False,
                 **kwargs):
        super().__init__(**kwargs)
        self.current = current or "auto"
        self.levels = list(levels or [])
        self.default_level = default_level
        self.on_resolve = on_resolve
        self.probing = probing
        self._options: Optional[OptionList] = None

    def _build_options(self):
        opts = [Option("auto — не отправлять параметр (дефолт ботинка)"
                       + ("  ◀ текущий" if self.current == "auto" else ""),
                       id="auto")]
        for lvl in self.levels:
            marks = []
            if self.default_level == lvl:
                marks.append("дефолт API")
            if self.current == lvl:
                marks.append("текущий")
            suffix = ("  — " + ", ".join(marks)) if marks else ""
            opts.append(Option(f"{lvl}{suffix}", id=lvl))
        return opts

    def compose(self) -> ComposeResult:
        head = botinok_themes.adapt_markup("[bold cyan]🧠 Рассуждение (reasoning)[/bold cyan]\n")
        if self.probing:
            head += "[dim]Определяю поддержку у API…[/dim]\n"
        head += "[dim]↑↓ — выбор · Enter — применить · esc — отменить[/dim]"
        yield Static(head, id="reasoning_head")
        self._options = OptionList(*self._build_options(), id="reasoning_options")
        yield self._options

    def on_mount(self) -> None:
        if self._options:
            self._options.focus()

    def refresh_levels(self, levels, default_level=None) -> None:
        """Дополнить список, когда зондирование API завершилось."""
        self.levels = list(levels or [])
        self.default_level = default_level
        self.probing = False
        if self._options is not None:
            try:
                self._options.clear_options()
                for opt in self._build_options():
                    self._options.add_option(opt)
            except Exception:
                pass

    def _resolve(self, value: str) -> None:
        try:
            if self.on_resolve:
                self.on_resolve(value)
        finally:
            self.app.pop_screen()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self._resolve(str(getattr(event.option, "id", "") or ""))

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.app.pop_screen()
            event.stop()


class ModelScreen(ModalScreen):
    """Выбор модели этого сервера: клик по имени модели в шапке.
    Список тянется с сервера (кэш сутки), текущая помечена."""

    def __init__(self, current: str, models: List[dict],
                 on_resolve: Optional[Callable] = None, loading: bool = False,
                 **kwargs):
        super().__init__(**kwargs)
        self.current = current or ""
        self.models = list(models or [])
        self.on_resolve = on_resolve
        self.loading = loading
        self._options: Optional[OptionList] = None

    def _build_options(self):
        opts = []
        for m in self.models:
            mid = str(m.get('id') or "")
            if not mid or m.get('chat', True) is False:
                continue  # не-LLM (эмбеддинги и т.п.) ботинку не подходят
            ctx = m.get('context')
            label = mid + (f"  ({int(ctx)} ctx)" if ctx else "")
            if mid == self.current:
                label += "  ◀ текущая"
            opts.append(Option(label, id=mid))
        return opts

    def compose(self) -> ComposeResult:
        head = botinok_themes.adapt_markup("[bold cyan]📦 Модель этого сервера[/bold cyan]\n")
        if self.loading:
            head += "[dim]Загружаю список с сервера…[/dim]\n"
        head += "[dim]↑↓ — выбор · Enter — применить · esc — отменить[/dim]"
        yield Static(head, id="model_head")
        self._options = OptionList(*self._build_options(), id="model_options")
        yield self._options

    def on_mount(self) -> None:
        if self._options and self.models:
            self._options.focus()

    def refresh_models(self, models: List[dict]) -> None:
        self.models = list(models or [])
        self.loading = False
        if self._options is not None:
            try:
                self._options.clear_options()
                for opt in self._build_options():
                    self._options.add_option(opt)
                self._options.focus()
            except Exception:
                pass

    def _resolve(self, value: str) -> None:
        try:
            if self.on_resolve:
                self.on_resolve(value)
        finally:
            self.app.pop_screen()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self._resolve(str(getattr(event.option, "id", "") or ""))

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.app.pop_screen()
            event.stop()


class CtxScreen(ModalScreen):
    """Размер контекста: клик по «Контекст» в шапке. Лесенка от максимума
    модели (вдвое вниз, не ниже 8192) плюс свой вариант вручную."""

    def __init__(self, current: int, max_ctx=None,
                 on_resolve: Optional[Callable] = None, **kwargs):
        super().__init__(**kwargs)
        self.current = int(current or 8192)
        self.max_ctx = int(max_ctx) if max_ctx else None
        self.on_resolve = on_resolve
        self._options: Optional[OptionList] = None
        self._custom_mode = False

    def _sizes(self):
        ladder = []
        v = self.max_ctx or self.current
        while v >= 8192 and len(ladder) < 8:
            if v not in ladder:
                ladder.append(v)
            v //= 2
        if self.current >= 8192 and self.current not in ladder:
            ladder.append(self.current)
        if not ladder:
            ladder = [s for s in (8192, 16384, 32768, 65536, 131072, 262144)
                      if not self.max_ctx or s <= self.max_ctx] or [8192]
        ladder.sort(reverse=True)
        return ladder

    def _build_options(self):
        opts = []
        for i, size in enumerate(self._sizes()):
            desc = []
            if self.max_ctx and size == self.max_ctx:
                desc.append("максимум модели")
            if size == self.current:
                desc.append("текущий")
            label = f"{size:>7}" + ("  — " + ", ".join(desc) if desc else "")
            opts.append(Option(label, id=str(size)))
        opts.append(Option("Свой вариант…", id="custom"))
        return opts

    def compose(self) -> ComposeResult:
        head = botinok_themes.adapt_markup("[bold cyan]📐 Размер контекста[/bold cyan]\n")
        head += ("[dim]↑↓ — выбор · Enter — применить · esc — отменить[/dim]")
        yield Static(head, id="ctx_head")
        self._options = OptionList(*self._build_options(), id="ctx_options")
        yield self._options

    def on_mount(self) -> None:
        if self._options:
            self._options.focus()

    def apply_max_ctx(self, max_ctx) -> None:
        """Дополнить лесенку, когда максимум модели стал известен (фон-замер)."""
        if max_ctx:
            self.max_ctx = int(max_ctx)
            if self._options is not None:
                try:
                    keep = self._options.highlighted
                    self._options.clear_options()
                    for opt in self._build_options():
                        self._options.add_option(opt)
                    if keep is not None:
                        self._options.highlighted = min(keep, self._options.option_count - 1)
                except Exception:
                    pass

    def _resolve(self, value: str) -> None:
        try:
            if self.on_resolve:
                self.on_resolve(value)
        finally:
            self.app.pop_screen()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        opt_id = str(getattr(event.option, "id", "") or "")
        if opt_id == "custom":
            self._custom_mode = True
            self.mount(Input(placeholder="размер контекста в токенах, напр. 24576",
                             id="ctx_input"))
            self.query_one("#ctx_input", Input).focus()
        else:
            self._resolve(opt_id)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        raw = event.value.strip().replace(" ", "").replace("_", "")
        try:
            n = int(raw)
            if n < 1024:
                raise ValueError
        except ValueError:
            self.query_one("#ctx_input", Input).value = ""
            return
        self._resolve(str(n))

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.app.pop_screen()
            event.stop()


class ConfirmationScreen(ModalScreen):
    """Модальный экран согласия на опасное действие.

    Заменяет ручной ввод 'y': пользователь выбирает действие из списка
    (OptionList) или нажимает горячие клавиши y/n/esc.
    """

    BINDINGS = []  # обрабатываем клавиши вручную через on_key

    def __init__(self, tool_name: str, args_display: str, warn_text: str = "",
                 on_resolve: Optional[Callable] = None, kind: str = "confirm", **kwargs):
        super().__init__(**kwargs)
        self.tool_name = tool_name
        self.args_display = args_display
        self.warn_text = warn_text
        self.on_resolve = on_resolve
        self.kind = kind
        self._switch_kind = (kind == "switch")
        self._reason_mode = False
        self._body: Optional[Static] = None
        self._options: Optional[OptionList] = None
        self._auto: Optional[Checkbox] = None

    def _esc(self, text: str) -> str:
        return str(text or "").replace("[", r"\[")

    def compose(self) -> ComposeResult:
        warn = f"{self._esc(self.warn_text)}\n" if self.warn_text else ""
        if self._switch_kind:
            title = "[bold red]🔓 ТРЕБУЕТСЯ ОПАСНЫЙ РЕЖИМ[/bold red]"
            lead = ("[bold yellow]Инструмент[/bold yellow] "
                    f"{self._esc(self.tool_name)} хочет выполнить действие вне сессии.\n"
                    "[dim]Переключить опасный режим и выполнить?[/dim]")
        else:
            title = "[bold red]⚠️  ПОДТВЕРДИТЕ ОПАСНОЕ ДЕЙСТВИЕ[/bold red]"
            lead = (f"[bold yellow]Инструмент:[/bold yellow] {self._esc(self.tool_name)}\n"
                    f"[bold yellow]Аргументы:[/bold yellow] {self._esc(self.args_display)}")
        self._body = Static(
            f"{title}\n{lead}\n{warn}"
            f"[dim]y — да · n/esc — нет · ↑↓ — выбор · Enter — подтвердить[/dim]",
            id="confirm_body")
        yield self._body
        if self._switch_kind:
            opts = [
                Option("✅ Да, переключить и выполнить", id="yes"),
                Option("❌ Нет, отменить", id="no"),
            ]
        else:
            opts = [
                Option("✅ Да, выполнить", id="yes"),
                Option("❌ Нет, отменить", id="no"),
                Option("✏️  Отменить с причиной", id="no_reason"),
            ]
        self._options = OptionList(*opts, id="confirm_options")
        with Horizontal(id="confirm_choice_row"):
            yield self._options
            if not self._switch_kind:
                self._auto = Checkbox("Автосогласие на сессию (a)", id="confirm_auto")
                yield self._auto

    def on_mount(self) -> None:
        if self._options:
            self._options.focus()

    def _auto_checked(self) -> bool:
        try:
            return bool(self._auto and self._auto.value)
        except Exception:
            return False

    def _resolve(self, choice: str, reason: str = "") -> None:
        confirmed = (choice == "yes")
        final_reason = reason if (choice == "no_reason" and reason) else ""
        try:
            if self.on_resolve:
                self.on_resolve(confirmed, final_reason, self._auto_checked())
        finally:
            self.app.pop_screen()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        opt_id = getattr(event.option, "id", "") or ""
        if opt_id == "no_reason":
            # Переходим в режим ввода причины: показываем мини-инпут.
            self._reason_mode = True
            if self._body is not None:
                self._body.update(
                    getattr(self._body, "content", "")
                    + botinok_themes.adapt_markup(
                        "\n[bold cyan]Причина отказа (Enter — отправить, esc — просто отменить):[/bold cyan]"))
            reason_input = Input(placeholder="причина отказа...", id="reason_input")
            self.mount(reason_input)
            reason_input.focus()
        else:
            self._resolve(opt_id)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if not self._reason_mode:
            return
        reason = event.value.strip()
        self._resolve("no_reason", reason or "Отменено пользователем без объяснения причин.")

    def on_key(self, event) -> None:
        if self._reason_mode:
            # В режиме ввода причины esc отменяет без причины, Enter обрабатывается on_input_submitted.
            if event.key == "escape":
                self._resolve("no")
                event.stop()
            return
        k = event.key.lower()
        if k in ("y", "д"):
            self._resolve("yes")
            event.stop()
        elif k in ("n", "escape"):
            self._resolve("no")
            event.stop()
        elif k in ("a", "ф"):
            if self._auto is not None:
                self._auto.value = not self._auto.value
            event.stop()


class StopInterruptScreen(ModalScreen):
    """Esc во время работы инструмента: диалог согласия на жёсткое прерывание.

    Перечисляет работающие инструменты (имя, живая деталь/запрос, сколько
    работают). y/Enter — жёсткое прерывание: убийство групп процессов через
    process_control.kill_all, срабатывает и для зависших инструментов, которые
    не проверяют флаг. n/esc — обычное (мягкое) прерывание: процессы сами
    увидят флаг и аккуратно завершатся.
    """

    CSS = """
    StopInterruptScreen { align: center middle; }
    #stop_box { width: 76%; height: auto; border: solid $err; padding: 1 2;
                background: $surface; }
    #stop_tools { height: auto; max-height: 12; padding: 0 0 1 0; }
    #stop_options { height: auto; border: none; padding: 0;
                    background: transparent; width: 1fr; }
    #stop_options:focus { border: none; }
    """

    def __init__(self, running_tools, on_resolve: Optional[Callable] = None, **kwargs):
        super().__init__(**kwargs)
        self.running_tools = list(running_tools or [])
        self.on_resolve = on_resolve
        self._options: Optional[OptionList] = None

    def _esc(self, text: str) -> str:
        return str(text or "").replace("[", r"\[")

    def _dur(self, secs: float) -> str:
        secs = int(max(0, secs))
        if secs < 60:
            return f"{secs} с"
        if secs < 3600:
            return f"{secs // 60} мин {secs % 60:02d} с"
        return f"{secs // 3600} ч {(secs % 3600) // 60:02d} мин"

    def compose(self) -> ComposeResult:
        now = time.time()
        lines = []
        for t in self.running_tools:
            try:
                started = now - float(t.get("start_time") or now)
            except Exception:
                started = 0.0
            detail = str(t.get("detail") or t.get("query") or "").strip()
            line = (f"[cyan]{self._esc(str(t.get('name') or '?'))}[/cyan] "
                    f"[dim]{self._dur(started)}[/dim]")
            if detail:
                line += f" [dim]{self._esc(detail[:70])}[/dim]"
            lines.append(botinok_themes.adapt_markup(line))
        tools_text = "\n".join(lines) if lines else "[dim]инструменты уже завершились[/dim]"
        with Vertical(id="stop_box"):
            yield Static("[bold red]⏹ Работают инструменты[/bold red]")
            yield Static(tools_text, id="stop_tools")
            self._options = OptionList(
                Option("⛔ Жёстко прервать — убить процессы инструментов", id="hard"),
                Option("⏹ Прервать обычно — аккуратная остановка", id="soft"),
                id="stop_options")
            yield self._options
            yield Static("[dim]y/Enter — жёстко · n/esc — обычное прерывание · "
                         "↑↓ — выбор[/dim]")

    def on_mount(self) -> None:
        if self._options:
            self._options.focus()

    def _resolve(self, hard: bool) -> None:
        try:
            if self.on_resolve:
                self.on_resolve(hard)
        finally:
            self.app.pop_screen()

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        self._resolve((getattr(event.option, "id", "") or "") == "hard")

    def on_key(self, event) -> None:
        k = event.key.lower()
        if k in ("y", "д", "enter"):
            self._resolve(True)
            event.stop()
        elif k in ("n", "т", "escape"):
            self._resolve(False)
            event.stop()


class ApiKeyScreen(ModalScreen):
    """Окошко ввода API-ключа.

    Показывается, когда LLM-сервер вернул 401/403 (ключ не задан, отозван,
    неверный) или при первом запуске с пустым ApiKey. Содержит ссылку на
    страницу выдачи ключа (клик открывает браузер) и поле ввода.
    """

    def __init__(self, server_label: str = "", key_url: str = "", reason: str = "",
                 on_resolve: Optional[Callable] = None,
                 title: str = "", intro: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        self.server_label = server_label
        self.key_url = key_url
        self.reason = reason
        self.on_resolve = on_resolve
        # Переопределяемые заголовок/лид для добровольной смены ключа (/key):
        # по умолчанию — как при 401/403 («сервер отклонил запрос»).
        self.title_text = title
        self.intro_text = intro

    def compose(self) -> ComposeResult:
        server = (self.server_label or "LLM-сервер").replace("[", r"\[")
        title = (self.title_text or "🔑 Требуется API-ключ").replace("[", r"\[")
        if self.intro_text is None:
            intro = f"{server} отклонил запрос."
        else:
            intro = str(self.intro_text).replace("[", r"\[")
        reason = (str(self.reason or '')[:200]).replace("[", r"\[")
        reason = f"\n[dim]{reason}[/dim]" if reason else ""
        link = f'[link="{self.key_url}"]{self.key_url}[/link]' if self.key_url else ""
        link_line = f"Получить ключ (клик откроет браузер): {link}\n" if link else ""
        yield Static(
            f"[bold yellow]{title}[/bold yellow]\n"
            f"{intro}{reason}\n"
            f"{link_line}"
            "[dim]Вставьте ключ и нажмите Enter · esc — отмена[/dim]",
            id="apikey_body")
        yield Input(password=True, placeholder="вставьте API-ключ…",
                    id="apikey_input")

    def on_mount(self) -> None:
        try:
            self.query_one("#apikey_input", Input).focus()
        except Exception:
            pass

    def on_input_submitted(self, event: Input.Submitted) -> None:
        self._resolve((event.value or "").strip() or None)

    def on_key(self, event) -> None:
        if event.key == "escape":
            self._resolve(None)
            event.stop()

    def _resolve(self, key) -> None:
        try:
            if self.on_resolve:
                self.on_resolve(key)
        finally:
            self.app.pop_screen()


class ConfirmInline(Vertical):
    """Встроенное в окно вывода подтверждение опасного действия.

    Не накрывает правые панели (в отличие от модального ConfirmationScreen):
    живёт в `#content` над терминалом/чатом. Логика та же: y/д — да,
    n/esc — нет, ↑↓ + Enter — выбор, «Отменить с причиной» — мини-инпут.
    """

    BINDINGS = []

    def __init__(self, tool_name: str, args_display: str, warn_text: str = "",
                 on_resolve: Optional[Callable] = None, kind: str = "confirm", **kwargs):
        super().__init__(**kwargs)
        self.tool_name = tool_name
        self.args_display = args_display
        self.warn_text = warn_text
        self.on_resolve = on_resolve
        self.kind = kind
        self._switch_kind = (kind == "switch")
        self._reason_mode = False
        self._body: Optional[Static] = None
        self._options: Optional[OptionList] = None
        self._auto: Optional[Checkbox] = None
        try:
            self._args = json.loads(args_display)
        except Exception:
            self._args = None

    def _esc(self, text: str) -> str:
        return str(text or "").replace("[", r"\[")

    def _command(self) -> Optional[str]:
        if isinstance(self._args, dict):
            cmd = self._args.get("command")
            if isinstance(cmd, str) and cmd.strip():
                return cmd
        return None

    def _args_block(self):
        """Тело для показа: команда (развёрнутая) либо pretty-JSON аргументов.

        Возвращает Rich-renderable с подсветкой синтаксиса (bash/json) либо
        обычную строку, если язык неизвестен.
        """
        cmd = self._command()
        if cmd is not None:
            return syntax_renderable(format_shell_command(cmd), "bash")
        if isinstance(self._args, dict):
            try:
                return syntax_renderable(
                    json.dumps(self._args, ensure_ascii=False, indent=2)[:4000], "json")
            except Exception:
                pass
        return str(self.args_display or "")[:4000]

    def compose(self) -> ComposeResult:
        warn = f"{self._esc(self.warn_text)}\n" if self.warn_text else ""
        has_cmd = self._command() is not None
        label = "Команда:" if has_cmd else "Аргументы:"
        if self._switch_kind:
            title = "[bold red]🔓 ТРЕБУЕТСЯ ОПАСНЫЙ РЕЖИМ[/bold red]"
            lead = (f"[bold yellow]Инструмент[/bold yellow] {self._esc(self.tool_name)} "
                    "хочет выполнить действие вне сессии.\n"
                    "[dim]Переключить опасный режим и выполнить?[/dim]")
        else:
            title = "[bold red]⚠️  ПОДТВЕРДИТЕ ОПАСНОЕ ДЕЙСТВИЕ[/bold red]"
            lead = (f"[bold yellow]Инструмент:[/bold yellow] {self._esc(self.tool_name)}\n"
                    f"[bold yellow]{label}[/bold yellow]")
        self._body = Static(
            f"{title}\n{lead}\n{warn}"
            f"[dim]y — да · n/esc — нет · ↑↓ — выбор · Enter — подтвердить[/dim]",
            id="inline_confirm_body")
        yield self._body
        # Развёрнутая команда/аргументы — в прокручиваемом блоке, чтобы
        # длинную команду было удобно читать глазами прямо в подтверждении.
        yield VerticalScroll(
            Static(self._args_block(), markup=False, id="inline_confirm_cmd"),
            id="inline_confirm_cmd_scroll")
        if self._switch_kind:
            opts = [
                Option("✅ Да, переключить и выполнить", id="yes"),
                Option("❌ Нет, отменить", id="no"),
            ]
        else:
            opts = [
                Option("✅ Да, выполнить", id="yes"),
                Option("❌ Нет, отменить", id="no"),
                Option("✏️  Отменить с причиной", id="no_reason"),
            ]
        self._options = OptionList(*opts, id="inline_confirm_options")
        with Horizontal(id="inline_confirm_choice_row"):
            yield self._options
            if not self._switch_kind:
                self._auto = Checkbox("Автосогласие на сессию (a)", id="inline_confirm_auto")
                yield self._auto

    def on_mount(self) -> None:
        if self._options:
            self._options.focus()

    def _auto_checked(self) -> bool:
        try:
            return bool(self._auto and self._auto.value)
        except Exception:
            return False

    def _resolve(self, choice: str, reason: str = "") -> None:
        confirmed = (choice == "yes")
        final_reason = reason if (choice == "no_reason" and reason) else ""
        try:
            if self.on_resolve:
                self.on_resolve(confirmed, final_reason, self._auto_checked())
        finally:
            self._hide()

    def _hide(self) -> None:
        try:
            app = self.app
        except Exception:
            app = None
        if app is not None:
            try:
                app.hide_inline_confirmation()
            except Exception:
                pass

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        opt_id = getattr(event.option, "id", "") or ""
        if opt_id == "no_reason":
            self._reason_mode = True
            if self._body is not None:
                self._body.update(
                    getattr(self._body, "content", "")
                    + botinok_themes.adapt_markup(
                        "\n[bold cyan]Причина отказа (Enter — отправить, esc — просто отменить):[/bold cyan]"))
            reason_input = Input(placeholder="причина отказа...", id="inline_confirm_reason")
            self.mount(reason_input)
            reason_input.focus()
        else:
            self._resolve(opt_id)

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if not self._reason_mode:
            return
        reason = event.value.strip()
        self._resolve("no_reason", reason or "Отменено пользователем без объяснения причин.")

    def on_key(self, event) -> None:
        if self._reason_mode:
            if event.key == "escape":
                self._resolve("no")
                event.stop()
            return
        k = event.key.lower()
        if k in ("y", "д"):
            self._resolve("yes")
            event.stop()
        elif k in ("n", "escape"):
            self._resolve("no")
            event.stop()
        elif k in ("a", "ф") and not self._switch_kind:
            if self._auto is not None:
                self._auto.value = not self._auto.value
            event.stop()


class Composer(TextArea):
    """Многострочный композер ввода.

    Enter — отправка, Alt+Enter — новая строка (работает в любом терминале),
    Ctrl+J — тоже новая строка, Shift+Enter — там, где терминал его различает.
    Esc — очистить, Alt+↑/↓ — история. Вставка из буфера (bracketed paste:
    Shift+Insert / Ctrl+Shift+V) и средней кнопкой (primary selection) вставляет
    текст целиком и НЕ отправляет; дополнительно есть защита от «всплеска» ввода
    на терминалах без bracketed paste (Enter внутри вставки становится переводом
    строки, а не отправкой).
    """

    BINDINGS = [
        Binding("alt+up", "history_prev", "Предыдущий вопрос", show=False),
        Binding("alt+down", "history_next", "Следующий вопрос", show=False),
        Binding("f6", "chat_pager", "Чат в пейджере", show=False),
    ]

    class Submitted(Message):
        """Пользователь отправил ввод (Enter)."""

        def __init__(self, value: str) -> None:
            self.value = value
            super().__init__()

    # «Всплеск» ввода = вставка из буфера на терминале без bracketed paste:
    # символы идут пачкой с почти нулевым интервалом. Ловим это по времени МЕЖДУ
    # КЛАВИШАМИ прямо здесь, до обработки Enter: TextArea.Changed обрабатывается
    # уже после клавиш, и окно не успевало открыться (вставка рассылалась по
    # строкам, как у opencode без bracketed paste).
    PASTE_GAP = 0.02
    PASTE_WINDOW = 0.25

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._paste_until = 0.0
        self._prev_len = 0
        self._last_change = 0.0
        self._last_key_time = 0.0

    async def _on_key(self, event) -> None:
        key = getattr(event, "key", "") or ""
        now = time.time()
        if getattr(event, "is_printable", False) and getattr(event, "character", None):
            if self._last_key_time and (now - self._last_key_time) < self.PASTE_GAP:
                self._paste_until = now + self.PASTE_WINDOW
            self._last_key_time = now
        # Ctrl+Enter (если терминал его различает) — отправка, как обычный Enter.
        if key in ("enter", "ctrl+enter"):
            event.stop()
            event.prevent_default()
            if time.time() < self._paste_until:
                # Похоже на вставку из буфера — не отправляем.
                self.insert("\n")
            else:
                # Enter при открытом списке slash-команд: неполный префикс
                # дописывается вместо отправки (дальше — опять Enter).
                if getattr(self.app, "slash_try_complete_on_enter",
                           lambda: False)():
                    return
                self.action_submit()
            return
        # Новая строка: Alt+Enter — универсально (VTE/xterm/VS Code), Ctrl+J —
        # везде, Shift+Enter — там, где терминал умеет его различать.
        if key in ("alt+enter", "shift+enter", "ctrl+j"):
            event.stop()
            event.prevent_default()
            self.insert("\n")
            return
        if key == "ctrl+r":
            # Ускорение повтора при сбое связи (пока Composer держит фокус).
            event.stop()
            event.prevent_default()
            app = self.app
            if getattr(app, "turn_in_progress", lambda: False)():
                try:
                    app.request_retry()
                except Exception:
                    pass
            return
        # Список slash-команд: ↓/↑ ходят по кандидатам, Tab — подставить
        # выбранную (перехватываем, пока список открыт).
        if key in ("down", "up", "tab") and \
                getattr(self.app, "slash_popup_visible", lambda: False)():
            event.stop()
            event.prevent_default()
            if key == "down":
                self.app.slash_popup_move(1)
            elif key == "up":
                self.app.slash_popup_move(-1)
            else:
                self.app.slash_complete()
            return
        if key == "escape":
            event.stop()
            event.prevent_default()
            # Во время генерации Esc — сигнал остановки, а не очистка ввода.
            # Composer держит фокус и не даёт клавише всплыть до App.on_key,
            # поэтому останавливаем сессию прямо здесь.
            app = self.app
            if app.turn_in_progress():
                try:
                    app.handle_escape()
                except Exception:
                    pass
                return
            # Esc первым делом закрывает список команд, вторым — очищает ввод.
            if getattr(app, "slash_popup_visible", lambda: False)():
                app.slash_hide_popup()
                return
            self.text = ""
            return
        await super()._on_key(event)

    def action_submit(self) -> None:
        text = (self.text or "").strip()
        if text:
            self.post_message(self.Submitted(text))

    @staticmethod
    def _normalize_paste(text: str) -> str:
        """Терминалы (VTE) внутри bracketed paste разделяют строки как `\\r`/`\\r\\n`."""
        return text.replace("\r\n", "\n").replace("\r", "\n")

    def _insert_via_keyboard(self, text: str) -> None:
        result = self._replace_via_keyboard(text, *self.selection)
        if result is not None:
            self.move_cursor(result.end_location)
        self._paste_until = time.time() + self.PASTE_WINDOW

    async def _on_paste(self, event) -> None:
        """Bracketed paste: вставляем текст целиком (редактор с прокруткой)."""
        if self.read_only:
            return
        text = getattr(event, "text", "") or ""
        if not text:
            return
        # prevent_default обязателен: Textual вызывает _on_paste по всей MRO,
        # то есть и базовый TextArea._on_paste — иначе текст вставится дважды.
        event.prevent_default()
        event.stop()
        self._insert_via_keyboard(self._normalize_paste(text))
        self.focus()

    def insert_paste(self, text: str) -> None:
        """Вставить готовый текст (в т.ч. многострочный) без отправки."""
        if not text:
            return
        self._insert_via_keyboard(self._normalize_paste(text))

    def action_chat_pager(self) -> None:
        """F6 из поля ввода (оно в фокусе) — открыть чат в пейджере."""
        try:
            self.app.action_open_chat_in_pager()
        except Exception:
            pass

    def action_history_prev(self) -> None:
        app = self.app
        if hasattr(app, "_composer_history"):
            app._composer_history(self, -1)

    def action_history_next(self) -> None:
        app = self.app
        if hasattr(app, "_composer_history"):
            app._composer_history(self, +1)


class _LivePercentageStatus(Label):
    """Процент занятости контекста с десятыми: тикает в реальном времени,
    когда целое ещё не сдвинулось и полоса стоит."""

    DEFAULT_CSS = """
    _LivePercentageStatus {
        width: 6;
        content-align-horizontal: right;
    }
    """

    percentage: reactive[Optional[float]] = reactive(None)

    def render(self):
        return "--%" if self.percentage is None else f"{self.percentage * 100:.1f}%"


class LiveProgressBar(ProgressBar):
    """Тонкая полоса как прежде, но со живым счётчиком процента."""

    def compose(self):
        if self.show_bar:
            yield (Bar(id="bar", clock=self._clock, bar_renderable=self.BAR_RENDERABLE)
                   .data_bind(ProgressBar.percentage)
                   .data_bind(ProgressBar.gradient))
        if self.show_percentage:
            yield _LivePercentageStatus(id="percentage").data_bind(ProgressBar.percentage)
        if self.show_eta:
            yield ETAStatus(id="eta").data_bind(eta=ProgressBar._display_eta)


class BotinokTextualApp(botinok_themes.ThemedAppMixin, App):
    """Textual приложение для Botinok."""

    CSS = """
    Screen { layout: vertical; }
    #header_row { height: 1; min-height: 1; max-height: 1; padding: 0; margin: 0;
                  background: $hdr-bg; }
    #header_row.dangerous { background: $danger-bg; }
    #header_row.proofreader { background: $warn-bg; }
    #header { width: 1fr; height: 1; padding: 0; margin: 0;
              content-align: center middle; background: transparent; color: $hdr-fg; text-style: bold; }
    /* Флаг автосогласия в шапке: виден только когда включён; клик — отключить. */
    #auto_flag { width: auto; height: 1; padding: 0 1; margin: 0; display: none;
                 background: $flag-bg; color: $flag-fg; text-style: bold; }
    #auto_flag.on { display: block; }
    #reasoning_head { width: 100%; padding: 1; }
    #reasoning_options { height: auto; max-height: 16; }
    #model_head, #ctx_head { width: 100%; padding: 1; }
    #model_options, #ctx_options { height: auto; max-height: 16; }
    /* Иконка переключателя тем в левом верхнем углу шапки: клик — цикл. */
    .theme_btn { width: auto; height: 1; padding: 0 1; margin: 0; border: none;
                 background: transparent; color: $hdr-fg; }
    .theme_btn:hover { text-style: bold underline; }
    /* Тумблер веб-зеркала в шапке: приглушённый текст — выключено, яркий
       со ссылкой — работает. Цвет ссылки — светлый $web-on на цветной шапке
       (в дневной теме зелёный $ok на синем фоне был нечитаем). */
    #web_btn { width: auto; height: 1; padding: 0 1; margin: 0; border: none;
               background: transparent; color: $hdr-fg; text-style: dim; }
    #web_btn:hover { text-style: bold underline; }
    #web_btn.on { color: $web-on; text-style: bold; }
    /* Кнопка «открыть текст чата в терминале» — без фона, лёгкий акцент. */
    #chat_pager_btn { width: auto; height: 1; min-height: 1; max-height: 1; min-width: 0;
                     padding: 0 1; margin: 0 0 0 0; border: none;
                     background: transparent; color: $pager-fg; text-style: bold; }
    #chat_pager_btn:hover, #chat_pager_btn:focus {
                     background: transparent; color: $hl; text-style: bold underline; }
    #main { height: 1fr; }
    #content { width: 2fr; height: 1fr; padding: 0; }
    #diag { height: auto; max-height: 16; width: 1fr; background: transparent; border: none; padding: 0; }
    #diag CollapsibleTitle { width: 1fr; padding: 0; color: $hl; }
    #diag_scroll { height: auto; max-height: 14; }
    #diag_list { height: auto; }
    #diag_list .diag_row { height: auto; width: 1fr; }
    #diag_list .diag_prefix { width: auto; height: auto; }
    #diag_list .diag_text { width: 1fr; height: auto; }
    #diag_list Collapsible { width: 1fr; height: auto; background: transparent;
                             border: none; padding: 0; }
    #diag_list CollapsibleTitle { padding: 0; width: 1fr; }
    #inline_confirm { height: auto; max-height: 60%; display: none;
                      border: solid $err; padding: 0 1; background: $surface; }
    #inline_confirm.active { display: block; }
    #inline_confirm ConfirmInline { height: auto; }
    #inline_confirm_body { height: auto; padding: 0 1; }
    #inline_confirm_cmd_scroll { height: auto; max-height: 12; overflow-y: auto; }
    #inline_confirm_cmd { height: auto; background: $cmd-bg; color: $cmd-fg; padding: 0 1;
                         border: round $cmd-border; }
    #inline_confirm_options { height: auto; max-height: 10; border: none;
                              padding: 0; background: transparent; width: 1fr; }
    #inline_confirm_options:focus { border: none; }
    #inline_confirm_reason { height: 3; }
    /* Строка выбора согласия + галочка автосогласия на сессию. */
    #inline_confirm_choice_row, #confirm_choice_row { height: auto; }
    #inline_confirm_auto, #confirm_auto { width: auto; height: auto; margin: 0 0 0 2; }
    /* Запасной модальный вариант: без вложенной рамки OptionList. */
    #confirm_options { border: none; padding: 0; background: transparent; width: 1fr; }
    #inline_shell { height: 50%; display: none; border: solid $hl; padding: 0; }
    #inline_shell.active { display: block; }
    #inline_shell ShellInline { height: 1fr; }
    #inline_shell_title { height: 1; background: $hl; color: $accent-fg;
                          text-style: bold; padding: 0 1; }
    #inline_shell_cmd, #shell_cmd { height: auto; max-height: 40%; display: none;
                                    background: $cmd-bg; color: $cmd-fg;
                                    padding: 0 1; border: none; }
    #inline_shell_cmd.show, #shell_cmd.show { display: block; }
    /* Раскрытая команда отделена рамкой (без цветного фона), чтобы визуально
       отличать её от результата под ней. */
    #inline_shell_cmd.show, #shell_cmd.show { background: $cmd-bg; color: $cmd-fg;
                                              border: round $cmd-border; }
    /* Когда команда раскрыта — сокращённая (title) не показывается. */
    ShellInline.cmd-open #inline_shell_title { display: none; }
    ShellScreen.cmd-open #shell_title { display: none; }
    #inline_shell_log { height: 1fr; border: none; padding: 0 1; background: $shell-bg; }
    #inline_shell_hint { height: 1; color: $text-muted; padding: 0 1; }
    #inline_shell_bottom { height: 3; }
    #inline_shell_input { height: 3; width: 1fr; }
    #inline_shell_buttons { height: 3; width: auto; align: right middle; }
    #inline_shell_buttons Button { min-width: 12; height: 3; margin: 0 1; }
    #chat { height: 1fr; min-height: 3; border: solid $ok; padding: 0 1; overflow-y: auto; }
    #chat_toolbar { dock: top; height: 1; min-height: 1; width: 1fr; align-horizontal: right; }
    #load_older { width: 1fr; height: 1; min-height: 1; margin: 0; padding: 0 1;
                  background: transparent; border: none; color: $hl; }
    #load_older:hover { background: $primary 30%; }
    .history_batch { height: auto; width: 1fr; }
    #right { width: 1fr; }
    #shells { height: auto; max-height: 50%; display: none; border: solid $hl; padding: 0; }
    #shells.has-items { display: block; }
    #shells_title { height: 1; color: $hl; text-style: bold; padding: 0 1; }
    #shells_active { height: 1; padding: 0 1; color: $success; }
    #shells Horizontal { height: 1; }
    #shells Button { height: 1; min-height: 1; min-width: 0; margin: 0; padding: 0 1;
                     border: none; text-align: left; text-overflow: ellipsis;
                     content-align: left middle; }
    #shells Button.restore { width: 1fr; }
    #shells Static.stamp { width: auto; height: 1; padding: 0 1; color: $text-muted; }
    #shells Button.kill { width: 3; min-width: 3; text-align: center;
                          content-align: center middle; }
    #retry_btn { display: none; color: $warn; text-style: bold; padding: 0 1; }
    #stats { height: auto; border: round $warn; border-title-color: $warn;
             border-title-style: bold; padding: 0 1; }
    #stats_rows { height: auto; }
    #ctx_bar { height: 1; width: 100%; layout: horizontal; }
    #ctx_bar #bar { width: 1fr; }
    #ctx_bar.low .bar--bar { color: $ok; }
    #ctx_bar.mid .bar--bar { color: $warn; }
    #ctx_bar.high .bar--bar { color: $err; }
    #tools { height: 1fr; border: round $hl; border-title-color: $hl;
             border-title-style: bold; }
    #tools_list { height: 1fr; overflow-y: auto; }
    #tools_list Collapsible { width: 1fr; height: auto; background: transparent;
                              border: none; padding: 0; }
    #tools_list CollapsibleTitle { padding: 0; width: 1fr; color: $text; }
    #footer { height: 3; border: round $hl; border-title-color: $hl; padding: 0 1; }
    Input { height: 3; }
    #input { height: 3; min-height: 3; max-height: 10; }
    /* Список slash-команд над вводом: появляется на «/», фильтруется по
       префиксу; OptionList без рамки (рамку держит контейнер). */
    #slash_popup { display: none; height: auto; max-height: 12; width: 1fr;
                   background: $surface; border: round $hl; padding: 0 1; }
    #slash_options { height: auto; max-height: 12; border: none; padding: 0;
                     background: transparent; }
    #slash_options:focus { border: none; }
    #slash_options > .option-list--option-highlighted {
                     background: $panel; color: $text; text-style: bold; }
    /* Очередь «мыслей»: висит внизу над полем ввода, у каждой — крестик отмены. */
    #thought_queue { height: auto; max-height: 8; display: none;
                     background: $surface; border-top: solid $panel; padding: 0 1; }
    #thought_queue.-visible { display: block; }
    .thought_chip { height: 1; }
    .thought_text { width: 1fr; color: $text-muted; }
    .thought_del { width: 3; min-width: 3; height: 1; border: none; padding: 0;
                   background: transparent; color: $err; }
    .thought_del:hover { background: $error 30%; }
    Collapsible { width: 1fr; height: auto; background: transparent; border: none; padding: 0; }
    CollapsibleTitle { color: $text-muted; padding: 0 1; width: 1fr; }
    """

    BINDINGS = [
        Binding("f6", "open_chat_in_pager", "Чат в пейджере", show=False),
    ]

    def __init__(self, session_path: str = "", on_submit: Optional[Callable] = None,
                 on_slash_command: Optional[Callable] = None, version: str = "",
                 initial_prompt: str = "", theme: str = "",
                 config_path: Optional[str] = None, **kwargs):
        super().__init__(**kwargs)
        self.session_path = session_path
        self.version = version
        self.initial_prompt = initial_prompt
        self.on_submit = on_submit
        self.on_slash_command = on_slash_command
        # Темы (mixin зарегистрировал палитры и применил глобальный выбор);
        # явный параметр theme — переопределение (например, из локального конфига).
        self.config_path = config_path
        if theme in botinok_themes.THEME_ORDER:
            self.theme = theme
        self.chat: Optional[Vertical] = None
        self.stream_static: Optional[Static] = None
        self.stats_rows: Optional[Static] = None
        self.ctx_bar: Optional[LiveProgressBar] = None
        self.tools_list: Optional[Vertical] = None
        self.header_display: Optional[Static] = None
        self.header_row: Optional[Horizontal] = None
        self.auto_flag: Optional[Static] = None
        # Веб-зеркало (core/web_mirror): тумблер в шапке, сервер только чтение.
        self.web_btn: Optional[Static] = None
        self.mirror = None
        # SessionManager для чтения/записи ReasoningEffort (ставит интеграция).
        self.sm = None
        self.diag: Optional[Collapsible] = None
        self.diag_list: Optional[Vertical] = None
        self.diag_scroll: Optional[VerticalScroll] = None
        self.diag_entries: List[dict] = []
        self._diag_widgets: dict = {}
        self._diag_id_to_key: dict = {}
        self._diag_last_refresh = 0.0
        self.model_name = ""
        self._banner_static = None
        self._banner_timer = None
        self._logo_width_used = None
        self._logo_busy = False
        self._logo_pending = None
        self._logo_token = 0
        self.dangerous_mode = False
        self.is_proofreader = False
        self.current_prompt = ""
        self.stats_data = {
            "status": "Готов к работе", "elapsed": 0.0, "no_chunks": 0.0,
            "ttft": "...", "thinking_tokens": 0, "response_tokens": 0,
            "stream_tool_tokens": 0, "final_tool_tokens": 0, "tps": 0.0,
            "vram": "...", "session_ctx": 0, "session_ctx_max": 8192,
            "last_req_ctx": 0, "last_req_ctx_max": 8192,
            "server": "ollama", "retries": 0, "retry_wait": 0.0,
        }
        self.active_tools: List[dict] = []
        self._tools_expanded: set = set()  # ключи раскрытых узлов Tools Activity
        self._tool_id_to_key: dict = {}
        self._tool_widgets: dict = {}
        self._tools_placeholder: Optional[Static] = None
        self._start_time = time.time()
        self._last_chunk_time = 0.0
        self._visible_total = -1
        self._visible_at = 0.0
        # Живые метрики текущего потока: когда начался поток, когда пришёл
        # первый фрагмент и когда сменилась фаза (для таймеров на панели).
        self._stream_started_at = 0.0
        self._first_token_at: Optional[float] = None
        # Активное время потока (сумма интервалов между данными, без пауз):
        # скорость считается по нему, чтобы простой не занижал среднюю.
        self._stream_active_time = 0.0
        self._prev_chunk_at: Optional[float] = None
        self._stream_ui_last = 0.0
        self._stats_lines = -1
        self._render_target = None
        self._history_all: list = []
        self._history_from = 0
        self._load_older_button = None
        self._loading_older = False
        self._loading_widget = None
        self._phase_status = ""
        self._phase_started_at = time.time()
        self._stream_content = ""
        self._stream_thinking = ""
        self._last_tool_content = ""
        self.is_streaming = False
        self._stop_requested = False
        self._stop_logged = False
        self._stop_dialog_open = False
        # Ожидание повтора после сбоя связи: агент сам переждёт (анти-флуд),
        # но человек может ускорить повтор кликом по кнопке или Ctrl+R.
        self._force_retry = False
        self._retry_pending = False
        self._retry_deadline = 0.0
        self._retry_shown_sec = None
        self._user_scrolled_away = False
        self._last_scroll_y: Optional[float] = None
        self._queued_inputs: List[str] = []
        self.input_widget: Optional[Composer] = None
        self._prompt_history: List[str] = []
        self._history_idx = 0
        self._confirmation_event: Optional[threading.Event] = None
        self._confirmation_started_at = 0.0
        self._confirmation_result: bool = False
        self._confirmation_kind: str = "confirm"
        # Запрос API-ключа (ApiKeyScreen): событие + результат для рабочего потока.
        self._api_key_event: Optional[threading.Event] = None
        self._api_key_result = None
        self.require_api_key = False
        self.key_url_hint = ""
        # Автосогласие на опасные действия до конца сессии (галочка в окне
        # подтверждения dangerous mode).
        self.dangerous_auto_confirm = False
        # Пользователь отказался переключаться в dangerous mode — больше не
        # спрашиваем в этой сессии, агент должен искать другие пути.
        self.dangerous_switch_denied = False
        # Встроенное подтверждение опасного действия (не модалка).
        self.inline_confirm_container: Optional[Vertical] = None
        self.inline_confirm_widget = None
        self._stats_dirty = True
        self._tools_dirty = True
        self._footer_dirty = True
        self._last_open_spoiler: Optional[Collapsible] = None
        # Свёрнутые окна терминала: session_id -> окно «висит» на панели.
        self.minimized_shells: set = set()
        self.shells_display: Optional[VerticalScroll] = None
        self._shells_sig: Optional[str] = None
        self._shell_widgets: dict = {}       # session_id -> Horizontal-строка в панели
        self._shells_title_widget = None
        self._shells_active_widget = None
        # Встроенная (inline) панель терминала над чатом — режим по умолчанию.
        # Виджет создаётся один раз и переиспользуется; «свёрнут» — скрыт
        # (контейнер без класса active), а не удалён из DOM.
        self.inline_shell_container: Optional[Vertical] = None
        self.inline_shell_widget = None
        self.inline_shell_active = False

    def _spoiler_title(self, label: str, text: str) -> str:
        ts = datetime.now().strftime("%H:%M:%S")
        max_preview = SPOILER_PREVIEW
        try:
            # Ограничиваем превью по ширине чата, чтобы заголовок не переносился.
            chat_width = self.chat.size.width if self.chat else 0
            if chat_width:
                max_preview = max(20, chat_width - len(label) - len(ts) - 14)
        except Exception:
            pass
        preview = text[:max_preview].replace("\n", " ")
        if len(text) > max_preview:
            preview += "..."
        # Заголовок Collapsible парсится как Rich-markup, поэтому экранируем
        # '[' — иначе JSON-массив в аргументах (edits:[{...]) роняет рендер
        # истории с MarkupError.
        return f"{self._rich_escape(label)}: {self._rich_escape(preview)}  {ts}"

    def _mount_spoiler(self, title: str, *content_widgets, collapsed: bool = False,
                       before=None, target=None):
        if self._last_open_spoiler:
            try:
                self._last_open_spoiler.collapsed = True
            except Exception:
                pass
        c = Collapsible(*content_widgets, title=title, collapsed=collapsed, collapsed_symbol="", expanded_symbol="")
        self._last_open_spoiler = c
        dst = target if target is not None else (self._render_target or self.chat)
        if before is not None:
            try:
                dst.mount(c, before=before)
            except Exception:
                dst.mount(c)
        else:
            dst.mount(c)
        if dst is self.chat:
            self._auto_scroll_chat(animate=False)
            self._keep_focus()

    def _keep_focus(self) -> None:
        try:
            # Не отбираем фокус у встроенного терминала: пользователь может
            # печатать в него, пока модель стримит ответ в чат ниже.
            if self.inline_shell_active and self.inline_shell_widget is not None:
                node = self.focused
                while node is not None:
                    if node is self.inline_shell_widget:
                        return
                    node = getattr(node, "parent", None)
            self.set_focus(self.query_one("#input", Composer))
        except Exception:
            pass

    def _is_at_bottom(self) -> bool:
        try:
            return self.chat.scroll_y >= (self.chat.max_scroll_y - SCROLL_BOTTOM_EPS)
        except Exception:
            return True

    def _event_inside_chat(self, event) -> bool:
        node = getattr(event, "target", None)
        while node is not None:
            if node is self.chat:
                return True
            node = getattr(node, "parent", None)
        return False

    def on_mouse_scroll(self, event) -> None:
        """Любое колесо мыши над чатом — отключаем прилипание к низу."""
        if self._event_inside_chat(event):
            self._user_scrolled_away = True

    def _auto_scroll_chat(self, animate: bool = False) -> None:
        # Если пользователь листает сам — никогда не трогаем прокрутку.
        if self._user_scrolled_away:
            return
        if self._is_at_bottom():
            self.chat.scroll_end(animate=animate)

    def _add_static(self, content, markup=True, target=None):
        # Единая точка вставки в чат: нормализуем ширину для строк, чтобы
        # вариационные селекторы/ZWJ/табы не сдвигали границы панелей.
        if isinstance(content, str):
            content = normalize_cells(content)
            if markup:
                content = botinok_themes.adapt_markup(content)
        s = Static(content, markup=markup)
        dst = target if target is not None else (self._render_target or self.chat)
        dst.mount(s)
        if dst is self.chat:
            self._keep_focus()
        return s

    @staticmethod
    def _widget_plain_text(widget) -> str:
        """Плоский текст одного виджета чата (Static/Markdown/Collapsible)."""
        try:
            if isinstance(widget, Markdown):
                return str(getattr(widget, "source", "") or "")
            if isinstance(widget, Collapsible):
                return str(getattr(widget, "title", "") or "")
            visual = getattr(widget, "visual", None)
            if visual is not None and hasattr(visual, "plain"):
                return visual.plain
            content = getattr(widget, "content", None)
            if isinstance(content, Text):
                return content.plain
            if isinstance(content, str):
                return Text.from_markup(content).plain
            renderable = getattr(widget, "renderable", None)
            if isinstance(renderable, Text):
                return renderable.plain
            if isinstance(renderable, str):
                return Text.from_markup(renderable).plain
            if renderable is not None:
                return str(renderable)
        except Exception:
            pass
        return ""

    # В пейджер идёт только чистый диалог: вопросы, мысли и ответы.
    _PAGER_KEEP_PREFIXES = ("User:", "Assistant:", "💭")

    def _chat_text(self) -> str:
        """Плоский текст чата для пейджера — только диалог (без мыслей модели,
        инструментов и служебных строк)."""
        parts: List[str] = []
        loading = getattr(self, "_loading_widget", None)
        stream = getattr(self, "stream_static", None)
        try:
            children = list(self.chat.children)
        except Exception:
            children = []
        for widget in children:
            if widget is loading or widget is stream:
                continue
            if isinstance(widget, Markdown):
                text = str(getattr(widget, "source", "") or "")
            elif isinstance(widget, Static):
                text = self._widget_plain_text(widget)
                if not text.strip().startswith(self._PAGER_KEEP_PREFIXES):
                    continue
            else:
                # Collapsible (Thinking/инструменты), кнопки, тулбары — мимо.
                continue
            text = text.rstrip()
            if text.strip():
                parts.append(text)
        return "\n\n".join(parts) if parts else "(чат пуст)"

    @staticmethod
    def _format_ts(raw) -> str:
        """ISO-таймстамп записи → локальное «дд.мм чч:мм:сс» для пейджера."""
        if not raw:
            return ""
        try:
            dt = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
            try:
                dt = dt.astimezone()
            except Exception:
                pass
            return dt.strftime("%d.%m.%y %H:%M:%S")
        except Exception:
            return str(raw)[:19]

    def _chat_ansi(self) -> str:
        """Диалог для пейджера в ANSI: ответы — настоящим Markdown (таблицы, код,
        жирный). Источник — ПОЛНАЯ история сессии (не только смонтированные
        виджеты, история рендерится лениво). Для `less -R`."""
        width = max(40, getattr(getattr(self, "size", None), "width", 80) or 80)
        buffer = io.StringIO()
        console = RichConsole(file=buffer, force_terminal=True, color_system="truecolor",
                              width=width, highlight=False, soft_wrap=False, theme=_PAGER_THEME)
        if self.session_path:
            try:
                from core.session_manager import SessionManager
                entries = SessionManager().load_history_entries(self.session_path) or []
            except Exception:
                entries = []
            if entries:
                emitted = False
                hist_has_image = False
                for entry in entries:
                    role = entry.get("role")
                    content = entry.get("content")
                    if not content:
                        continue
                    content = str(content)
                    if role == "user":
                        content = self._mask_image_tokens(content)
                    if role not in ("user", "assistant"):
                        continue  # tool/system и прочее — пропускаем.
                    if emitted:
                        console.print()
                    ts = self._format_ts(entry.get("timestamp"))
                    if ts:
                        console.print(Text(f"── {ts} ──", style="dim"))
                    if role == "user":
                        if content.lstrip().startswith("(во время работы)"):
                            shown = content.replace("(во время работы)", "", 1).strip()
                            console.print(Text("💭 " + shown))
                        else:
                            console.print(Text("User: " + content))
                    else:
                        # Ответ: текст — Markdown, маркеры изображений — chafa-рендер.
                        seeded = False
                        for seg in self._image_segments(content):
                            if seg["type"] == "text":
                                txt = seg["text"]
                                if not txt.strip():
                                    continue
                                try:
                                    console.print(RichMarkdown(txt, code_theme=_PAGER_CODE_THEME))
                                except Exception:
                                    console.print(Text(txt))
                                seeded = True
                            else:
                                ansi = self._pager_image_ansi(seg["id"], width)
                                if ansi:
                                    console.print(Text.from_ansi(ansi))
                                    hist_has_image = True
                                    seeded = True
                                else:
                                    console.print(Text(f"🖼 [изображение: {seg['id']}]"))
                                    seeded = True
                        if not seeded:
                            pass
                    emitted = True
                out = buffer.getvalue()
                if not hist_has_image:
                    out = strip_ansi_backgrounds(out)
                return out or "(чат пуст)\n"
        # Фолбэк: то, что смонтировано в чате сейчас (новая/эфемерная сессия).
        loading = getattr(self, "_loading_widget", None)
        stream = getattr(self, "stream_static", None)
        try:
            children = list(self.chat.children)
        except Exception:
            children = []
        emitted = False
        had_image = False
        for widget in children:
            if widget is loading or widget is stream:
                continue
            if isinstance(widget, Markdown):
                source = str(getattr(widget, "source", "") or "").strip()
                if not source:
                    continue
                if emitted:
                    console.print()
                try:
                    console.print(RichMarkdown(source, code_theme=_PAGER_CODE_THEME))
                except Exception:
                    console.print(Text(source))
                emitted = True
            elif isinstance(widget, ImageBlock):
                # В пейджере картинку отдаём настоящим chafa-рендером.
                try:
                    from core.image_render import render_image_ansi
                    ansi = render_image_ansi(widget.source, max(20, width - 2))
                except Exception:
                    ansi = None
                if not ansi:
                    continue
                if emitted:
                    console.print()
                try:
                    console.print(Text.from_ansi(ansi))
                except Exception:
                    console.print(Text(self._widget_plain_text(widget)))
                emitted = True
                had_image = True
            elif isinstance(widget, Static):
                text = self._widget_plain_text(widget).rstrip()
                if not text.strip().startswith(self._PAGER_KEEP_PREFIXES):
                    continue
                if emitted:
                    console.print()
                console.print(Text(text))
                emitted = True
        out = buffer.getvalue()
        # У картинок chafa цвет задаётся ФОНОМ: вырезание фонов их испортит.
        if not had_image:
            out = strip_ansi_backgrounds(out)
        return out or "(чат пуст)\n"

    @staticmethod
    def _image_segments(content: str) -> list:
        try:
            from core import image_refs
            return image_refs.split_segments(content)
        except Exception:
            return [{"type": "text", "text": content}]

    def _pager_image_ansi(self, image_id: str, width: int):
        """chafa-рендер картинки для пейджера (по идентификатору из текста)."""
        try:
            from core import image_refs
            from core.image_render import render_image_ansi
            path = image_refs.resolve(image_id, self.session_path)
            if not path:
                return None
            return render_image_ansi(path, max(20, int(width) - 2))
        except Exception:
            return None

    def _pager_footer(self, content: str) -> str:
        """Итоговая строка пейджера: путь сессии, размер, краткая статистика."""
        plain = re.sub(r"\x1b\[[0-9;]*m", "", content)
        lines = plain.count("\n") + 1
        chars = len(plain)
        parts = ["── конец истории · Enter — вернуться ──"]
        meta: List[str] = []
        if self.model_name:
            meta.append(f"Модель: {self.model_name}")
        if self.session_path:
            meta.append(f"Сессия: {self.session_path}")
            try:
                ctx = os.path.join(self.session_path, "context.json")
                if os.path.isfile(ctx):
                    meta.append(f"context.json: {self._tok_from_kb(max(1, os.path.getsize(ctx) // 1024))}")
            except Exception:
                pass
        meta.append(f"Диалог: {lines} строк · {chars} символов")
        if meta:
            parts.append(" · ".join(meta))
        return "\n".join(parts)

    def action_open_chat_in_pager(self) -> None:
        """F6: вывести чат в обычный скроллбек терминала (выделение и копирование
        мышью как в нормальной терминальной сессии — на всю длину)."""
        content = self._chat_ansi()
        header = "── История диалога ──\n\n"
        footer = "\n" + self._pager_footer(content) + "\n"
        try:
            with self.suspend():
                try:
                    sys.stdout.write(header)
                    sys.stdout.write(content)
                    if not content.endswith("\n"):
                        sys.stdout.write("\n")
                    sys.stdout.write(footer)
                    sys.stdout.flush()
                except Exception:
                    pass
                try:
                    input()
                except (EOFError, KeyboardInterrupt):
                    pass
        except Exception:
            pass
        finally:
            try:
                self.set_focus(self.query_one("#input", Composer))
            except Exception:
                pass
            try:
                self.refresh()
            except Exception:
                pass

    def compose(self) -> ComposeResult:
        self.header_row = Horizontal(id="header_row")
        self.header_display = Static("", id="header")
        try:
            self.header_display.tooltip = "Рассуждение: клик — быстрая смена режима (тип — у модели)"
        except Exception:
            pass
        self.auto_flag = Static("АВТОСОГЛАСИЕ: ВКЛ ✕", id="auto_flag")
        # Одна иконка в левом верхнем углу: показывает СЛЕДУЮЩУЮ тему цикла,
        # клик — применить её.
        self.theme_btn = self.make_theme_btn()
        # Состояние показывается текстом (emoji терминал не красит):
        # выкл — серое «🌐 веб», вкл — зелёное «🌐 веб: <ссылка> · N».
        self.web_btn = Static("🌐 веб", id="web_btn")
        try:
            self.web_btn.tooltip = "Веб-зеркало: клик — включить/выключить сервер только чтение на localhost"
        except Exception:
            pass
        self.chat_pager_btn = Button(">_", id="chat_pager_btn")
        try:
            self.chat_pager_btn.tooltip = "Открыть чат в терминале (F6)"
        except Exception:
            pass
        # Кнопка ускорения повтора — видна только во время ожидания сервера.
        self.retry_btn = Static("", id="retry_btn")
        try:
            self.retry_btn.tooltip = "Связь нестабильна: клик — повторить сейчас"
        except Exception:
            pass
        with self.header_row:
            yield self.theme_btn
            yield self.web_btn
            yield self.header_display
            yield self.retry_btn
            yield self.auto_flag
        with Horizontal(id="main"):
            self.content_container = Vertical(id="content")
            with self.content_container:
                self.diag_list = Vertical(id="diag_list")
                self.diag_scroll = VerticalScroll(self.diag_list, id="diag_scroll")
                self.diag = Collapsible(self.diag_scroll, title="📝 Запрос:", collapsed=True, id="diag")
                yield self.diag
                # Встроенное подтверждение опасного действия (не модалка —
                # чтобы не накрывать правые панели).
                self.inline_confirm_container = Vertical(id="inline_confirm")
                yield self.inline_confirm_container
                # Встроенный терминал: занимает верхнюю часть колонки вывода,
                # чат со стримом модели остаётся под ним.
                self.inline_shell_container = Vertical(id="inline_shell")
                yield self.inline_shell_container
                # Чат; кнопка пейджера — в правом верхнем углу ВНУТРИ рамки чата.
                self.chat = ChatScroll(id="chat")
                with self.chat:
                    with Horizontal(id="chat_toolbar"):
                        yield self.chat_pager_btn
            with Vertical(id="right"):
                with Vertical(id="stats"):
                    self.stats_rows = Static("", id="stats_rows")
                    yield self.stats_rows
                    self.ctx_bar = LiveProgressBar(total=100, show_eta=False, id="ctx_bar")
                    yield self.ctx_bar
                with Vertical(id="tools"):
                    self.tools_list = Vertical(id="tools_list")
                    yield self.tools_list
                # Терминалы — ВНИЗУ колонки: растут вниз, сжимая инструменты,
                # а не панель метрик.
                self.shells_display = VerticalScroll(id="shells")
                yield self.shells_display
        self.thought_queue = Vertical(id="thought_queue")
        yield self.thought_queue
        # Список slash-команд (автокомплит по «/») — сразу над полем ввода.
        self.slash_popup = Vertical(OptionList(id="slash_options"), id="slash_popup")
        yield self.slash_popup
        self.input_widget = Composer(
            id="input",
            placeholder="Введите ваш вопрос (Enter — отправить, Alt+Enter — новая строка, "
                        "вставка — Shift+Insert / средняя кнопка)...",
        )
        yield self.input_widget

    def on_mount(self) -> None:
        # Перехват трафика модели включаем до первых запросов (в т.ч. до
        # фоновой проверки памяти, которая стартует ниже).
        try:
            net_meter.install()
        except Exception:
            pass
        self.load_history()
        # Заголовки панелей и колонки таблицы инструментов — нативные средства Textual.
        try:
            self.query_one("#stats").border_title = "Производительность"
            self.query_one("#tools").border_title = "Инструменты"
        except Exception:
            pass
        try:
            self.set_focus(self.query_one("#input", Composer))
        except Exception:
            pass
        if hasattr(self, '_vram_prep_fn') and self._vram_prep_fn:
            t = threading.Thread(target=self._vram_prep_fn, daemon=True)
            t.start()
        self.set_interval(0.1, self._tick_stats)
        self._stats_dirty = True
        self._tools_dirty = True
        self._footer_dirty = True
        self.update_stats_display()
        self._disable_mouse_motion()
        # Стартовый промпт из CLI (--prompt / позиционный аргумент): отправляем
        # автоматически, когда приложение готово.
        if self.initial_prompt:
            self.call_after_refresh(self._submit_initial_prompt)
        # Первый запуск без ключа: сразу предлагаем ввести его (ссылка на выдачу).
        if getattr(self, 'require_api_key', False):
            def _ask_key_on_start():
                self.show_api_key_prompt(
                    self.stats_data.get("server", ""),
                    getattr(self, 'key_url_hint', ''),
                    "Ключ ещё не настроен.")
            self.call_after_refresh(_ask_key_on_start)

    def _disable_mouse_motion(self) -> None:
        """Мышь нужна прежде всего для ПРОКРУТКИ чата — её не трогаем.

        Но Textual включает `?1003h` (любое движение мыши) и терминал шлёт
        MouseMove на каждый пиксель. Каждое такое событие Textual гоняет через
        `get_style_at` → рендер контента виджета под курсором → на большой
        chafa-картинке это лавина событий и залипание UI при maximize.
        Переключаемся на `?1002h` (кнопки + колесо): прокрутка и клики работают,
        «чистое движение» больше не приходит.
        """
        if os.environ.get("BOTINOK_MOUSE_MOTION", "0") == "1":
            return
        driver = getattr(self, "_driver", None)
        if driver is None:
            return
        try:
            if getattr(driver, "_botinok_motion_off", False):
                return
            original = driver.write

            def write(data, _original=original):
                return _original(filter_mouse_motion(data))

            driver.write = write
            driver._botinok_motion_off = True
            # Если 1003 уже включён (на старте) — сразу гасим движение.
            try:
                original("\x1b[?1003l\x1b[?1002h")
                driver.flush()
            except Exception:
                pass
        except Exception:
            pass

    def on_resize(self, event) -> None:
        # Пересчитать обрезку заголовка Prompt при изменении размеров окна.
        self._footer_dirty = True
        self.update_stats_display()
        # Логотип баннера — перерисовать под новую ширину (с дебаунсом: chafa
        # не должен запускаться на каждый тик перетаскивания окна).
        try:
            if getattr(self, "_banner_timer", None) is not None:
                self._banner_timer.stop()
            self._banner_timer = self.set_timer(0.25, self._rescale_banner)
        except Exception:
            pass

    def _submit_initial_prompt(self) -> None:
        prompt = (self.initial_prompt or "").strip()
        self.initial_prompt = ""
        if not prompt or not self.on_submit:
            return
        self.current_prompt = prompt
        self._footer_dirty = True
        self._submit_text(prompt)

    def set_model_info(self, model: str, dangerous: bool = False, proofreader: bool = False,
                       server: Optional[str] = None, ctx: Optional[int] = None):
        self.model_name = model
        if server:
            self.stats_data["server"] = server
        if ctx:
            self.stats_data["session_ctx_max"] = ctx
        self.dangerous_mode = dangerous
        if dangerous:
            # Режим включён вручную — отказ от переключения больше не актуален.
            self.dangerous_switch_denied = False
        else:
            # Выключение dangerous mode сбрасывает автосогласие сессии.
            self.dangerous_auto_confirm = False
        self.is_proofreader = proofreader
        self._stats_dirty = True
        self._tools_dirty = True
        self._footer_dirty = True
        self.update_stats_display()

    def report_chunk(self) -> None:
        now = time.time()
        # Копим ТОЛЬКО активное время: пауза (долгий разрыв между данными)
        # в знаменатель скорости не попадает и не занижает среднюю.
        if self._prev_chunk_at is not None:
            gap = now - self._prev_chunk_at
            if 0 < gap <= 1.0:
                self._stream_active_time += gap
        self._prev_chunk_at = now
        self._last_chunk_time = now

    _IDLE_STATUSES = ("Готов к работе", "Ready", "Ответ готов", "Done", "",
                      "Ошибка связи", "Ошибка сервера", "Обрыв потока")

    def _task_active(self) -> bool:
        """Идёт ли работа прямо сейчас (для живого таймера и детектора зависаний)."""
        try:
            if self.is_streaming:
                return True
            if any(t.get("status") == "running" and not t.get("job")
                   for t in self.active_tools):
                return True
            return self.stats_data.get("status", "") not in self._IDLE_STATUSES
        except Exception:
            return False

    @staticmethod
    def _ru_status(status: str, printing: bool = False) -> str:
        """Технический статус → понятная русская фраза для пользователя."""
        s = (status or "").strip()
        table = {
            "Ready": "Готов к работе",
            "Готов к работе": "Готов к работе",
            "Generating...": "Модель печатает ответ…" if printing else "Модель думает…",
            "Waiting for tool call...": "Жду ответа модели…",
            "Calling Tools...": "Выполняю команды…",
            "Processing tool calls...": "Обрабатываю вызовы…",
            "Resuming generation...": "Продолжаю генерацию…",
            "Checking Memory...": "Проверяю память…",
            "Unloading Models...": "Освобождаю память…",
            "Forced VRAM Cleanup...": "Чищу видеопамять…",
            "Connecting...": "Подключаюсь к модели…",
            "Tool-mode parsing...": "Разбираю вызов инструмента…",
            "Streaming Tool JSON...": "Готовлю команду…",
            "Done": "Ответ готов",
            "Chat-only mode (no tools)": "Режим без инструментов",
            "Connection Error": "Нет связи с сервером",
            "Ollama Error": "Ошибка сервера",
            "Stream Error": "Обрыв потока",
            "Proofreader is thinking...": "Корректор проверяет…",
        }
        return table.get(s, s)

    _TOOL_STATUS_RU = {
        "running": "выполняется",
        "completed": "готово",
        "aborted": "прервано",
        "error": "ошибка",
    }

    @classmethod
    def _tool_status_ru(cls, status: str) -> str:
        """Статус инструмента по-русски для показа в карточке."""
        s = (status or "").strip()
        return cls._TOOL_STATUS_RU.get(s, s)

    @staticmethod
    def _fmt_secs(secs) -> str:
        secs = int(max(0, secs or 0))
        if secs < 60:
            return f"{secs} с"
        if secs < 3600:
            return f"{secs // 60} мин {secs % 60:02d} с"
        return f"{secs // 3600} ч {(secs % 3600) // 60:02d} мин"

    def _tick_stats(self) -> None:
        now = time.time()
        # Кнопка ускорения повтора: показываем обратный отсчёт, пока ждём сервер.
        try:
            if self._retry_pending:
                left = max(0, int(self._retry_deadline - now + 0.999))
                if left != self._retry_shown_sec:
                    self._retry_shown_sec = left
                    self.retry_btn.update(
                        f"⏳ повтор через {left} с — клик, чтобы сейчас")
                    self.retry_btn.styles.display = "block"
            elif self._retry_shown_sec is not None:
                self._retry_shown_sec = None
                self.retry_btn.styles.display = "none"
        except Exception:
            pass
        # Диалог остановки больше не нужен, если ход уже завершился сам.
        if self._stop_dialog_open and not self.turn_in_progress():
            self._dismiss_stop_dialog()
        # Раз в 30 секунд обновляем относительное время у вопросов в Diagnostic Log.
        if now - self._diag_last_refresh > 30:
            self._footer_dirty = True
        # Панель «живёт» только пока задача не завершена: иначе в простое мы бы
        # перерисовывали её 10 раз в секунду впустую и грели CPU (шум вентилятора).
        # Метрики «живут» 10 раз в секунду, пока ход активен (стрим, инструменты,
        # переждание сервера). В покое метрикам нечего менять — не гоняем полную
        # пересборку Textual впустую (это и грело CPU). Раньше поведение было
        # именно таким: dirty выставлялся только при активном статусе.
        waiting_human = (self._confirmation_event is not None
                         and not self._confirmation_event.is_set())
        metrics_active = (self._task_active() or waiting_human
                          or bool(self.stats_data.get("retries", 0))
                          or bool(self.stats_data.get("retry_wait", 0)))
        if metrics_active:
            self._stats_dirty = True
        status = self.stats_data.get("status", "")
        if status != self._phase_status:
            self._phase_status = status
            self._phase_started_at = now
        if self._last_chunk_time > 0:
            self.stats_data["no_chunks"] = now - self._last_chunk_time
        # Длительность хода растёт, пока задача активна (стрим, инструменты,
        # фазы подключения/памяти). В покое таймер стоит на месте.
        if self._task_active():
            self.stats_data["elapsed"] = now - self._start_time
        if self.chat:
            # Отслеживаем изменение позиции: если scroll_y уменьшился — это
            # намеренный скролл вверх (колесо/клавиши), сразу отключаем прилипание.
            cur_y = self.chat.scroll_y or 0
            if self._last_scroll_y is not None and cur_y < self._last_scroll_y - 0.5:
                self._user_scrolled_away = True
            self._last_scroll_y = cur_y
            # Догружаем более раннюю историю, когда пользователь домотал вверх.
            if (cur_y <= 1.0 and self._history_from > 0 and not self._loading_older
                    and self._user_scrolled_away):
                self._load_older_history()

            if self._user_scrolled_away:
                # Пользователь листает сам: не прилипаем, пока он явно не
                # докрутит до самого низа (тогда прилипание вернётся).
                if self._is_at_bottom():
                    self._user_scrolled_away = False
            else:
                if metrics_active:
                    # scroll_end — не бесплатная операция (прокрутка большого
                    # документа), зовём только когда контент реально вырос,
                    # а не каждые 100 мс впустую.
                    try:
                        vh = self.chat.virtual_size.height
                    except Exception:
                        vh = -1
                    if vh != getattr(self, "_autoscroll_vh", -1):
                        self._autoscroll_vh = vh
                        self.chat.scroll_end(animate=False)
        if self._stats_dirty or self._tools_dirty or self._footer_dirty:
            self.update_stats_display()
        # Фоновые веб-задачи живут между ходами: панель обновляется и в покое,
        # чтобы было видно «что уже закончено, что ещё идёт».
        self._sync_web_jobs()
        self._update_shells_panel()

    # ------------------------------------------------ встроенный терминал

    def _shell_sessions_minimized(self) -> list:
        """Живые PTY-сессии, окна которых свёрнуты (для панели на основном экране)."""
        try:
            from core.shell_session import ShellSessionRegistry
            reg = ShellSessionRegistry.instance()
        except Exception:
            return []
        sessions = []
        for sid in list(self.minimized_shells):
            s = reg.get(sid)
            if s is None:
                self.minimized_shells.discard(sid)
                continue
            sessions.append(s)
        return sessions

    @staticmethod
    def _shell_clock(ts: float, with_date: bool = False) -> str:
        fmt = "%d.%m %H:%M:%S" if with_date else "%H:%M:%S"
        try:
            return time.strftime(fmt, time.localtime(ts or 0))
        except Exception:
            return "--:--:--"

    @staticmethod
    def _shell_duration(secs: float) -> str:
        secs = int(secs or 0)
        if secs < 60:
            return f"{secs}s"
        if secs < 3600:
            return f"{secs // 60}m{secs % 60:02d}s"
        return f"{secs // 3600}h{(secs % 3600) // 60:02d}m"

    @classmethod
    def _shell_name(cls, s, prefix: str = "", limit: int = 200) -> str:
        state = "▶" if s.is_running() else "■"
        name = (getattr(s, "name", "") or "").replace("\n", " ").strip()
        if len(name) > limit:
            name = name[:limit - 1] + "…"
        return f"{prefix}{state} {name}"

    @classmethod
    def _shell_stamp(cls, s, with_date: bool = False) -> str:
        start = cls._shell_clock(getattr(s, "started_at", 0), with_date)
        try:
            secs = int(s.elapsed)
        except Exception:
            secs = 0
        return f"{start} · {cls._shell_duration(secs)}"

    @classmethod
    def _shell_row_label(cls, s, prefix: str = "") -> str:
        return f"{cls._shell_name(s, prefix)} · {cls._shell_stamp(s, with_date=True)}"

    def _active_shell_session(self):
        if not self.inline_shell_active:
            return None
        w = self.inline_shell_widget
        if w is None:
            return None
        s = getattr(w, "session", None)
        if s is None or not getattr(s, "session_id", ""):
            return None
        return s

    def _clear_shells_panel(self) -> None:
        for sid in list(self._shell_widgets):
            entry = self._shell_widgets.pop(sid)
            try:
                entry["row"].remove()
            except Exception:
                pass
        for attr in ("_shells_title_widget", "_shells_active_widget"):
            w = getattr(self, attr, None)
            if w is not None:
                try:
                    w.remove()
                except Exception:
                    pass
                setattr(self, attr, None)
        try:
            self.shells_display.remove_class("has-items")
        except Exception:
            pass

    def _update_shells_panel(self) -> None:
        """Обновить панель терминалов инкрементально.

        Верхняя строка — всегда активный (встроенный) терминал с тикающим
        счётчиком секунд; ниже — однострочные свёрнутые сессии с временем
        старта, длительностью и кнопкой закрытия. Полный rebuild конкурирует с
        асинхронной уборкой DOM, поэтому строки переиспользуются по session_id.
        """
        if self.shells_display is None:
            return
        active = self._active_shell_session()
        active_sid = getattr(active, "session_id", "")
        sessions = [s for s in self._shell_sessions_minimized()
                    if s.session_id != active_sid]
        sig_parts = [f"{s.session_id}:{s.is_running()}:{s.name}:{int(s.elapsed)}"
                     for s in sessions]
        if active is not None:
            sig_parts.append(
                f"active:{active_sid}:{active.is_running()}:{int(active.elapsed)}")
        sig = "|".join(sig_parts)
        if sig == self._shells_sig:
            return
        self._shells_sig = sig

        if active is None and not sessions:
            self._clear_shells_panel()
            return

        try:
            self.shells_display.add_class("has-items")
        except Exception:
            pass

        if self._shells_title_widget is None:
            self._shells_title_widget = Static(
                botinok_themes.adapt_markup("[bold cyan]Терминалы[/bold cyan]"), id="shells_title")
            try:
                self.shells_display.mount(self._shells_title_widget)
            except Exception:
                self._shells_title_widget = None

        if self._shells_active_widget is None:
            self._shells_active_widget = Static("", id="shells_active")
            try:
                self.shells_display.mount(self._shells_active_widget)
            except Exception:
                self._shells_active_widget = None
        if self._shells_active_widget is not None:
            try:
                if active is not None:
                    self._shells_active_widget.update(
                        "[bold]● активный[/bold] " + self._shell_row_label(active))
                else:
                    self._shells_active_widget.update("")
            except Exception:
                pass

        current = {s.session_id for s in sessions}
        for sid in list(self._shell_widgets):
            if sid not in current:
                entry = self._shell_widgets.pop(sid)
                try:
                    entry["row"].remove()
                except Exception:
                    pass

        for s in sessions:
            sid = s.session_id
            name = self._shell_name(s)
            stamp = self._shell_stamp(s)
            entry = self._shell_widgets.get(sid)
            if entry is None:
                restore = Button(name, id=f"shell_restore_{sid}",
                                 variant="primary", classes="restore")
                clock = Static(stamp, classes="stamp")
                kill = Button("✕", id=f"shell_kill_{sid}",
                              variant="error", classes="kill")
                row = Horizontal(restore, clock, kill)
                self._shell_widgets[sid] = {"row": row, "restore": restore, "clock": clock}
                try:
                    self.shells_display.mount(row)
                except Exception:
                    self._shell_widgets.pop(sid, None)
            else:
                try:
                    entry["restore"].label = name
                except Exception:
                    pass
                try:
                    entry["clock"].update(stamp)
                except Exception:
                    pass

    def _hide_inline_shell(self, session_id: str = "", minimize: bool = False) -> None:
        """Спрятать встроенную панель (виджет остаётся в DOM для переиспользования).

        Удалять виджет через remove() нельзя: уборка DOM асинхронна, и новый
        терминал, смонтированный до prune, оставлял «застрявшего» потомка —
        после этого следующий shell уже не открывался встроенно. Вместо
        удаления отписываемся от PTY и убираем класс active (контейнер display:none).

        minimize=True — дополнительно отправить сессию в панель свёрнутых.
        """
        w = self.inline_shell_widget
        if w is None:
            return
        wsid = getattr(getattr(w, "session", None), "session_id", "")
        if session_id and wsid != session_id:
            return
        try:
            w.detach()
        except Exception:
            pass
        self.inline_shell_active = False
        try:
            self.inline_shell_container.remove_class("active")
        except Exception:
            pass
        # Скрытый виджет остаётся в DOM и иначе удерживает фокус на своём Input —
        # клавиатура уходит в невидимый терминал. Возвращаем фокус в композер.
        try:
            w.query_one("#inline_shell_input", Input).blur()
        except Exception:
            pass
        self._keep_focus()
        if minimize and wsid:
            self.minimized_shells.add(wsid)
        self._shells_sig = None
        self._update_shells_panel()

    def minimize_shell_session(self, session) -> None:
        """Колбэк терминала: панель/окно свёрнуты, сессия остаётся живой."""
        sid = getattr(session, "session_id", "")
        if not sid:
            return
        self._hide_inline_shell(session_id=sid)
        self.minimized_shells.add(sid)
        self._shells_sig = None
        self._update_shells_panel()

    def forget_shell_session(self, session_id: str) -> None:
        """Колбэк терминала: панель/окно закрыты и сессия завершена."""
        self._hide_inline_shell(session_id=session_id)
        self.minimized_shells.discard(session_id)
        self._shells_sig = None
        self._update_shells_panel()

    def _minimize_open_shell_screens(self, except_session_id: str = "") -> None:
        """Свернуть все открытые окна терминала, кроме указанной сессии.

        Держим на экране только одно окно за раз: остальные уходят в панель,
        а не наслаиваются друг на друга (защита от RecursionError при рендере).
        """
        try:
            screens = list(self.screen_stack)
        except Exception:
            return
        for scr in screens:
            if type(scr).__name__ != "ShellScreen":
                continue
            sid = getattr(getattr(scr, "session", None), "session_id", "")
            if sid and sid == except_session_id:
                continue
            try:
                scr._minimize()
            except Exception:
                pass

    def embed_shell_session(self, session) -> None:
        """Показать терминал встроенным в окно вывода (над чатом) — режим по умолчанию.

        Предыдущая встроенная панель уходит в панель свёрнутых: одновременно
        встроен не более чем один терминал.
        """
        from core.shell_screen import ShellInline
        sid = getattr(session, "session_id", "")
        # Держим на виду не более одного терминала: открытые модалки с другими
        # сессиями свёртываем в панель.
        self._minimize_open_shell_screens(except_session_id=sid)
        if sid:
            self.minimized_shells.discard(sid)
        existing = self.inline_shell_widget
        if existing is not None:
            # Виджет создан один раз и переиспользуется: старая сессия уходит в
            # свёрнутые, новая занимает место без remove+mount.
            old = getattr(existing, "session", None)
            old_sid = getattr(old, "session_id", "")
            try:
                existing.set_session(session)
                self.inline_shell_active = True
                self.inline_shell_container.add_class("active")
                if old_sid and old_sid != sid:
                    self.minimized_shells.add(old_sid)
            except Exception:
                self.inline_shell_active = False
        else:
            try:
                widget = ShellInline(session)
                if self.inline_shell_container is not None:
                    self.inline_shell_container.mount(widget)
                    self.inline_shell_container.add_class("active")
                    self.inline_shell_widget = widget
                    self.inline_shell_active = True
                else:
                    self.inline_shell_widget = None
                    self.inline_shell_active = False
            except Exception:
                self.inline_shell_widget = None
                self.inline_shell_active = False
        self._shells_sig = None
        self._update_shells_panel()

    def open_shell_session(self, session) -> None:
        """Открыть терминал для сессии. По умолчанию — встроенная панель."""
        self.embed_shell_session(session)

    def expand_shell_session(self, session) -> None:
        """Развернуть терминал в модальное окно на весь экран."""
        from core.shell_screen import ShellScreen
        sid = getattr(session, "session_id", "")
        self._hide_inline_shell(session_id=sid)
        if sid:
            self.minimized_shells.discard(sid)
        self._shells_sig = None
        self._update_shells_panel()
        self._minimize_open_shell_screens(except_session_id=sid)
        self.push_screen(ShellScreen(session=session))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = getattr(event.button, "id", "") or ""
        if bid == "chat_pager_btn":
            event.stop()
            self.action_open_chat_in_pager()
            return
        if bid == "load_older":
            event.stop()
            self._load_older_history()
            return
        if bid.startswith("thought_del_"):
            event.stop()
            try:
                idx = int(bid.rsplit("_", 1)[1])
            except Exception:
                return
            self._remove_queued(idx)
            return
        if bid.startswith("shell_restore_"):
            event.stop()
            sid = bid[len("shell_restore_"):]
            try:
                from core.shell_session import ShellSessionRegistry
                session = ShellSessionRegistry.instance().get(sid)
            except Exception:
                session = None
            if session is None:
                self.minimized_shells.discard(sid)
                self._shells_sig = None
                self._update_shells_panel()
                return
            self.open_shell_session(session)
            return
        if bid.startswith("shell_kill_"):
            event.stop()
            sid = bid[len("shell_kill_"):]
            try:
                from core.shell_session import ShellSessionRegistry
                session = ShellSessionRegistry.instance().get(sid)
            except Exception:
                session = None
            if session is not None:
                try:
                    session.close()
                except Exception:
                    pass
            self.minimized_shells.discard(sid)
            self._shells_sig = None
            self._update_shells_panel()

    def _render_header_text(self) -> str:
        danger_tag = " | ОПАСНЫЙ РЕЖИМ: ВКЛ" if self.dangerous_mode else ""
        agent_type = "АГЕНТ-КОРРЕКТОР" if self.is_proofreader else "АГЕНТ БОТИНОК"
        vram = normalize_cells(self.stats_data.get("vram", "..."))
        ctx = self.stats_data.get("session_ctx_max", 8192)
        model = normalize_cells(self.model_name)
        # Тип рассуждения — сразу рядом с моделью; клик по чипу справа меняет.
        try:
            eff = (get_reasoning_effort(self.sm) if self.sm is not None else None) or "auto"
        except Exception:
            eff = "auto"
        # Видеопамять сообщает только Ollama; на OpenAI-совместимом сервере
        # строка «No models loaded» ложная — не показываем её в шапке.
        server_raw = str(self.stats_data.get("server", "") or "").strip().lower()
        is_ollama = server_raw in ("", "ollama") or server_raw.startswith("ollama")
        vram_part = f" | {vram}" if is_ollama and vram and vram != "..." else ""
        return f"{agent_type}{danger_tag} | Модель: {model} | 🧠 {eff} | Контекст: {ctx}{vram_part}"

    def _update_header(self) -> None:
        if not self.header_display:
            return
        text = self._render_header_text()
        # 10 Гц тик дёргает шапку и в те фазы, где она не меняется; update()
        # даже без layout перерисовывает виджет — обновляем только по делу.
        if text != getattr(self, "_header_text_last", None):
            self._header_text_last = text
            self.header_display.update(text, layout=False)
        # Цвет шапки — CSS-классы (см. CSS).
        try:
            row = self.header_row or self.header_display
            row.set_class(self.dangerous_mode, "dangerous")
            row.set_class(self.is_proofreader, "proofreader")
        except Exception:
            pass
        # Флаг автосогласия в шапке.
        try:
            if self.auto_flag is not None:
                show = self.dangerous_auto_confirm
                self.auto_flag.set_class(show, "on")
                self.auto_flag.update("АВТОСОГЛАСИЕ: ВКЛ ✕" if show else "", layout=False)
        except Exception:
            pass

    @staticmethod
    def _rel_time(ts: float) -> str:
        try:
            diff = max(0.0, time.time() - float(ts))
        except Exception:
            return ""
        if diff < 60:
            return f"{int(diff)} сек назад"
        if diff < 3600:
            return f"{int(diff / 60)} мин назад"
        if diff < 86400:
            return f"{int(diff / 3600)} ч назад"
        return f"{int(diff / 86400)} дн назад"

    @staticmethod
    def _diag_id(key: str) -> str:
        return "d_" + re.sub(r"[^0-9a-zA-Z_-]", "_", key)

    def _record_diag(self, text: str, ts: Optional[float] = None, kind: str = "prompt",
                     index: Optional[int] = None) -> None:
        text = normalize_cells(str(text)).strip()
        if not text:
            return
        if ts is None:
            ts = time.time()
        # Не плодим дубликаты при повторном рендере одного и того же запроса.
        if self.diag_entries:
            last = self.diag_entries[-1]
            if last["text"] == text and last.get("kind") == kind and abs(ts - last["ts"]) < 3:
                return
        key = f"{ts:.3f}:{len(self.diag_entries)}"
        # index — позиция записи в истории сессии (для будущего клика «перейти/
        # откатиться»); текст храним ПОЛНОСТЬЮ, обрезка только при отрисовке.
        self.diag_entries.append({"ts": ts, "text": text, "key": key,
                                  "kind": kind, "index": index})
        self._footer_dirty = True

    def _diag_row_parts(self, entry: dict):
        """(префикс, текст) строки панели запросов.

        Префикс — время и метка («📝 Запрос» / «💭 Мысль», разный цвет).
        Перенос длинного текста делает сам Textual во второй колонке, поэтому
        продолжение всегда выровнено под текстом и ничего не «уезжает».
        """
        text = str(entry["text"]).replace("\n", " ")
        try:
            head = datetime.fromtimestamp(entry["ts"]).strftime("%d.%m %H:%M")
        except Exception:
            head = "--.-- --:--"
        rel = self._rel_time(entry["ts"])
        is_thought = entry.get("kind") == "thought"
        label = "💭 Мысль: " if is_thought else "📝 Запрос: "
        color = "magenta" if is_thought else "cyan"
        prefix = self._mk(f"[dim]{head} · {rel}  [/dim][{color}]{label}[/{color}]")
        body = self._mk(f"[{color}]{self._rich_escape(text)}[/{color}]")
        return prefix, body

    def _update_diag(self) -> None:
        if self.diag is None:
            return
        # Заголовок «выпадающего окна» — последний запрос/мысль (обрезанный).
        if self.diag_entries:
            latest = self.diag_entries[-1]
            width = 0
            try:
                width = self.diag.size.width or 0
            except Exception:
                width = 0
            try:
                is_thought = latest.get("kind") == "thought"
                label = "💭 Мысль: " if is_thought else "📝 Запрос: "
                avail = (width - 2) if width else 60
                budget = max(8, avail - cell_width(label))
                latest_text = self._rich_escape(
                    cell_truncate(str(latest['text']).replace("\n", " "), budget))
                if is_thought:
                    self.diag.title = self._mk(f"[bold magenta]💭 Мысль:[/bold magenta] [dim]{latest_text}[/dim]")
                else:
                    self.diag.title = self._mk(f"[bold cyan]📝 Запрос:[/bold cyan] [dim]{latest_text}[/dim]")
            except Exception:
                pass
        else:
            try:
                self.diag.title = "📝 Запрос:"
            except Exception:
                pass
        # Строки в две колонки (префикс + текст), свежие СВЕРХУ.
        if self.diag_list is not None:
            for entry in self.diag_entries:
                key = entry["key"]
                prefix, body = self._diag_row_parts(entry)
                refs = self._diag_widgets.get(key)
                if refs is None:
                    cid = self._diag_id(key)
                    self._diag_id_to_key[cid] = key
                    p = Static(prefix, markup=True, classes="diag_prefix")
                    t = Static(body, markup=True, classes="diag_text")
                    row = Horizontal(p, t, classes="diag_row", id=cid)
                    self._diag_widgets[key] = (row, p, t)
                    try:
                        # Новые строки кладём наверх, чтобы свежая была первой.
                        self.diag_list.mount(row, before=0)
                    except Exception:
                        self._diag_widgets.pop(key, None)
                        self._diag_id_to_key.pop(cid, None)
                else:
                    try:
                        refs[1].update(prefix)
                        refs[2].update(body)
                    except Exception:
                        pass
        self._diag_last_refresh = time.time()

    def _update_stats_panel(self) -> None:
        if not self.stats_rows:
            return
        s = self.stats_data
        now = time.time()
        server = s.get("server", "ollama")
        full = (server != "openai")  # профиль Ollama (расширенный набор метрик)

        activity = ""
        if self._task_active():
            sp = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]
            activity = f" [bold magenta]{sp[int(now*5) % len(sp)]}[/bold magenta]"
        elif (s.get("status", "") or "").strip() in ("Ready", "Готов к работе",
                                                     "Done", "Ответ готов"):
            activity = " [bold green]✔[/bold green]"

        # Живые значения текущего потока: считаем по уже пришедшему тексту,
        # поэтому они растут прямо во время генерации, а не только в конце.
        thinking_len = len(getattr(self, "_stream_thinking", "") or "")
        response_len = len(getattr(self, "_stream_content", "") or "")
        tool_len = len(getattr(self, "_last_tool_content", "") or "")
        printing = response_len > 0

        # «Молчание» считаем с момента, когда видимые счётчики перестали расти:
        # если байты идут (думает/пишет/готовит команду) — это не зависание,
        # даже когда строки стрима не парсятся или воркер упирается в UI.
        visible_total = thinking_len + response_len + tool_len
        if visible_total != getattr(self, "_visible_total", -1):
            self._visible_total = visible_total
            self._visible_at = now
        activity_at = max(self._last_chunk_time,
                          getattr(self, "_visible_at", 0.0) or 0.0,
                          net_meter.last_recv_time())

        if self._first_token_at:
            first_val = f"{self._first_token_at - self._stream_started_at:.1f} с"
        elif self._task_active() and self._stream_started_at:
            first_val = f"Жду… ({self._fmt_secs(now - self._stream_started_at)})"
        else:
            first_val = "—"

        speed_val = 0.0
        if self._stream_active_time > 0:
            speed_val = (thinking_len + response_len + tool_len) / max(self._stream_active_time, 0.1)

        # Что именно ждём: данные модели, возврат инструмента или решение
        # человека. «Молчание модели» капает ТОЛЬКО когда ждём ответ модели;
        # во время работы инструмента и ожидания кнопки это не «зависание».
        running_tools = [t for t in self.active_tools
                         if t.get("status") == "running" and not t.get("job")]
        waiting_human = bool(self._confirmation_event is not None
                             and not self._confirmation_event.is_set())
        tool_hang = False
        tool_info = None
        if running_tools:
            t = max(running_tools, key=lambda x: now - x.get("start_time", now))
            tdur = now - t.get("start_time", now)
            if tdur >= 300:
                tcs, tword = "red", "слишком долго"
            elif tdur >= 60:
                tcs, tword = "yellow", "долго"
            else:
                tcs, tword = "green", "работает"
            tool_hang = tdur >= 300
            tool_info = (tcs, f"{normalize_cells(t.get('name', ''))}, "
                         f"{self._fmt_secs(tdur)} ({tword})")

        model_silence = 0.0
        retry_wait = s.get("retry_wait", 0) or 0
        retries = s.get("retries", 0) or 0
        waiting_server = bool(retries or retry_wait)
        if waiting_human:
            hdur = now - (self._confirmation_started_at or now)
            wait_label = "Ждём вас:"
            wait_value = f"[bold yellow]{self._fmt_secs(hdur)} — нужно ваше решение[/bold yellow]"
        elif running_tools:
            wait_label = "Модель молчит:"
            wait_value = "[dim]— (идёт инструмент)[/dim]"
        elif waiting_server:
            # Переждание сервера (сетевые повторы/504): это НЕ «молчание модели»
            # и не повод кричать «зависло».
            wait_label = "Ждём сервер:"
            wait_value = (f"[bold yellow]{self._fmt_secs(retry_wait)}"
                          f" — попытка {retries}[/bold yellow]")
        else:
            if self._task_active() and activity_at > 0:
                model_silence = now - activity_at
            elif self._task_active() and self._stream_started_at:
                model_silence = now - self._stream_started_at
            if model_silence >= 30:
                sil_cs, sil_word = "red", "долго молчит"
            elif model_silence >= 10:
                sil_cs, sil_word = "yellow", "подозрительно"
            else:
                sil_cs, sil_word = "green", "норма"
            wait_label = "Модель молчит:"
            wait_value = f"[{sil_cs}]{model_silence:.1f} с — {sil_word}[/{sil_cs}]"

        L = 23  # ширина колонки подписей: влезает самая длинная («Модель получила всего:»)
        def row(label: str, value: str) -> str:
            return f"[cyan]{label:<{L}}[/cyan]{value}"

        status_ru = self._ru_status(s.get("status", ""), printing=printing)
        server_raw = str(s.get("server", "") or "")
        # Токены с первого же среза: калибратор переводит счётчики по накопленной
        # медиане, а до накопления — по стартовым плотностям.
        try:
            from core import token_calibrator as _tc
            _dep = _tc.deploy_fingerprint(getattr(self, "model_name", ""), server_raw)
        except Exception:
            _tc = None
            _dep = ""

        def tok(chars: int, direction: str, fallback: str = "") -> int:
            if _tc is None or chars <= 0:
                return 0
            try:
                n_tok, status, _ = _tc.estimate(_dep, direction, "*", chars)
                if fallback and status == "prior":
                    alt, alt_status, _ = _tc.estimate(_dep, fallback, "*", chars)
                    if alt_status != "prior":
                        return alt
                return n_tok
            except Exception:
                return 0

        if server_raw in ("", "ollama"):
            server_text = "Ollama"
        elif server_raw == "openai":
            server_text = "OpenAI-совместимый сервер"
        else:
            server_text = server_raw  # реальный адрес из конфига (см. _server_label)
        t_think = tok(thinking_len, "reasoning", "completion")
        t_answer = tok(response_len, "answer", "completion")
        t_tool = tok(tool_len, "completion")
        lines = [
            row("Сервер:", normalize_cells(server_text)),
            row("Что сейчас:", f"[bold]{status_ru}[/bold]{activity}"),
            row("Всего прошло:", self._fmt_secs(s.get("elapsed", 0))),
            row("Этап:", self._fmt_secs(now - self._phase_started_at)),
            "",
            row("Размышляет:",
                f"[bold yellow]{self._fmt_tok_num(t_think)} ток[/bold yellow]"
                if thinking_len else "[bold yellow]0 ток[/bold yellow]"),
            row("Написал ответ:",
                f"[bold green]{self._fmt_tok_num(t_answer)} ток[/bold green]"
                if response_len else "[bold green]0 ток[/bold green]"),
        ]
        if full:
            lines.append(row("Готовит команду:",
                             f"[bold magenta]{self._fmt_tok_num(t_tool)} ток[/bold magenta]"
                             if tool_len else "[bold magenta]0 ток[/bold magenta]"))
        # Плотности калибратора: перевод байтов и символов в токены (живой
        # пересчёт сырого обмена и скорости).
        dens_p, dens_c = 0.30, 0.30
        if _tc is not None:
            try:
                dens_p, _ = _tc.density(_dep, "prompt", "*")
                dens_c, _ = _tc.density(_dep, "completion", "*")
            except Exception:
                pass
        spd_tok = speed_val * dens_c if speed_val > 0 else 0.0
        lines += [
            row("Скорость:", f"[bold green]{spd_tok:.1f} ток/с[/bold green]"
                if spd_tok else "[bold green]0 ток/с[/bold green]"),
            row("Первый ответ:", f"[bold yellow]{first_val}[/bold yellow]"),
            row(wait_label, wait_value),
        ]

        # Работающий инструмент: растущий счётчик времени (детектор зависаний).
        if tool_info is not None:
            lines.append(row("Инструмент:", f"[{tool_info[0]}]{tool_info[1]}[/{tool_info[0]}]"))
        lines.append("")

        # Видеопамять — только у Ollama; OpenAI её не сообщает, поэтому строку
        # не показываем, чтобы не вводить в заблуждение.
        if full:
            vram = normalize_cells(s.get("vram", "..."))
            if vram and vram not in ("No models loaded", "..."):
                lines.append(row("Видеопамять:", f"[bold yellow]{vram}[/bold yellow]"))
            else:
                lines.append(row("Видеопамять:", "[dim]нет данных[/dim]"))

        ctx_max = s.get("session_ctx_max", 8192)
        ctx_used = s.get("session_ctx", 0)
        ctx_pct = (ctx_used / ctx_max * 100) if ctx_max else 0
        cs = "green" if ctx_pct < 70 else "yellow" if ctx_pct < 90 else "red"
        # Запрос в полёте: отправлен, а usage ещё не пришёл (статусы шлются
        # вокруг отправки и сразу после done-чанка). Пока он жив, полоса
        # показывает занятость вместе с допечатываемым ответом (оценка
        # калибратором по видимому тексту), а объём запроса — оценка
        # собранного промпта: точные usage придут только в done-чанке.
        req_inflight = (self._task_active()
                        and str(s.get("status", "")) in self._RESET_SILENCE_STATUSES)
        ctx_proj = tok(visible_total, "completion") if req_inflight else 0
        lines.append(row("Диалог занял:", f"[{cs}]{ctx_used}/{ctx_max} ({ctx_pct:.1f}%)[/{cs}]"))
        if req_inflight:
            lines.append(row("Объём запроса:", self._fmt_tok(ctx_used)))
        else:
            lines.append(row("Объём запроса:", self._fmt_tok(s.get('last_req_ctx', 0))))
        comp_tokens = s.get("compressed_tokens", 0) or 0
        comp_trims = s.get("compress_trims", 0) or 0
        comp_resets = s.get("compress_resets", 0) or 0
        comp_manual = s.get("compress_manual", 0) or 0
        if comp_trims or comp_resets or comp_manual:
            lines.append(row("Память сжималась:", f"[bold cyan]{self._fmt_tok_num(comp_tokens)} токенов[/bold cyan]"))
            # Разбивка по способам — отдельной тёмной строкой, только ненулевые:
            # основная строка не должна переноситься и ломать сетку панели.
            ways = []
            if comp_trims:
                ways.append(f"поджал {comp_trims}")
            if comp_resets:
                ways.append(f"очистил {comp_resets}")
            if comp_manual:
                ways.append(f"по запросу агента {comp_manual}")
            lines.append(f"[dim]  {' · '.join(ways)}[/dim]")
        lines.append("")

        # Обмен с моделью: точные usage-токены (за запрос и за сессию).
        # Пока запрос в полёте, число живое: точное из прошлых usage плюс
        # оценка текущего (промпт уже отправлен — оценка по собранному
        # запросу; ответ допечатывается — оценка по видимому тексту).
        snap = net_meter.snapshot()

        def tokrow(base, live=0):
            if live > 0:
                return f"[bold cyan]{self._fmt_tok_num(base + live)} ток[/bold cyan]"
            return f"[bold cyan]{self._fmt_tok(base)}[/bold cyan]"

        prompt_live = ctx_used if req_inflight else 0
        lines.append(row("Модель получила:", tokrow(snap.get('ptok_turn'), prompt_live)))
        lines.append(row("Модель отдала:", tokrow(snap.get('ctok_turn'), ctx_proj)))
        lines.append(row("Модель получила всего:", tokrow(snap.get('ptok_total'), prompt_live)))
        lines.append(row("Модель отдала всего:", tokrow(snap.get('ctok_total'), ctx_proj)))
        # Сырой обмен с моделью: байты, которые реально летят прямо сейчас —
        # каждый чанк двигает числа. Скорость приёма — по ПРИНЯТЫМ ТОКЕНАМ
        # ответа (дельта живой оценки completion между тиками, EMA), а не по
        # байтам: SSE-конверты надувают байтовый рейт в разы.
        rx_now = snap.get('ctok_turn', 0) + ctx_proj
        _t_now = time.monotonic()
        _prev = getattr(self, "_rx_sample", None)
        rate_tok_s = getattr(self, "_rx_rate", 0.0)
        if req_inflight:
            if _prev is not None and _t_now > _prev[0]:
                inst = max(0.0, (rx_now - _prev[1]) / (_t_now - _prev[0]))
                rate_tok_s = 0.8 * rate_tok_s + 0.2 * inst
            self._rx_sample = (_t_now, rx_now)
        else:
            self._rx_sample = None
            rate_tok_s = 0.0
            self._rx_rate = 0.0
        self._rx_rate = rate_tok_s
        lines.append(row("АПИ отдано:", self._fmt_tok(int(snap['sent_turn'] * dens_p))))
        lines.append(row("АПИ принято:", self._fmt_tok(int(snap['recv_turn'] * dens_c))))
        lines.append(row("АПИ отдано всего:", self._fmt_tok(int(snap['sent_total'] * dens_p))))
        lines.append(row("АПИ принято всего:", self._fmt_tok(int(snap['recv_total'] * dens_c))))
        lines.append(row("Скорость приёма:", f"{int(rate_tok_s)} ток/с"))
        lines.append(row("Обращений:", f"{snap['req_turn']}   (всего {snap['req_total']})"))
        lines.append("")
        lines.append("[bold cyan]Заполнено памяти диалога:[/bold cyan]")

        if model_silence >= 30 or tool_hang:
            lines.append("[bold red]⚠ Похоже, зависло. Нажмите Esc, чтобы остановить "
                         "и продолжить с места.[/bold red]")

        # layout обновляем ТОЛЬКО когда меняется число строк (редко). Иначе
        # layout=False: не инвалидируем дерево и не «перерисовываем» чат на
        # каждом тике, но метрики обновляются 10 раз в секунду.
        text = "\n".join(lines)
        need_layout = (len(lines) != getattr(self, "_stats_lines", -1))
        self._stats_lines = len(lines)
        self.stats_rows.update(self._mk(text), layout=need_layout)
        if self.ctx_bar:
            try:
                # Полоса как прежде: тонкий ProgressBar с цветовыми классами.
                # Уровень живой: пока запрос в полёте, включает допечатываемый
                # ответ (оценка калибратором); цвета — по измеренному.
                pct_live = min(100.0, (ctx_used + ctx_proj) / ctx_max * 100) if ctx_max else 0.0
                self.ctx_bar.progress = pct_live
                self.ctx_bar.set_class(ctx_pct < 70, "low")
                self.ctx_bar.set_class(70 <= ctx_pct < 90, "mid")
                self.ctx_bar.set_class(ctx_pct >= 90, "high")
            except Exception:
                pass

    @staticmethod
    def _tool_key(t: dict) -> str:
        return f"{t.get('start_time', 0)}:{t.get('name', '')}"

    @staticmethod
    def _tool_id(key: str) -> str:
        return "tool_" + re.sub(r"[^0-9a-zA-Z_-]", "_", key)

    def _tool_details(self, t: dict) -> str:
        ss = "yellow" if t["status"] == "running" else "green" if t["status"] == "completed" else "red"
        sz = self._tok_from_kb(t["size_kb"]) if t.get("size_kb", 0) > 0 else "..."
        started = ""
        try:
            started = datetime.fromtimestamp(float(t.get("start_time", 0))).strftime("%H:%M:%S")
        except Exception:
            started = "--:--:--"
        lines = [
            f"[bold cyan]Инструмент:[/bold cyan] {normalize_cells(t.get('name', ''))}",
            f"[bold cyan]Время:[/bold cyan] {started}  [bold cyan]Статус:[/bold cyan] [{ss}]{self._tool_status_ru(t['status'])}[/{ss}]  [bold cyan]Размер:[/bold cyan] {sz}",
        ]
        detail = self._rich_escape(t.get("detail", ""))
        if detail:
            lines.append(f"[bold cyan]Прогресс:[/bold cyan] {detail}")
        query = self._rich_escape(t.get("query", ""))
        if query:
            lines += ["", "[bold cyan]Запрос:[/bold cyan]", query]
        result = self._rich_escape(t.get("result", ""))
        if result:
            lines += ["", "[bold cyan]Результат:[/bold cyan]", result]
        return botinok_themes.adapt_markup("\n".join(lines))

    def _tools_panel_width(self) -> int:
        """Внутренняя ширина панели инструментов (для прижатия к правому краю)."""
        for getter in ("content_size", "size"):
            try:
                w = int(getattr(self.tools_list, getter).width)
                if w > 0:
                    return w
            except Exception:
                pass
        try:
            return int(self.size.width)
        except Exception:
            return 0

    def _tools_signature(self) -> str:
        width = self._tools_panel_width()
        return f"w{width}|" + "|".join(
            f"{self._tool_key(t)}:{t['status']}:{round(t.get('size_kb', 0), 3)}:{len(t.get('result', ''))}:{t.get('detail', '')}"
            for t in self.active_tools
        )

    def _update_tools_panel(self) -> None:
        if not self.tools_list:
            return
        if not self.active_tools:
            if self._tools_placeholder is None:
                self._tools_placeholder = Static("[dim]Нет активных инструментов[/dim]")
                try:
                    self.tools_list.mount(self._tools_placeholder)
                except Exception:
                    self._tools_placeholder = None
            return
        if self._tools_placeholder is not None:
            try:
                self._tools_placeholder.remove()
            except Exception:
                pass
            self._tools_placeholder = None

        current = {self._tool_key(t): t for t in self.active_tools}
        # Удаляем карточки завершённых/ушедших инструментов.
        for key in list(self._tool_widgets):
            if key not in current:
                w = self._tool_widgets.pop(key)
                self._tool_id_to_key.pop(self._tool_id(key), None)
                try:
                    w.remove()
                except Exception:
                    pass
        # Ширина панели для прижатия «состояния» к правому краю свёрнутой карточки.
        panel_width = self._tools_panel_width()
        # Создаём новые и обновляем существующие карточки (без пересоздания —
        # иначе шторм remove/mount и зависание обработки сообщений).
        for t in self.active_tools:  # старые -> новые; новые вставляем наверх
            key = self._tool_key(t)
            tid = self._tool_id(key)
            self._tool_id_to_key[tid] = key
            started = ""
            try:
                started = datetime.fromtimestamp(float(t.get("start_time", 0))).strftime("%H:%M:%S")
            except Exception:
                started = "--:--:--"
            ss = "yellow" if t["status"] == "running" else "green" if t["status"] == "completed" else "red"
            title = self._build_tool_title(t, panel_width)
            body = self._tool_details(t)
            widget = self._tool_widgets.get(key)
            if widget is None:
                # Новые инструменты ВСЕГДА свёрнуты.
                self._tools_expanded.discard(key)
                widget = Collapsible(Static(body), title=title,
                                     collapsed=True, id=tid)
                self._tool_widgets[key] = widget
                try:
                    self.tools_list.mount(widget, before=0)
                    widget.collapsed = True
                except Exception:
                    self._tool_widgets.pop(key, None)
                    continue
            else:
                try:
                    widget.title = title
                except Exception:
                    pass
                try:
                    # ВАЖНО: CollapsibleTitle — тоже Static, поэтому ищем тело
                    # строго внутри Contents, иначе апдейт перезапишет заголовок.
                    cont = widget.query_one(Collapsible.Contents)
                    cont.query_one(Static).update(body)
                except Exception:
                    pass

    def on_collapsible_toggled(self, event: Collapsible.Toggled) -> None:
        # Запоминаем, какие узлы инструментов раскрыты, чтобы не схлопывать их
        # при перерисовке панели (обновления статуса/размера).
        try:
            cid = event.collapsible.id or ""
            key = self._tool_id_to_key.get(cid)
            if key is None:
                return
            if event.collapsible.collapsed:
                self._tools_expanded.discard(key)
            else:
                self._tools_expanded.add(key)
        except Exception:
            pass

    def update_stats_display(self) -> None:
        if self.header_display:
            self._update_header()
        if self._stats_dirty:
            self._update_stats_panel()
            self._stats_dirty = False
        if self._tools_dirty:
            self._update_tools_panel()
            self._tools_dirty = False
        if self._footer_dirty:
            self._update_diag()
            self._footer_dirty = False

    _GGUF_TAG_RE = re.compile(r"(?:<\|[^\n\r]*?\|>|</?[^>\n\r]+?>)", re.IGNORECASE)
    _GGUF_QUOTE_RE = re.compile(r'<\|"|>', re.IGNORECASE)
    _KNOWN_TOOLS = {"code_editor", "shell_exec", "file_system", "web_search", "open_url",
                    "curl", "skills", "experience", "journal", "session_memory",
                    "web", "web_extract", "image", "vision", "audio"}

    STREAM_TAIL_CHARS = 1500

    @classmethod
    def _tail_for_stream(cls, text: str) -> str:
        """Для живого стрима рендерим только ХВОСТ накопленного текста.

        Иначе на длинном ответ Static перерисовывает весь текст 10 раз в
        секунду (O(n²) за ход), и на фоне занятой локальной модели UI-цикл
        не успевает обслуживать клавиши — ввод «тормозит». Финальный ответ
        всё равно рендерится целиком при завершении хода.
        """
        if len(text) <= cls.STREAM_TAIL_CHARS:
            return text
        tail = text[-cls.STREAM_TAIL_CHARS:]
        nl = tail.find("\n")
        if 0 <= nl < 200:
            tail = tail[nl + 1:]
        return "… " + tail

    @staticmethod
    def _mask_image_tokens(text: str) -> str:
        """В стриме не показываем сырой [[image:<id>]] — только пометку.

        Итоговый ответ рендерится отдельно (там маркер превращается в картинку).
        """
        try:
            from core import image_refs
            return image_refs.TOKEN_RE.sub("🖼 [изображение]", text)
        except Exception:
            return text

    def _rich_escape(self, text: str) -> str:
        # Нормализуем ширину (табы, VS15/VS16, ZWJ, контролы), чтобы строки с
        # эмодзи/спецсимволами не «уезжали» на 1..N ячеек и не сдвигали панели.
        text = normalize_cells(text)
        return text.replace("[", r"\[")

    def load_history(self) -> None:
        history = []
        # Надёжная загрузка: context.json → context.json.bak → messages.json
        # (битый context.json больше не роняет историю; см. SessionManager).
        if self.session_path:
            try:
                from core.session_manager import SessionManager
                history = SessionManager().load_history_entries(self.session_path) or []
            except Exception as e:
                self._add_static(f"[red]Ошибка загрузки истории: {e}[/red]")
        if history:
            # Панель запросов — по ВСЕЙ истории (дёшево). А тяжёлый рендер
            # виджетов делаем лениво: на длинной сессии это десятки секунд.
            for _idx, entry in enumerate(history):
                if entry.get("role") == "user" and entry.get("content"):
                    ts = None
                    raw_ts = entry.get("timestamp")
                    if raw_ts:
                        try:
                            ts = datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00")).timestamp()
                        except Exception:
                            ts = None
                    content = str(entry.get("content"))
                    # Мысль, ушедшая в поток, сохранена с пометкой в начале —
                    # восстанавливаем её вид (облачко + время отправки), чтобы
                    # после перезапуска она не выглядела обычным запросом.
                    if content.lstrip().startswith("(во время работы)"):
                        shown = content.replace("(во время работы)", "", 1).strip()
                        self._record_diag(shown, ts, kind="thought", index=_idx)
                    else:
                        self._record_diag(content, ts, index=_idx)
            self._history_all = history
            self._history_from = max(0, len(history) - HISTORY_INITIAL_ENTRIES)
            # Индикатор: рендер отложен, поэтому «Загрузка…» успевает показаться.
            self._loading_widget = self._add_static("[dim]⏳ Загрузка сессии…[/dim]")
            self.call_after_refresh(self._render_initial_history)
        else:
            # Новая сессия: показываем баннер с логотипом (после раскладки,
            # чтобы знать ширину поля вывода и автомасштабировать арт).
            self.call_after_refresh(self._mount_banner)

    def _remove_loading_widget(self) -> None:
        w = getattr(self, "_loading_widget", None)
        if w is not None:
            try:
                w.remove()
            except Exception:
                pass
            self._loading_widget = None

    def _refresh_images_now(self) -> None:
        try:
            refresh_visible_images(self.chat)
        except Exception:
            pass

    def _render_initial_history(self) -> None:
        """Отрисовать только хвост истории; раннее — по кнопке/прокрутке."""
        try:
            self._render_history_range(self._history_from, len(self._history_all))
            self.call_after_refresh(self._refresh_images_now)
            if self._history_from > 0:
                self._ensure_load_older_button()
        finally:
            self._remove_loading_widget()
        self._auto_scroll_chat(animate=False)

    def _render_history_range(self, start: int, end: int) -> None:
        for entry in self._history_all[start:end]:
            self._render_history_entry(entry)

    def _ensure_load_older_button(self) -> None:
        if getattr(self, "_load_older_button", None) is not None:
            try:
                self._load_older_button.label = f"⤒ Показать более раннее ({self._history_from})"
            except Exception:
                pass
            return
        try:
            btn = Button(f"⤒ Показать более раннее ({self._history_from})", id="load_older")
            self._load_older_button = btn
            self.chat.mount(btn, before=0)
        except Exception:
            self._load_older_button = None

    def _load_older_history(self) -> None:
        """Догрузить предыдущую порцию истории наверх (без блокировки UI)."""
        if getattr(self, "_loading_older", False):
            return
        if self._history_from <= 0:
            return
        self._loading_older = True
        end = self._history_from
        start = max(0, end - HISTORY_BATCH_ENTRIES)
        btn = getattr(self, "_load_older_button", None)
        if btn is not None:
            try:
                btn.label = "⏳ Загрузка…"
            except Exception:
                pass
        container = Vertical(classes="history_batch")
        # mount асинхронный: рендерим в контейнер после следующего refresh,
        # когда он уже реально в дереве.
        try:
            if btn is not None:
                self.chat.mount(container, after=btn)
            else:
                self.chat.mount(container, before=0)
        except Exception:
            try:
                self.chat.mount(container)
            except Exception:
                pass
        self.call_after_refresh(self._render_older_batch, container, start, end, btn)

    def _render_older_batch(self, container, start: int, end: int, btn) -> None:
        try:
            self._render_target = container
            try:
                self._render_history_range(start, end)
            finally:
                self._render_target = None
            self.call_after_refresh(self._refresh_images_now)
            self._history_from = start
            if self._history_from <= 0:
                if btn is not None:
                    try:
                        btn.remove()
                    except Exception:
                        pass
                self._load_older_button = None
            else:
                self._ensure_load_older_button()
        finally:
            self._loading_older = False

    def _mount_banner(self) -> None:
        """Логотип + версия в начале новой сессии, с автоскейлом под ширину чата."""
        if self.chat is None:
            return
        render_width = self._logo_render_width()
        try:
            # Не блокируем старт: пустой Static сразу, картинку дозаполнит
            # фоновый рендер (см. _request_logo_render).
            self._banner_static = Static("", markup=False)
            self.chat.mount(self._banner_static)
            self._logo_width_used = None
            self._request_logo_render(render_width)
            ver = f"АГЕНТ БОТИНОК — версия {self.version}" if self.version else "АГЕНТ БОТИНОК"
            self.chat.mount(Static(f"[bold yellow]{ver}[/bold yellow]"))
            self.chat.mount(Static(""))
            self.chat.scroll_end(animate=False)
            # Ширина чата на старте ещё не финальная — перерисовываем после
            # раскладки (события resize при уже растянутом окне может не быть).
            self.call_after_refresh(self._rescale_banner)
            self.set_timer(0.3, self._rescale_banner)
            self.set_timer(0.8, self._rescale_banner)
        except Exception:
            pass

    def _logo_field_width(self) -> int:
        """Доступная ширина под логотип: контент чата БЕЗ вертикального скроллбара."""
        try:
            chat = self.chat
            region = getattr(chat, "scrollable_content_region", None)
            width = region.width if region is not None else 0
            if not width:
                width = chat.content_region.width or chat.size.width or 0
            return max(16, width - 1)  # -1: запас, чтобы строки не переносились
        except Exception:
            return 40

    def _logo_render_width(self) -> int:
        """Ширина для рендера, квантованная — чтобы скроллбар (±2) не вызывал
        бесконечную петлю «перерисовал → размер изменился → снова resize».

        Сверху ограничена `LOGO_MAX_WIDTH`: чем шире рендер, тем тяжелее
        раскладка Static, а не только сам chafa.
        """
        width = max(16, (self._logo_field_width() // 4) * 4)
        return min(width, self.LOGO_MAX_WIDTH)

    # Баннер не должен превращаться в сотни строк: гигантский Static блокирует
    # UI на раскладке (замер: 328x122 → ~1.5с фриза при maximize окна).
    # Картинки в чате показываются отдельным ленивым виджетом (ImageBlock) и
    # могут быть любой высоты — там ограничение не нужно.
    LOGO_MAX_WIDTH = int(os.environ.get("BOTINOK_LOGO_MAX_WIDTH", "168"))
    LOGO_MAX_HEIGHT = int(os.environ.get("BOTINOK_LOGO_MAX_HEIGHT", "48"))

    def _render_logo_art(self, field_width: int = 0):
        """Логотип под текущую ширину (chafa или встроенный рендер).

        Разбор ANSI кэшируется в `core.image_render`; при повторных вызовах
        на той же ширине это почти бесплатно.
        """
        if not field_width:
            field_width = self._logo_render_width()
        logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
        try:
            from core.image_render import render_image_text
            return render_image_text(logo_path, field_width,
                                     max_height=self.LOGO_MAX_HEIGHT)
        except Exception:
            return None

    def _request_logo_render(self, width: int) -> None:
        """Рендер логотипа в ФОНЕ (chafa + разбор ANSI не должны блокировать UI).

        Single-flight: пока идёт один рендер, храним только последнюю нужную
        ширину; устаревшие результаты отбрасываются по токену.
        """
        if width == getattr(self, "_logo_width_used", None):
            return
        if getattr(self, "_logo_busy", False):
            self._logo_pending = width  # запомним последнюю нужную ширину
            return
        self._logo_busy = True
        self._logo_token += 1
        token = self._logo_token
        logo_path = os.path.join(os.path.dirname(__file__), "..", "assets", "logo.png")
        max_height = self.LOGO_MAX_HEIGHT

        def worker() -> None:
            try:
                from core.image_render import render_image_text
                text = render_image_text(logo_path, width, max_height=max_height)
            except Exception:
                text = None
            try:
                self.call_from_thread(self._apply_logo_render, token, width, text)
            except Exception:
                self._logo_busy = False

        threading.Thread(target=worker, daemon=True).start()

    def _apply_logo_render(self, token: int, width: int, text) -> None:
        # Пришёл устаревший рендер — молча игнорируем, UI не трогаем.
        if token != getattr(self, "_logo_token", 0):
            return
        self._logo_busy = False
        static = getattr(self, "_banner_static", None)
        try:
            mounted = static is not None and static.is_mounted
        except Exception:
            mounted = False
        if text is not None and mounted and width == self._logo_render_width():
            try:
                static.update(text)
                self._logo_width_used = width
            except Exception:
                pass
        # Если во время рендера ширина ещё менялась — догоняем последнюю.
        pending = getattr(self, "_logo_pending", None)
        self._logo_pending = None
        target = pending or self._logo_render_width()
        if target != self._logo_width_used:
            self._request_logo_render(target)

    def _rescale_banner(self) -> None:
        """Перерисовать логотип под новую ширину (после ресайза)."""
        static = getattr(self, "_banner_static", None)
        if static is None:
            return
        try:
            if not static.is_mounted:
                return
        except Exception:
            return
        width = self._logo_render_width()
        if width == getattr(self, "_logo_width_used", None):
            return  # ширина не изменилась — не трогаем (иначе петля)
        self._request_logo_render(width)

    def _format_tool_call(self, name: str, args) -> str:
        """Тело раскрытого tool-call: команда через shfmt либо pretty-JSON.

        Именно это видно при клике по строке вызова в истории сессии.
        """
        try:
            if name == "shell_exec" and isinstance(args, dict) \
                    and isinstance(args.get("command"), str):
                return f"🔧 {name}\n\n" + format_shell_command(args["command"])
            if isinstance(args, dict):
                return f"🔧 {name}\n\n" + json.dumps(args, ensure_ascii=False, indent=2)
        except Exception:
            pass
        return f"🔧 {name}"

    def _tool_call_code(self, name: str, args):
        """(code, kind) для подсветки тела вызова; (None, None) если нечего."""
        try:
            if name == "shell_exec" and isinstance(args, dict) \
                    and isinstance(args.get("command"), str):
                return format_shell_command(args["command"]), "bash"
            if isinstance(args, dict):
                return json.dumps(args, ensure_ascii=False, indent=2), "json"
        except Exception:
            pass
        return None, None

    def _tool_call_widgets(self, name: str, args):
        """Заголовок + подсвеченное тело вызова для спойлера истории сессии."""
        widgets = [Static(f"🔧 {name}", markup=False)]
        code, kind = self._tool_call_code(name, args)
        if code:
            widgets.append(Static(syntax_renderable(code, kind), markup=False))
        return widgets

    def _mount_widget(self, w):
        """Смонтировать виджет в чат или в текущую ленивую цель истории."""
        dst = self._render_target or self.chat
        dst.mount(w)
        if dst is self.chat:
            self._keep_focus()
        return w

    def _mount_content_with_images(self, content: str, before=None,
                                   defer: bool = False) -> list:
        """Текст ответа + изображения по идентификаторам [[image:<id>]].

        В сессии хранится только маркер; здесь он превращается в ленивый
        `ImageBlock`, который берёт файл из каталога проекта и рисуется по
        мере прокрутки. Неизвестный id остаётся заметной пометкой.
        """
        from core import image_refs
        mounted = []
        segments = image_refs.split_segments(str(content))
        for seg in segments:
            if seg["type"] == "text":
                text = seg["text"]
                if not text.strip():
                    continue
                try:
                    widget = Markdown(normalize_cells(text))
                except Exception:
                    widget = Static(self._rich_escape(text), markup=True)
            else:
                path = image_refs.resolve(seg["id"], getattr(self, "session_path", None))
                if path:
                    widget = ImageBlock(path, alt=seg.get("alt", ""), defer=defer)
                else:
                    widget = Static(f"[dim]🖼 изображение не найдено: {seg['id']}[/dim]")
            if before is not None:
                self.chat.mount(widget, before=before)
            else:
                self._mount_widget(widget)
            mounted.append(widget)
        return mounted

    def _render_history_entry(self, entry: dict) -> None:
        role = entry.get("role", "")
        content = entry.get("content", "")
        thinking = entry.get("thinking", "")
        tool_calls = entry.get("tool_calls", [])
        timestamp = entry.get("timestamp", "")
        ts_str = ""
        ts_full = ""
        if timestamp:
            try:
                dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                ts_str = dt.strftime("%H:%M:%S")
                ts_full = dt.strftime("%d.%m.%y %H:%M:%S")
            except Exception:
                ts_str = str(timestamp)[:8]
                ts_full = ts_str
        if role == "user":
            raw = str(content)
            self._add_static(f"[dim]━━━ {ts_str} ━━━[/dim]")
            if raw.lstrip().startswith("(во время работы)"):
                # Мысль, ушедшая в поток (после перезапуска) — показываем как мысль.
                shown = raw.replace("(во время работы)", "", 1).strip()
                self._add_static(
                    f"[bold blue]💭 Моя мысль (во время работы):[/bold blue] "
                    f"{self._rich_escape(shown)}")
            else:
                self._add_static(f"[bold blue]User:[/bold blue] {self._rich_escape(raw)}")
            self._add_static("")
        elif role == "assistant":
            # При повторном открытии сессии — только текст ответа модели.
            # Мысли и tool-вызовы/результаты в истории не рендерим: они
            # превращают чат в ленту спойлеров-заголовков («web: {…}»,
            # «Tool result: TOOL_RESULT_SUMMARY…»). Всё это доступно через
            # session_memory (turns/get_turn/search).
            if not content:
                return
            stamp = ts_full or datetime.now().strftime("%d.%m.%y %H:%M:%S")
            self._add_static(f"[dim]▸ {stamp}[/dim]")
            try:
                # История: картинки монтируем отложенно (плейсхолдер), рендер
                # позже — чтобы длинная история грузилась без всплеска chafa.
                self._mount_content_with_images(str(content), defer=True)
            except Exception:
                self._add_static(self._rich_escape(str(content)))
            self._add_static("")
        elif role == "tool":
            # Только служебные записи — в чате не показываем.
            return
        elif role == "system":
            pass

    def append_user_message(self, content: str) -> None:
        self._record_diag(str(content))
        self._mirror_emit(t="user", text=str(content))
        ts = datetime.now().strftime("%H:%M:%S")
        self._add_static(f"[dim]━━━ {ts} ━━━[/dim]")
        self._add_static(f"[bold blue]User:[/bold blue] {self._rich_escape(str(content))}")
        self._add_static("")
        self.chat.scroll_end(animate=False)

    def deliver_thought_block(self, text: str) -> None:
        """Мысль ушла в поток: показать её в чате как сообщение пользователя и
        отметить в панели промтов облачком с меткой времени отправки."""
        text = normalize_cells(str(text)).strip()
        if not text:
            return
        self._record_diag(text, kind="thought")
        self._mirror_emit(t="thought", text=text)
        ts = datetime.now().strftime("%H:%M:%S")
        self._add_static(f"[dim]━━━ {ts} ━━━[/dim]")
        self._add_static(
            f"[bold blue]💭 Моя мысль (во время работы):[/bold blue] {self._rich_escape(text)}")
        self._add_static("")
        try:
            self._update_diag()
            # Свежая строка теперь СВЕРХУ — прокручиваем список к началу.
            if self.diag_scroll is not None:
                self.diag_scroll.scroll_home(animate=False)
        except Exception:
            pass
        self.chat.scroll_end(animate=False)

    def reset_turn_state(self) -> None:
        """Сброс состояния, которое не должно переживать запрос пользователя.

        Вызывается ОДИН раз на запрос пользователя (не на каждую итерацию цикла
        инструментов). Сбрасывает отказ от повышения прав и флаг остановки:
        иначе Esc, зажатый между итерациями, затирался бы и модель продолжала
        генерировать.
        """
        self.dangerous_switch_denied = False
        self._stop_requested = False
        self._stop_logged = False
        self._dismiss_stop_dialog()
        if _pc is not None:
            _pc.clear_stop()

    def start_assistant_turn(self) -> None:
        self._last_chunk_time = 0.0
        self._visible_total = -1
        self._visible_at = 0.0
        self._stream_started_at = time.time()
        self._first_token_at = None
        self._stream_active_time = 0.0
        self._prev_chunk_at = None
        self._stream_ui_last = 0.0
        self.stream_static = Static("", markup=True)
        self.chat.mount(self.stream_static)
        self._stream_content = ""
        self._stream_thinking = ""
        self._last_tool_content = ""
        self.is_streaming = True
        # ВАЖНО: здесь НЕ сбрасываем _stop_requested/clear_stop — функция
        # вызывается на каждой итерации цикла инструментов, и сброс гасил Esc.

    def _update_queue_placeholder(self) -> None:
        try:
            q = len(self._queued_inputs)
            inp = self.input_widget or self.query_one("#input", Composer)
            if q:
                inp.placeholder = f"[{q} queued] Введите ваш вопрос..."
            else:
                inp.placeholder = "Введите ваш вопрос (Enter — отправить, Shift+Enter — новая строка)..."
        except Exception:
            pass

    def _render_thought_queue(self) -> None:
        """Перерисовать нижнюю панель «мыслей»: чип + крестик отмены на каждую."""
        try:
            container = getattr(self, "thought_queue", None)
            if container is None:
                return
            container.remove_children()
            if not self._queued_inputs:
                container.remove_class("-visible")
                return
            container.add_class("-visible")
            chips = []
            for i, text in enumerate(self._queued_inputs):
                label = (text.splitlines()[0] if text else "").strip()
                if len(label) > 140:
                    label = label[:137] + "…"
                chips.append(Horizontal(
                    Static(f"💭 {label}", classes="thought_text"),
                    Button("✕", id=f"thought_del_{i}", classes="thought_del"),
                    classes="thought_chip",
                ))
            container.mount(*chips)
        except Exception:
            pass

    def take_queued_thoughts(self) -> str:
        """Атомарно забрать все мысли одним блоком (вызывать в UI-потоке).

        Возвращает склеенный текст (пустая строка, если мыслей нет) и очищает
        очередь вместе с панелью. Мысль не может уйти в поток дважды.
        """
        if not self._queued_inputs:
            return ""
        text = "\n\n".join(self._queued_inputs)
        self._queued_inputs = []
        self._render_thought_queue()
        self._update_queue_placeholder()
        return text

    def _remove_queued(self, idx: int) -> None:
        """Убрать мысль из очереди по крестику (до отправки в поток)."""
        try:
            if 0 <= idx < len(self._queued_inputs):
                self._queued_inputs.pop(idx)
        except Exception:
            return
        self._render_thought_queue()
        self._update_queue_placeholder()

    def _autosize_composer(self) -> None:
        """Подогнать высоту композера под число строк (1..8) + рамка.

        Стиль трогаем ТОЛЬКО при реальной смене высоты: присваивание того же
        значения помечает стили грязными и гоняет полный relayout экрана
        (чат из сотен виджетов) на КАЖДУЮ клавишу — на фоне занятого локальной
        моделью CPU это и давало «заторможенный» ввод.
        """
        c = self.input_widget
        if c is None:
            return
        try:
            lines = max(1, c.wrapped_document.height)
        except Exception:
            lines = 1
        try:
            height = min(8, lines) + 2
            if getattr(self, "_composer_height", None) != height:
                self._composer_height = height
                c.styles.height = height
        except Exception:
            pass

    def _composer_history(self, composer, direction: int) -> None:
        if not self._prompt_history:
            return
        self._history_idx = max(0, min(len(self._prompt_history), self._history_idx + direction))
        if self._history_idx >= len(self._prompt_history):
            composer.text = ""
        else:
            composer.text = self._prompt_history[self._history_idx]

    def on_text_area_changed(self, event: TextArea.Changed) -> None:
        if self.input_widget is None or event.text_area is not self.input_widget:
            return
        # Детект «всплеска» ввода (вставка из буфера): защищает от Enter-ов
        # внутри вставки на терминалах без bracketed paste.
        now = time.time()
        c = self.input_widget
        new_len = len(c.text or "")
        delta = new_len - c._prev_len
        # Вставка: либо большой кусок за раз, либо «строчки» символов с
        # минимальным интервалом (терминалы без bracketed paste).
        if delta > 1 or (c._last_change > 0 and (now - c._last_change) < 0.03):
            c._paste_until = now + 0.25
        c._prev_len = new_len
        c._last_change = now
        self.call_after_refresh(self._autosize_composer)
        self.update_slash_popup(c.text or "")

    # --- Slash-команды: список под полем ввода (автокомплит по «/») ---
    def slash_popup_visible(self) -> bool:
        try:
            popup = getattr(self, "slash_popup", None)
            return popup is not None and popup.display
        except Exception:
            return False

    def update_slash_popup(self, text: str) -> None:
        """Список slash-команд под Composer: появляется на «/», фильтруется
        по введённому префиксу, скрывается, как только набран пробел
        (команда выбрана) или первый токен не похож на команду."""
        try:
            popup = getattr(self, "slash_popup", None)
            if popup is None:
                return
            matched = slash_prefix_matches(text)
            if not matched:
                self._slash_entries = []
                popup.display = False
                return
            opts = []
            labels = [slash_command_label(e) for e in matched]
            width = max(len(s) for s in labels)
            for entry, label in zip(matched, labels):
                row = Text()
                row.append(label, style="bold")
                row.append(" " * (width - len(label) + 1))
                row.append(entry[2], style="dim")
                opts.append(Option(row))
            lst = self.query_one("#slash_options", OptionList)
            lst.clear_options()
            lst.add_options(opts)
            self._slash_entries = list(matched)
            # Точное совпадение подсвечиваем сразу, иначе — первое.
            cur = (text or "").strip().lower()
            idx = 0
            for i, entry in enumerate(matched):
                if cur == f"/{entry[0]}":
                    idx = i
                    break
            lst.highlighted = idx
            popup.display = True
        except Exception:
            pass

    def slash_popup_move(self, delta: int) -> None:
        """↓/↑ по кандидатам (с захватом фокуса у Composer не требуется)."""
        try:
            lst = self.query_one("#slash_options", OptionList)
            if not lst.option_count:
                return
            if lst.highlighted is None:
                lst.highlighted = 0
                return
            lst.highlighted = (lst.highlighted + delta) % lst.option_count
        except Exception:
            pass

    def slash_hide_popup(self) -> None:
        try:
            popup = getattr(self, "slash_popup", None)
            if popup is not None:
                popup.display = False
            self._slash_entries = []
        except Exception:
            pass

    def slash_complete(self, index: Optional[int] = None) -> bool:
        """Подставить выбранную команду в Composer (с пробелом — список
        закрывается, Enter отправляет). Возвращает True, если подставили."""
        try:
            entries = getattr(self, "_slash_entries", None) or []
            if not entries or not self.slash_popup_visible():
                return False
            lst = self.query_one("#slash_options", OptionList)
            idx = index if index is not None else lst.highlighted
            if idx is None or not (0 <= idx < len(entries)):
                idx = 0
            comp = slash_command_completion(entries[idx])
            c = self.input_widget
            if c is None:
                return False
            c.text = comp
            try:
                c.move_cursor((0, len(comp)))
            except Exception:
                pass
            self.slash_hide_popup()
            # Клик по строке мог перевести фокус на OptionList — возвращаем
            # ввод, иначе следующие символы уйдут не туда.
            try:
                self.set_focus(c)
            except Exception:
                pass
            return True
        except Exception:
            return False

    def slash_try_complete_on_enter(self) -> bool:
        """Enter при открытом списке: неполный префикс дописывается вместо
        отправки (набирайте дальше или Enter ещё раз); точное имя команды
        отправляется сразу."""
        try:
            entries = getattr(self, "_slash_entries", None) or []
            c = self.input_widget
            if not entries or c is None or not self.slash_popup_visible():
                return False
            lst = self.query_one("#slash_options", OptionList)
            idx = lst.highlighted
            if idx is None or not (0 <= idx < len(entries)):
                idx = 0
            full = f"/{entries[idx][0]}"
            text = (c.text or "").strip().lower()
            if text == full:
                return False
            if full.startswith(text):
                return self.slash_complete(idx)
            return False
        except Exception:
            return False

    def on_option_list_option_selected(self, event: OptionList.OptionSelected) -> None:
        """Клик по строке списка slash-команд — подставить её в поле ввода."""
        try:
            if getattr(event.option_list, "id", None) != "slash_options":
                return
            event.stop()
            self.slash_complete(int(event.option_index))
        except Exception:
            pass

    def on_composer_submitted(self, event: "Composer.Submitted") -> None:
        user_input = (event.value or "").strip()
        if not user_input:
            return
        if self.input_widget is not None:
            self.input_widget.text = ""
            self._autosize_composer()
        self._prompt_history.append(user_input)
        self._history_idx = len(self._prompt_history)
        self.current_prompt = user_input
        self._footer_dirty = True
        if user_input.startswith("/"):
            if self.on_slash_command:
                self.on_slash_command(user_input)
        elif self.is_streaming:
            self._queued_inputs.append(user_input)
            self._update_queue_placeholder()
            self._render_thought_queue()
            self.chat.scroll_end(animate=False)
        elif self.on_submit:
            self._submit_text(user_input)
        self.update_stats_display()

    def request_stop(self) -> None:
        """Мягкая остановка по Esc: только флаг, без убийства процессов.

        Сессия не должна умирать: запущенный через `process_control.run()`
        инструмент сам увидит флаг и аккуратно завершит своё дерево, а цикл хода
        штатно финализирует ответ и вернёт UI в покой. Никакого `kill_all` из
        обработчика клавиши — он гоняется с записью `context.json` и рвёт сессию.
        """
        self._stop_requested = True
        if _pc is not None:
            _pc.signal_stop()

    def request_retry(self) -> None:
        """Ускорить повтор вручную (клик по кнопке ожидания или Ctrl+R).

        Автоповтор с адаптивной паузой — для работы без присмотра; человек
        может прервать ожидание и повторить запрос немедленно."""
        self._force_retry = True
        try:
            self.append_log("[dim]⏭ Повтор по запросу пользователя…[/dim]")
        except Exception:
            pass

    def turn_in_progress(self) -> bool:
        """Идёт ли ход: стрим модели ИЛИ работающий инструмент.

        Esc должен прерывать и во время инструмента, а не только во время
        генерации — раньше проверялся лишь `is_streaming`.
        """
        if getattr(self, "is_streaming", False):
            return True
        try:
            return any(t.get("status") == "running" for t in self.active_tools)
        except Exception:
            return False

    def _log_stop_once(self) -> None:
        if not self._stop_logged:
            self._stop_logged = True
            self.append_log("[dim]⏹ Остановлено. Прерываю действие и завершаю ход…[/dim]")

    def _open_stop_dialog(self, running_tools) -> None:
        """Esc при работающих инструментах: спросить про жёсткое прерывание."""
        self._stop_dialog_open = True
        try:
            self.push_screen(StopInterruptScreen(running_tools,
                                                 on_resolve=self._apply_stop_choice))
        except Exception:
            self._stop_dialog_open = False
            self.request_stop()
            self._log_stop_once()

    def _apply_stop_choice(self, hard: bool) -> None:
        """Колбэк диалога остановки (UI-поток): hard — убить процессы, иначе мягко."""
        self._stop_dialog_open = False
        if hard:
            self._stop_requested = True
            if _pc is not None:
                # kill_all ждёт до grace секунд — не вешаем UI-поток.
                threading.Thread(target=_pc.request_stop, daemon=True).start()
            if not self._stop_logged:
                self._stop_logged = True
                self.append_log("[bold red]⏹ Жёсткое прерывание: убиваю процессы "
                                "инструментов…[/bold red]")
        else:
            self.request_stop()
            self._log_stop_once()

    def _dismiss_stop_dialog(self) -> None:
        """Закрыть диалог остановки, если он ещё открыт (ход уже завершился)."""
        if not self._stop_dialog_open:
            return
        self._stop_dialog_open = False
        try:
            if isinstance(self.screen, StopInterruptScreen):
                self.pop_screen()
        except Exception:
            pass

    def handle_escape(self) -> None:
        """Центральная маршрутизация Esc при идущем ходе (общая для App,
        Composer и встроенного терминала — они перехватывают Esc до App.on_key).

        Работает инструмент → диалог согласия на жёсткое прерывание с
        перечислением инструментов; обычный Esc В ДИАЛОГЕ = простое (мягкое)
        прерывание. Идут только данные модели → мягкая остановка сразу.
        """
        if not self.turn_in_progress():
            return
        running = [t for t in self.active_tools
                   if t.get("status") == "running" and not t.get("job")]
        if running and not self._stop_dialog_open:
            self._open_stop_dialog(running)
        elif not running:
            self.request_stop()
            self._log_stop_once()

    def on_key(self, event) -> None:
        if event.key == "escape" and self.turn_in_progress():
            self.handle_escape()
            event.stop()
        elif event.key == "ctrl+r" and self.turn_in_progress():
            self.request_retry()
            event.stop()

    def on_mouse_down(self, event) -> None:
        # Средняя кнопка = вставка primary selection. При включённом mouse-tracking
        # терминал не вставляет сам, а шлёт MouseDown(button=2), поэтому вставку
        # делаем здесь.
        try:
            if getattr(event, "button", None) != 2:
                return
            if os.environ.get("BOTINOK_DEBUG"):
                self.append_log("[dim]middle-click: button=2 получен[/dim]")
            # Не выдёргиваем фокус из встроенного терминала.
            if self.inline_shell_active and self.inline_shell_widget is not None:
                node = self.focused
                while node is not None:
                    if node is self.inline_shell_widget:
                        return
                    node = getattr(node, "parent", None)
            event.stop()
            # xclip/чтение selection — блокирующая операция; уводим её в поток,
            # иначе на большом тексте и во время генерации UI зависает и вставка
            # теряется.
            threading.Thread(target=self._paste_primary_worker, daemon=True).start()
        except Exception:
            pass

    def _paste_primary_worker(self) -> None:
        text = read_primary_selection()
        try:
            self.call_from_thread(self._apply_pasted_text, text)
        except Exception:
            pass

    def _apply_pasted_text(self, text: str) -> None:
        try:
            if os.environ.get("BOTINOK_DEBUG"):
                self.append_log(f"[dim]middle-click: primary={len(text)} символов[/dim]")
            if not text or self.input_widget is None:
                return
            self.input_widget.insert_paste(text)
            self.input_widget.focus()
            self._autosize_composer()
        except Exception:
            pass

    def on_paste(self, event) -> None:
        # Вставка (bracketed paste) приходит на сфокусированный виджет. Если фокус
        # ушёл с поля ввода (например, после выделения текста мышью), ловим Paste
        # здесь и вставляем в композер — иначе вставка «терялась».
        try:
            text = getattr(event, "text", "") or ""
            if not text or self.input_widget is None:
                return
            event.stop()
            self.input_widget.insert_paste(text)
            self.input_widget.focus()
            self._autosize_composer()
        except Exception:
            pass

    def on_click(self, event) -> None:
        # Иконка темы обрабатывается в ThemedAppMixin.on_click (MRO).
        # Клик по флагу автосогласия в шапке — выключить его.
        try:
            if getattr(event, "widget", None) is self.web_btn:
                # Переключает только клик по «🌐 веб»; клик по ссылке в шапке —
                # ничего (там люди выделяют/открывают ссылку).
                if self._web_btn_toggle_zone(getattr(event, "screen_x", None)
                                             if getattr(event, "screen_x", None) is not None
                                             else getattr(event, "x", None)):
                    self._toggle_web_mirror()
                event.stop()
            elif getattr(event, "widget", None) is getattr(self, "retry_btn", None):
                # Клик по кнопке ожидания — повторить запрос немедленно.
                self.request_retry()
                event.stop()
            elif getattr(event, "widget", None) is self.auto_flag and self.dangerous_auto_confirm:
                self.dangerous_auto_confirm = False
                self.append_log("[yellow]Автосогласие отключено.[/yellow]")
                self._update_header()
                event.stop()
            elif getattr(event, "widget", None) is self.header_display:
                # Шапка — панель быстрого переключения: клик по имени модели
                # меняет модель, по «Контекст» — контекст, по остальному —
                # рассуждение (тип печатается у модели). Координату берём из
                # screen_x: при всплытии события x перебазируется родителем.
                seg_model = self._header_segment("Модель:", " | 🧠")
                seg_ctx = self._header_segment("Контекст:", None)
                x = None
                try:
                    sx = getattr(event, "screen_x", None)
                    if sx is None:
                        sx = getattr(event, "x", None)
                    if sx is not None:
                        x = sx - self.header_display.region.x
                except Exception:
                    x = None
                if x is not None and seg_model and seg_model[0] <= x < seg_model[1]:
                    self.show_model_modal()
                elif x is not None and seg_ctx and seg_ctx[0] <= x < seg_ctx[1]:
                    self.show_ctx_modal()
                else:
                    self.show_reasoning_modal()
                event.stop()
        except Exception:
            pass

    def show_reasoning_modal(self) -> None:
        """Клик по чипу рассуждения в шапке: быстрая смена режима прямо в
        сессии. Список уровней берётся мгновенно из дискового кэша
        предыдущих проверок (визард или прошлый клик); зонд — только при
        первом обращении, в фоне, не блокируя меню."""
        sm = getattr(self, "sm", None)
        if sm is None:
            return
        try:
            current = (sm.config.get('Ollama', 'ReasoningEffort', fallback='auto')
                       or 'auto').strip().lower() or 'auto'
        except Exception:
            current = 'auto'
        backend = 'openai' if is_openai_backend(sm) else 'ollama'
        url = sm.config.get('Ollama', 'BaseUrl', fallback='http://localhost:11434')
        info = load_reasoning_cache(sm, reasoning_cache_key(backend, url, self.model_name))
        screen = ReasoningScreen(
            current,
            (info or {}).get('levels', []),
            (info or {}).get('default'),
            on_resolve=self._apply_reasoning,
            probing=info is None)
        self.push_screen(screen)
        if info is None:
            def _worker():
                try:
                    res = probe_reasoning_cached(
                        sm, backend, url,
                        sm.config.get('Ollama', 'ApiKey', fallback=''),
                        self.model_name,
                        verify=sm.config.getboolean('Ollama', 'VerifySSL', fallback=True))
                except Exception:
                    res = None
                if res is not None:
                    try:
                        self.call_from_thread(screen.refresh_levels,
                                              res['levels'], res['default'])
                    except Exception:
                        pass
            threading.Thread(target=_worker, daemon=True).start()

    def _apply_reasoning(self, value: str) -> None:
        """Применить выбор из модалки: запись конфига живому SessionManager.
        Следующий запрос подхватит значение (читается на каждую сборку payload)."""
        sm = getattr(self, "sm", None)
        if sm is None:
            return
        try:
            value = (value or 'auto').strip().lower()
            if not value or value == 'auto':
                if sm.config.has_option('Ollama', 'ReasoningEffort'):
                    sm.config.remove_option('Ollama', 'ReasoningEffort')
            else:
                sm.config.set('Ollama', 'ReasoningEffort', value)
            sm.save_config()
            self.append_log(f"[dim]Рассуждение: {value}[/dim]")
        except Exception:
            pass
        self._update_header()

    def _header_segment(self, start_marker, end_marker):
        """Колонки фрагмента центрированной шапки между маркерами (для
        разбоя кликов) или None, если вычислить не удалось."""
        try:
            from rich.cells import cell_len
            text = self._render_header_text()
            i0 = text.find(start_marker)
            if i0 < 0:
                return None
            i1 = text.find(end_marker, i0) if end_marker else -1
            if i1 < 0:
                i1 = len(text)
            width = self.header_display.size.width
            left = max(0, (width - cell_len(text)) // 2)
            return (left + cell_len(text[:i0]), left + cell_len(text[:i1]))
        except Exception:
            return None

    def show_model_modal(self) -> None:
        """Клик по имени модели в шапке: выбор модели этого сервера.
        Список из суточного кэша мгновенно; при пустом кэше — фон-зонд."""
        sm = getattr(self, "sm", None)
        if sm is None:
            return
        backend = 'openai' if is_openai_backend(sm) else 'ollama'
        url = sm.config.get('Ollama', 'BaseUrl', fallback='http://localhost:11434')
        key = f"models|{backend}|{url.rstrip('/')}"
        ent = load_cache_entry(sm, key, ttl=24 * 3600)
        models = (ent or {}).get('models') or []
        # Классифицированный кэш ('cls') — мгновенный путь. Без метки
        # (список старых версий) показываем сразу, но доопрашиваем в фоне.
        classified = bool((ent or {}).get('cls'))
        screen = ModelScreen(self.model_name, models,
                             on_resolve=self._apply_model_choice,
                             loading=not models)
        self.push_screen(screen)
        if not models or not classified:
            def _worker():
                lst = self._fetch_server_models()
                if lst is not None:
                    save_cache_entry(sm, key, {'models': lst, 'cls': 1})
                    try:
                        self.call_from_thread(screen.refresh_models, lst)
                    except Exception:
                        pass
            threading.Thread(target=_worker, daemon=True).start()

    def _fetch_server_models(self):
        """Список моделей сервера: /v1/models (openai) или /api/tags (ollama),
        с классификацией chat-совместимости по фактическому типу."""
        sm = getattr(self, "sm", None)
        if sm is None:
            return None
        try:
            import requests as _rq
            verify = sm.config.getboolean('Ollama', 'VerifySSL', fallback=True)
            url = sm.config.get('Ollama', 'BaseUrl',
                                fallback='http://localhost:11434')
            out = []
            if is_openai_backend(sm):
                from core.openai_compat import _api_url, _api_headers
                r = _rq.get(_api_url(sm, '/v1/models'), headers=_api_headers(sm),
                            timeout=5, verify=verify)
                if r.status_code != 200:
                    return None
                for m in (r.json().get('data') or []):
                    mid = m.get('id') or m.get('name')
                    if not mid:
                        continue
                    ctx = None
                    for k in ('max_input_tokens', 'context_length', 'max_model_len'):
                        v = m.get(k)
                        if isinstance(v, (int, float)) and v > 0:
                            ctx = int(v)
                            break
                    out.append({'id': mid, 'context': ctx})
                return classify_chat_models('openai', url,
                                            sm.config.get('Ollama', 'ApiKey', fallback=''),
                                            out, verify=verify)
            r = _rq.get(url.rstrip('/') + '/api/tags', timeout=5, verify=verify)
            if r.status_code != 200:
                return None
            for m in (r.json().get('models') or []):
                nm = m.get('name')
                if not nm:
                    continue
                ctx = (m.get('details') or {}).get('context_length')
                out.append({'id': nm,
                            'context': int(ctx) if isinstance(ctx, (int, float)) else None,
                            'capabilities': (m.get('capabilities') or [])})
            return classify_chat_models('ollama', url, '', out, verify=verify)
        except Exception:
            return None

    def _apply_model_choice(self, name: str) -> None:
        """Смена модели тем же путём, что slash-команда /model: интеграция
        обновит _current_model, запишет конфиг и обновит шапку."""
        cb = getattr(self, 'on_slash_command', None)
        if cb and name:
            try:
                cb(f"/model {name}")
            except Exception:
                pass

    def show_ctx_modal(self) -> None:
        """Клик по «Контекст» в шапке: лесенка размеров (от максимума
        модели из кэша списка) + свой вариант вручную."""
        try:
            current = int(self.stats_data.get("session_ctx_max", 8192) or 8192)
        except Exception:
            current = 8192
        max_ctx = None
        sm = getattr(self, "sm", None)
        url = ""
        if sm is not None:
            try:
                backend = 'openai' if is_openai_backend(sm) else 'ollama'
                url = sm.config.get('Ollama', 'BaseUrl', fallback='http://localhost:11434')
                ent = load_cache_entry(sm, f"models|{backend}|{url.rstrip('/')}", ttl=24 * 3600)
                for m in (ent or {}).get('models') or []:
                    if m.get('id') == self.model_name and m.get('context'):
                        max_ctx = int(m['context'])
                        break
            except Exception:
                max_ctx = None
        screen = CtxScreen(current, max_ctx, on_resolve=self._apply_ctx_choice)
        self.push_screen(screen)
        if max_ctx is None and sm is not None:
            # Максимум модели неизвестен — дознаёмся в фоне и достроим лесенку.
            def _worker():
                lst = self._fetch_server_models()
                if lst is None:
                    return
                try:
                    save_cache_entry(sm, f"models|{backend}|{url.rstrip('/')}",
                                     {'models': lst, 'cls': 1})
                except Exception:
                    pass
                mx = None
                for m in lst:
                    if m.get('id') == self.model_name and m.get('context'):
                        mx = int(m['context'])
                        break
                if mx:
                    try:
                        self.call_from_thread(screen.apply_max_ctx, mx)
                    except Exception:
                        pass
            threading.Thread(target=_worker, daemon=True).start()

    def _apply_ctx_choice(self, value: str) -> None:
        """Смена контекста тем же путём, что slash-команда /ctx."""
        cb = getattr(self, 'on_slash_command', None)
        if cb and value:
            try:
                cb(f"/ctx {value}")
            except Exception:
                pass

    def apply_theme(self, name: str) -> None:
        """Сменить тему (запоминается глобально, ~/.config/botinok/config.cfg)."""
        if name not in botinok_themes.THEME_ORDER:
            return
        super().apply_theme(name)
        self._mirror_emit(t="theme", name=name)
        try:
            self.append_log(f"[dim]Тема: {botinok_themes.THEME_LABELS[name]}[/dim]")
        except Exception:
            pass

    @staticmethod
    def _collapse_newlines(text: str) -> str:
        return re.sub(r'\n{3,}', '\n\n', text)

    def append_assistant_chunk(self, content: str = "", thinking: str = "",
                                tool_stream_json: str = "") -> None:
        if (content or thinking) and self._first_token_at is None:
            self._first_token_at = time.time()
        if thinking:
            self._stream_thinking += thinking
            self._mirror_emit(t="thinking", text=thinking)
        if content:
            self._stream_content += content
            self._mirror_emit(t="content", text=content)
        if tool_stream_json:
            self._last_tool_content = tool_stream_json
        # Троттлинг: не пересобираем ВЕСЬ накопленный текст на каждом чанке
        # (это O(n²) и насыщает UI — из-за этого воркер вис на call_from_thread
        # и не успевал среагировать на Esc). Текст копится всегда, а в Static
        # выводим не чаще ~10 раз в секунду.
        now = time.time()
        first_paint = self._stream_ui_last == 0.0
        if self.stream_static and (first_paint or now - self._stream_ui_last >= 0.1):
            self._stream_ui_last = now
            parts = []
            if self._stream_thinking:
                t = self._collapse_newlines(
                    self._rich_escape(self._tail_for_stream(self._stream_thinking)))
                parts.append(f"[#555555]Думает…[/#555555]\n[#555555]{t}[/#555555]")
            if tool_stream_json:
                tool_display = self._GGUF_TAG_RE.sub("", tool_stream_json)
                tool_display = self._GGUF_QUOTE_RE.sub('"', tool_display)
                tool_display = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', tool_display)
                tool_display = re.sub(r'[\x80-\x9f]', '', tool_display)
                tool_display = tool_display.replace("[", r"\[")
                if any(t in tool_display for t in self._KNOWN_TOOLS) or ("call:" in tool_display) or ("{" in tool_display and ":" in tool_display):
                    tool_display = self._tail_for_stream(tool_display)
                    parts.append(f"[bold magenta]Команда:[/bold magenta]\n{tool_display}")
            if self._stream_content:
                t = self._collapse_newlines(self._rich_escape(
                    self._tail_for_stream(self._mask_image_tokens(self._stream_content))))
                parts.append(f"[#555555]Ответ:[/#555555]\n[#555555]{t}[/#555555]")
            self.stream_static.update("\n\n".join(parts) if parts else "")

    def finalize_assistant_turn(self, content: str, thinking: str = "",
                                tool_calls: Optional[list] = None) -> None:
        final_content = content or self._stream_content

        # Рассуждение схлопывается в одну строку НА СВОЁМ МЕСТЕ: оно стримилось
        # первым и должно остаться над ответом (хронология не нарушается).
        final_thinking = thinking or self._stream_thinking
        if final_thinking:
            # Спойлер мысли — тем же серым, что и живой стриминг мыслей (#555555).
            title = self._spoiler_title("Размышление", final_thinking)
            self._mount_spoiler(f"[#555555]{title}[/#555555]",
                                Static(f"[#555555]{self._rich_escape(final_thinking)}[/#555555]"),
                                collapsed=True, before=self.stream_static)

        # Ответ конвертируем на месте в Markdown — он идёт ниже рассуждения.
        # Рассуждение КАК УЖЕ убрано из stream_static (см. спойлер выше), поэтому
        # static всегда финализируем: есть ответ — Markdown, нет — очищаем, чтобы
        # сырой многострочный текст мышления не оставался мусором в общем потоке.
        if self.stream_static:
            if final_content:
                mounted_md = False
                try:
                    # Текст + картинки по идентификаторам [[image:<id>]].
                    self._mount_content_with_images(str(final_content),
                                                    before=self.stream_static)
                    self.stream_static.remove()
                    mounted_md = True
                except Exception:
                    mounted_md = False
                if not mounted_md:
                    self.stream_static.update(self._rich_escape(final_content))
            else:
                # Пустой Static занимает строку — подряд идущие спойлеры
                # «Thinking» оказались бы разделены пустой строкой.
                self.stream_static.remove()
            self.stream_static = None

        self._last_tool_content = ""
        names = []
        for tc in (tool_calls or []):
            if isinstance(tc, dict):
                names.append((tc.get("function") or {}).get("name") or tc.get("name") or "")
        self._mirror_emit(t="turn_end", tools=[n for n in names if n])

    def append_tool_result(self, tool_name: str, result: str) -> None:
        # Сохраняем превью результата в карточку инструмента (раскрывается по клику).
        preview = normalize_cells(str(result))[:4000]
        for t in reversed(self.active_tools):
            if t["name"] == tool_name:
                t["result"] = preview
                break
        self._tools_dirty = True
        self.update_stats_display()

    # Старт нового запроса к модели: таймер «молчания» отсчитывается с этого
    # момента. Молчание прошлого раунда (работа инструментов, подготовка
    # следующего запроса, ожидание первого токена) — не вина модели.
    _RESET_SILENCE_STATUSES = ("Connecting...", "Generating...", "Resuming generation...")

    def update_stats(self, **data) -> None:
        # Принимаем весь набор полей из stats_data плюс любые дополнения
        # (server, retries и т.п.) без жёсткой сигнатуры.
        if data.get("status") in self._RESET_SILENCE_STATUSES:
            now = time.time()
            self._last_chunk_time = now
            self._visible_at = now
            self._visible_total = -1
        self.stats_data.update(data)
        self._stats_dirty = True
        self.update_stats_display()

    def update_tool_detail(self, name: str, detail: str) -> None:
        """Обновить только живое свойство инструмента (не трогая size/status)."""
        for t in reversed(self.active_tools):
            if t["name"] == name:
                t["detail"] = detail
                break
        self._tools_dirty = True

    def add_tool_activity(self, name: str, query: str, status: str = "running", size_kb: float = 0) -> None:
        self.active_tools.append({"name": name, "query": query, "status": status, "size_kb": size_kb,
                                  "detail": "", "start_time": time.time(), "end_time": None})
        self._mirror_emit(t="tool", name=name, query=query, status=status)
        self._tools_dirty = True
        self.update_stats_display()

    def update_tool_activity(self, name: str, status: str = "completed", size_kb: float = 0,
                             query: str = "", detail: str = None) -> None:
        """Обновить карточку инструмента. `detail` — живое свойство (скорость,
        число найденных и т.п.), показывается в заголовке и в теле карточки."""
        for t in reversed(self.active_tools):
            if t["name"] == name:
                t["status"] = status
                t["size_kb"] = size_kb
                if query:
                    t["query"] = query
                if detail is not None:
                    t["detail"] = detail
                if status != "running" and not t.get("end_time"):
                    t["end_time"] = time.time()
                break
        self._mirror_emit(t="tool", name=name, query=query, status=status)
        self._tools_dirty = True
        self.update_stats_display()

    def _sync_web_jobs(self) -> None:
        """Синхронизировать карточки фоновых веб-задач в панели инструментов.

        Задача — не вызов инструмента: она живёт между ходами, её карточка
        помечена флагом `job` и не участвует в детекторах «идёт ход» (Esc,
        зависание), чтобы фон не имитировал активность агента.
        """
        try:
            from tools.web_jobs import WebJobRegistry
            snaps = WebJobRegistry.instance().list()
        except Exception:
            return
        if not snaps and not any(t.get("job") for t in self.active_tools):
            return
        by_id = {t.get("job_id"): t for t in self.active_tools if t.get("job_id")}
        changed = False
        seen = set()
        for j in snaps:
            jid = j["job_id"]
            seen.add(jid)
            status = {"running": "running", "done": "completed",
                      "error": "error"}.get(j["status"], "running")
            detail = j.get("progress") or ""
            if status == "completed":
                detail = f"{j['result_len']} зн."
            t = by_id.get(jid)
            if t is None:
                t = {"name": f"web·{j['name']}·{jid[-4:]}",
                     "query": j.get("args", ""), "status": status, "size_kb": 0,
                     "detail": detail, "start_time": time.time(), "end_time": None,
                     "job_id": jid, "job": True, "result": ""}
                self.active_tools.append(t)
                changed = True
            if t.get("status") != status:
                t["status"] = status
                if status != "running" and not t.get("end_time"):
                    t["end_time"] = time.time()
                changed = True
            if detail and t.get("detail") != detail:
                t["detail"] = detail
                changed = True
            preview = j.get("result_preview") or j.get("error") or ""
            if preview and t.get("result") != preview:
                t["result"] = preview
                changed = True
        for jid, t in by_id.items():
            if jid not in seen:
                try:
                    self.active_tools.remove(t)
                    changed = True
                except ValueError:
                    pass
        if changed:
            self._tools_dirty = True

    @staticmethod
    def _fmt_dur(sec: float) -> str:
        try:
            d = float(sec)
        except Exception:
            return ""
        if d < 0:
            d = 0
        if d < 1:
            return "<1с"
        if d < 60:
            return f"{int(d)}с"
        if d < 3600:
            return f"{int(d // 60)}м{int(d % 60):02d}с"
        return f"{int(d // 3600)}ч{int((d % 3600) // 60):02d}м"

    def _fmt_tok(self, n) -> str:
        """Токены — точным числом с разрядами (kток — только на скоростях)."""
        try:
            n = int(n or 0)
        except Exception:
            return "0 ток"
        return f"{n:,}".replace(",", " ") + " ток"

    def _fmt_tok_num(self, n) -> str:
        """Только точное число с разрядами: '736', '36 511'."""
        try:
            n = int(n or 0)
        except Exception:
            return "0"
        return f"{n:,}".replace(",", " ")

    def _tok_from_kb(self, kb: float) -> str:
        """Размер результата инструмента — в токенах (плотность промпта)."""
        try:
            from core import token_calibrator as _tc
            _d = _tc.deploy_fingerprint(getattr(self, "model_name", ""),
                                        str(self.stats_data.get("server", "") or ""))
            dens, _ = _tc.density(_d, "prompt", "*")
            return self._fmt_tok(int(max(1.0, kb) * 1024 * dens))
        except Exception:
            return f"{kb:.1f} КБ"

    def _tool_state(self, t: dict) -> str:
        """Короткое «состояние» инструмента для правого края свёрнутой карточки.

        Приоритет: живой прогресс (`detail`) → размер → время работы. Так
        состояние видно всегда, а у завершённых виден и размер.
        """
        detail = normalize_cells(str(t.get("detail", ""))).strip()
        _kb = t.get("size_kb") or 0
        size = self._tok_from_kb(_kb) if _kb > 0 else ""
        try:
            st = float(t.get("start_time") or 0)
        except Exception:
            st = 0
        dur = ""
        if st:
            if t.get("status") == "running":
                dur = self._fmt_dur(time.time() - st)
            else:
                end = float(t.get("end_time") or 0)
                if end and end >= st:
                    dur = self._fmt_dur(end - st)
        if t.get("status") == "running":
            if detail:
                return detail
            return f"⏱ {dur}" if dur else size
        # Завершён: показываем и результат, и размер (его раньше не было видно).
        parts = [p for p in (detail, size) if p]
        if size and detail and size in detail:
            parts = [detail]  # не дублируем размер, если он уже в прогрессе
        if not detail and dur:
            parts.append(dur)
        return " · ".join(parts) or dur

    @staticmethod
    def _truncate(text: str, limit: int) -> str:
        text = str(text)
        if limit <= 0:
            return ""
        if len(text) <= limit:
            return text
        if limit == 1:
            return "…"
        return text[:limit - 1] + "…"

    def _build_tool_title(self, t: dict, panel_width: int) -> str:
        """Однострочный заголовок карточки: слева время/имя/статус, справа
        «состояние», прижатое к правому краю. Никогда не переносится."""
        started = ""
        try:
            started = datetime.fromtimestamp(float(t.get("start_time", 0))).strftime("%H:%M:%S")
        except Exception:
            started = "--:--:--"
        name = normalize_cells(t.get("name", ""))
        status = str(t.get("status", ""))
        ss = "yellow" if status == "running" else "green" if status == "completed" else "red"
        status = self._tool_status_ru(status)
        state = self._tool_state(t)

        # -5: стрелка Collapsible + её отступы, чтобы строка гарантированно не переносилась.
        W = max(16, int(panel_width or 0) - 5) if panel_width else 0
        sep = "  "
        left_base = started + sep
        right_base = sep + status

        if W <= 0:
            # Ширина неизвестна — компактно, без выравнивания.
            title = f"[dim]{started}[/dim]{sep}[cyan]{self._rich_escape(name)}[/cyan]{sep}[{ss}]{status}[/{ss}]"
            if state:
                title += f"{sep}[dim]{self._rich_escape(self._truncate(state, 40))}[/dim]"
            return self._mk(title)

        # Сколько места осталось под имя + «состояние».
        budget = W - len(left_base) - len(right_base)
        if budget < 4:
            return self._mk(f"[dim]{started}[/dim]{sep}[cyan]{self._rich_escape(self._truncate(name, max(3, W - len(left_base) - len(right_base))))}[/cyan]{sep}[{ss}]{status}[/{ss}]")

        gap = 2
        # Сначала ужимаем «состояние» (минимум ~6 символов), потом имя —
        # чтобы подробности не терялись целиком на узкой панели.
        if state:
            max_state = budget - 3 - gap
            if max_state >= 6:
                state = self._truncate(state, max_state)
            else:
                state = ""
        name_avail = budget - (len(state) + gap if state else 0)
        name = self._truncate(name, max(3, name_avail))
        left_plain = left_base + name + right_base

        free = W - len(left_plain)
        if state and free >= gap + 4:
            state = self._truncate(state, free - gap)
            pad = max(1, free - gap - len(state) + gap)
            title = (f"[dim]{started}[/dim]{sep}[cyan]{self._rich_escape(name)}[/cyan]"
                     f"{sep}[{ss}]{status}[/{ss}]" + (" " * pad)
                     + f"[dim]{self._rich_escape(state)}[/dim]")
        else:
            title = (f"[dim]{started}[/dim]{sep}[cyan]{self._rich_escape(name)}[/cyan]"
                     f"{sep}[{ss}]{status}[/{ss}]")
        return self._mk(title)

    def flush_tool_buffer(self) -> None:
        stopped = self._stop_requested
        self.is_streaming = False
        self._last_chunk_time = 0.0
        self._visible_total = -1
        self._visible_at = 0.0
        # Финальная перерисовка панели: ход закончен, тикер в покое не крутится —
        # иначе останемся на последнем кадре спиннера вместо «готово ✔».
        self._stats_dirty = True
        self.update_stats_display()
        if not self._queued_inputs:
            return
        if stopped:
            # Esc: НЕ продолжаем диалог сами. Возвращаем всю очередь мыслей в
            # поле ввода одним блоком и ждём, пока пользователь сам отправит.
            pending = "\n\n".join(self._queued_inputs)
            self._queued_inputs = []
            self._render_thought_queue()
            self._update_queue_placeholder()
            try:
                if self.input_widget is not None:
                    self.input_widget.text = pending
                    self._autosize_composer()
            except Exception:
                pass
            self.append_log("[dim]⏹ Остановлено. Мысли возвращены в строку ввода.[/dim]")
            return
        # Мысли, не успевшие попасть в поток на границе раунда, отдаём следующим
        # ходом одним блоком с нейтральной пометкой.
        joined = "\n\n".join(self._queued_inputs)
        self._queued_inputs = []
        self._render_thought_queue()
        self._update_queue_placeholder()
        self.deliver_thought_block(joined)
        text = "(во время работы)\n" + joined
        if self.on_submit:
            self.is_streaming = True
            self.on_submit(text)

    def append_log(self, text: str) -> None:
        # Текст лога приходит с rich-разметкой ([yellow]…[/yellow]) — не
        # экранируем скобки, иначе теги видны как обычный текст. Динамические
        # значения в этих строках экранируют вызывающие при необходимости.
        try:
            self._mirror_emit(t="log", text=Text.from_markup(str(text)).plain)
        except Exception:
            self._mirror_emit(t="log", text=str(text))
        if self.chat:
            self._add_static(text)
            self.chat.scroll_end(animate=False)

    def clear_log(self) -> None:
        if self.chat:
            self.chat.remove_children()

    # ── Веб-зеркало: тумблер в шапке, read-only поток событий в браузер ────

    def _mk(self, text: str) -> str:
        """Rich-разметка, адаптированная под активную тему (WCAG-цвета)."""
        return botinok_themes.adapt_markup(text)

    def _mirror_emit(self, **ev) -> None:
        m = self.mirror
        if m is not None:
            try:
                m.publish(ev)
            except Exception:
                pass

    def _web_btn_toggle_zone(self, screen_x) -> bool:
        """Клик по кнопке зеркала: зона переключения — глиф и слово «веб»
        (плюс паддинг), дальше идёт ссылка — её трогать не надо."""
        try:
            from rich.cells import cell_len
            prefix = cell_len("🌐 веб") + 1  # паддинг слева
            if screen_x is None or self.web_btn is None:
                return True
            x = screen_x - self.web_btn.region.x
            return x <= prefix + 1
        except Exception:
            return True

    def _render_web_btn(self, clients: int = 0, url: str = "") -> None:
        """Текстовый тумблер: «🌐 веб» — выкл; «🌐 веб: <url> · N» — работает,
        N подключённых браузеров."""
        if self.web_btn is None:
            return
        label = "🌐 веб" + (f": {url}" if url else "") + (f" · {clients}" if clients > 0 else "")
        try:
            self.web_btn.update(label)
        except Exception:
            pass

    def _on_mirror_clients(self, n: int) -> None:
        if self.mirror is not None:
            self._render_web_btn(n, self.mirror.url)

    def _mirror_resolve_image(self, image_id: str):
        """Файл картинки сессии по id маркера [[image:<id>]] — для /img/<id>."""
        try:
            from core import image_refs
            path = image_refs.resolve(image_id, self.session_path)
            if not path:
                return None
            import mimetypes
            with open(path, "rb") as f:
                data = f.read()
            return data, (mimetypes.guess_type(path)[0] or "image/png")
        except Exception:
            return None

    def _toggle_web_mirror(self) -> None:
        if self.mirror is not None:
            asyncio.create_task(self._stop_web_mirror())
            return
        from core.web_mirror import WebMirror
        m = WebMirror(on_change=self._on_mirror_clients,
                      resolve_image=self._mirror_resolve_image,
                      logo_path=os.path.join(os.path.dirname(__file__), "..",
                                             "assets", "logo.png"),
                      theme=self.theme,
                      history_provider=self._mirror_history_provider())
        self.mirror = m
        asyncio.create_task(self._start_web_mirror(m))

    async def _start_web_mirror(self, m) -> None:
        try:
            await m.start()
        except Exception as e:
            if self.mirror is m:
                self.mirror = None
            self.append_log(f"[red]Веб-зеркало не запустилось: {e}[/red]")
            return
        if self.mirror is not m:  # остановили, пока стартовало
            try:
                await m.stop()
            except Exception:
                pass
            return
        if self.web_btn is not None:
            self.web_btn.add_class("on")
            try:
                self.web_btn.tooltip = "Веб-зеркало работает: " + m.url + "\nклик — остановить"
            except Exception:
                pass
        self._render_web_btn(m.clients, m.url)
        m.publish({"t": "hello",
                   "session": os.path.basename(self.session_path.rstrip("/\\")) if self.session_path else "",
                   "model": self.model_name,
                   "version": (self.version or "").split("|")[0].strip()})
        self.append_log(f"[green]Веб-зеркало:[/green] {m.url}")

    async def _stop_web_mirror(self) -> None:
        m = self.mirror
        self.mirror = None
        if m is not None:
            try:
                await m.stop()
            except Exception:
                pass
        if self.web_btn is not None:
            self.web_btn.remove_class("on")
            try:
                self.web_btn.tooltip = "Веб-зеркало: клик — включить/выключить сервер только чтение на localhost"
            except Exception:
                pass
        self._render_web_btn(0)
        self.append_log("[dim]Веб-зеркало остановлено.[/dim]")

    def _mirror_history_groups(self) -> list:
        """История сессии, разложенная по ходам (список списков событий).
        Тот же источник, что у TUI (context.json → .bak → messages.json)."""
        groups = []
        try:
            from core.session_manager import SessionManager
            msgs = SessionManager().load_history_entries(self.session_path) or []
        except Exception:
            return groups
        for msg in msgs:
            role = msg.get("role")
            g = []
            ts = None
            raw_ts = msg.get("timestamp")
            if raw_ts:
                try:
                    ts = datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00")).timestamp()
                except Exception:
                    ts = None
            if role == "user":
                c = msg.get("content")
                if isinstance(c, list):
                    c = " ".join(p.get("text", "") for p in c if isinstance(p, dict))
                if isinstance(c, str) and c.strip():
                    if c.lstrip().startswith(("Перед завершением хода вызови инструмент sign_step",
                                              # служебные пинки авто-продолжения после
                                              # очистки контекста (prompts/auto_continue*)
                                              "Продолжай выполнение последнего запроса пользователя после авто-очистки",
                                              "Сформулируй финальный ответ на последний запрос пользователя",
                                              # уведомление фоновых web-задач (tools/web_jobs)
                                              "🌐 WEB-ЗАДАЧИ (фон):")):
                        continue  # служебный пинк харнеса — не реплика человека
                    if c.lstrip().startswith("(во время работы)"):
                        g.append({"t": "thought",
                                  "text": c.replace("(во время работы)", "", 1).strip()})
                    else:
                        g.append({"t": "user", "text": c})
            elif role == "assistant":
                th = msg.get("thinking") or ""
                ct = msg.get("content") or ""
                if th:
                    g.append({"t": "thinking", "text": th})
                if ct:
                    g.append({"t": "content", "text": ct})
                names = []
                for tc in (msg.get("tool_calls") or []):
                    if isinstance(tc, dict):
                        names.append((tc.get("function") or {}).get("name") or tc.get("name") or "")
                if th or ct or names:
                    g.append({"t": "turn_end", "tools": [n for n in names if n]})
            if g:
                if ts:
                    for e in g:
                        e.setdefault("ts", ts)
                groups.append(g)
        return groups

    def _mirror_history_provider(self):
        """Ленивые страницы истории для зеркала: снимок на момент включения,
        дальше живые события дублируют историю без перекрытий."""
        groups = self._mirror_history_groups()
        total = len(groups)

        def provider(before: int, limit: int):
            end = total if before < 0 else max(0, min(before, total))
            start = max(0, end - limit)
            events = [ev for grp in groups[start:end] for ev in grp]
            return events, start

        return provider

    def on_unmount(self) -> None:
        try:
            if self.mirror is not None:
                self.mirror.close_sync()
                self.mirror = None
        except Exception:
            pass

    def show_confirmation_prompt(self, tool_name: str, args_display: str, warn_text: str = "",
                                 kind: str = "confirm") -> None:
        self._confirmation_event = threading.Event()
        self._confirmation_started_at = time.time()
        self._confirmation_result = False
        self._confirmation_reason = ""
        self._confirmation_kind = kind
        # Автосогласие действует только для подтверждений внутри dangerous mode,
        # не для запросов на переключение режима.
        if kind == "confirm" and self.dangerous_auto_confirm:
            self._confirmation_result = True
            self._confirmation_event.set()
            return
        # По умолчанию — ВСТРОЕННОЕ подтверждение в окне вывода (не накрывает
        # правые панели). Модальный ConfirmationScreen — только запасной путь,
        # если inline-слот недоступен.
        widget = ConfirmInline(
            tool_name, args_display, warn_text,
            on_resolve=self._apply_confirmation,
            kind=kind,
        )
        if self.inline_confirm_container is not None:
            self.hide_inline_confirmation()
            try:
                self.inline_confirm_container.mount(widget)
                self.inline_confirm_container.add_class("active")
                self.inline_confirm_widget = widget
                return
            except Exception:
                self.inline_confirm_widget = None
        self.push_screen(ConfirmationScreen(
            tool_name, args_display, warn_text,
            on_resolve=self._apply_confirmation,
            kind=kind,
        ))

    def show_api_key_prompt(self, server_label: str = "", key_url: str = "",
                            reason: str = "") -> None:
        """Показать окошко ввода API-ключа (вызывается из рабочего потока
        через call_from_thread; результат — в _api_key_event/_api_key_result)."""
        self._api_key_event = threading.Event()
        self._api_key_result = None
        self.push_screen(ApiKeyScreen(
            server_label, key_url, reason, on_resolve=self._apply_api_key))

    def _apply_api_key(self, key) -> None:
        self._api_key_result = key or None
        if self._api_key_event is not None:
            self._api_key_event.set()

    def hide_inline_confirmation(self) -> None:
        """Убрать встроенное подтверждение (после выбора/таймаута)."""
        w = self.inline_confirm_widget
        if w is not None:
            try:
                w.remove()
            except Exception:
                pass
            self.inline_confirm_widget = None
        try:
            self.inline_confirm_container.remove_class("active")
        except Exception:
            pass
        self._keep_focus()

    def wait_for_confirmation(self, timeout: float = 300) -> bool:
        if self._confirmation_event:
            self._confirmation_event.wait(timeout=timeout)
            return self._confirmation_result
        return False

    def _restore_input_placeholder(self) -> None:
        self._update_queue_placeholder()

    def _apply_confirmation(self, confirmed: bool, reason: str = "", auto: bool = False) -> None:
        """Колбэк окна подтверждения — вызывается из UI-потока."""
        self._confirmation_result = confirmed
        self._confirmation_reason = reason
        kind = getattr(self, "_confirmation_kind", "confirm")
        if kind == "switch" and not confirmed:
            # Отказ от переключения фиксируем: повторно не спрашиваем.
            self.dangerous_switch_denied = True
        if confirmed and auto and kind == "confirm":
            self.dangerous_auto_confirm = True
            try:
                self.append_log("[yellow]⚠️ Автосогласие на опасные действия включено до конца сессии (флаг в шапке — клик, чтобы выключить).[/yellow]")
            except Exception:
                pass
        self._update_header()
        self._restore_input_placeholder()
        self.update_stats_display()
        if self._confirmation_event:
            self._confirmation_event.set()

    def _submit_text(self, user_input: str) -> None:
        """Отправить реплику пользователя в агент (общий путь для ввода и CLI-промпта)."""
        if not self.on_submit:
            return
        self._start_time = time.time()
        self._phase_started_at = time.time()
        self._stream_started_at = 0.0
        self._first_token_at = None
        self._stream_active_time = 0.0
        self._prev_chunk_at = None
        # Счётчики «за текущий запрос» обнуляем; сессионные остаются.
        self.stats_data["retries"] = 0
        self.stats_data["retry_wait"] = 0.0
        try:
            net_meter.reset_turn()
        except Exception:
            pass
        self.append_user_message(user_input)
        self.on_submit(user_input)
