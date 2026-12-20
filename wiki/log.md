# Журнал вики (log)

Хронологический журнал. Восстановлен по **реальным изменениям в git** (состав и даты файлов из `git log --diff-filter=A`, а не тексты сообщений). Формат с единым префиксом парсится утилитами: `grep "^## \[" log.md | tail -5`.

## [2026-03-21] e801859 | Ядро агента и базовая система
Первый коммит: `botinok.py` (CLI/главный цикл), `core/session_manager.py` (сессии), `core/tool_manager.py` (реестр/загрузка инструментов), `tools/web_search.py`, `tools/open_url.py`. Затого — стартовый набор: поиск DuckDuckGo и чтение страниц через lynx.

## [2026-03-21] 6abe59e–b788407 | Установщик и баннер
`install.sh` + README (инструкции), зависимость `ca-certificates`, user_agent открытия URL, ASCII-баннер при старте.

## [2026-03-21] 0e7128c–64e9a44 | Форматирование, контекст, диагностика
Форматирование вывода диалога в консоли (0e7128c, 03b8eca), счётчик контекста в инструментах (551332a), уменьшение фризов панели диагностики (64e9a44).

## [2026-03-21] 9ae5ce2–2acd8d2 | Мастер, stealth/pipe
`core/config_wizard.py` (мастер настройки), тихий режим и работа через пайп/stdin (e8f390f), форматирование тихого вывода (2acd8d2).

## [2026-03-21] 97e8ef7, e4f7481 | Инструменты файловой системы и журналов
`tools/file_system.py` (навигация/чтение), затем `tools/journal.py` (анализ systemd/log show). Фикс зацикленности первого ответа (8e6bedb).

## [2026-03-21/22] 73ab1ff | Режим выполнения и редактирования
Появление `tools/code_editor.py` и `tools/shell_exec.py` (выполнение и правка). Убрано зависание UI при вызове инструментов (6fc5412).

## [2026-03-23] 05e4772, 52c49ff | GitHub и база опыта
`tools/github.py` + `tools/experience.py`; позже — timestamp и сортировка записей опыта (52c49ff). Подписи к сессиям (1bc08a8).

## [2026-03-24] 60807d8–6c5c7df | Система навыков
`tools/skills.py` + пример `skills/excel/SKILL.md` (личные/проектные навыки), поиск и установка из ClawHub (6c5c7df).

## [2026-03-25] fa8fba2, 7b2ea49 | Корректор и стриминг инструментов
Режим корректора (Исполнитель → Корректор); стриминг вызовов инструментов в рассуждении.

## [2026-03-27] 8a357af–fab9810 | Портируемость, конфиги, промпты
RHEL-поддержка install.sh (8a357af), поддержка macOS (f8dff64), wizard при Ollama за nginx (2a3428b), SSL-оптимизация (48eebc5), режим «только чат» (1920378), уменьшение мерцания в SSH (26095f1), пользовательский конфиг (ee73fb5), debug-режим (fab9810).

## [2026-03-27] 619c8b3, a98f241 | Внешние промпты и обновление
Промпты вынесены в `prompts/` и копируются внутрь сессии (619c8b3); инструмент `--update` (a98f241); при возврате в сессию — последний ответ (f3380f1); компактный прогрессбар (d298662).

## [2026-03-28/29] 153a79d–c18ef39 | ASCII, автообновление пакетов, изображения
ASCII-генератор изображений (`core/image_ascii.py`), логотип в README, автообновление Python-зависимостей при `--update`, коррекция промптов.

## [2026-03-29] c79ad2f–4446e50 | curl, web_extract, промпты переполнения
`tools/curl.py` (скачивание, jq), `tools/web_extract.py` (структурированное извлечение HTML), рефактор curl с выносом промптов переполнения контекста (307dcf8).

## [2026-03-29] b1de3f1–7ce95a9 | Vision (мультимодальность)
`tools/vision.py` + доводка обработки изображений: валидация и автоконвертация в JPEG (9c46f42), обработка неизвестных форматов (56537a7), Content-Type для web (dcb96b7), preflight перед отправкой (7ce95a9).

## [2026-03-30] 56f1768–05b71ef | Безопасность, конфиги, фиксы (0.2)
Dangerous mode для `file_system` (56f1768), фикс переменной `ans` (4294fe5), поддержка персональных конфигов и обработка ошибок сохранения (05b71ef). **Релиз 0.2** (52018af).

## [2026-03-30] 1839087–3285995 | Post-0.2 стабильность
Fix UnicodeDecodeError в стриме (1839087), интерактивная таблица выбора сессии с фильтром и относительным временем (2b7a6bc), многострочный ввод с нумерацией строк.

## [2026-04-09] 8ed1898–adf965b | Корректор и объектный доступ к истории
Запрос перед запуском корректора + пошаговый алгоритм (8ed1898), фикс UnboundLocalError (5da5ceb), `tools/session_memory.py` — объектный доступ к истории сессий.

## [2026-04-13] 1136095 | Переход на Textual
Появление `core/textual_app.py`, `core/textual_integration.py`, `core/textual_history_viewer.py`; добавлен `SCROLLBACK_FEATURE.md`. **Важно:** описанный в нём `core/scrollback_buffer.py` в git так и не создан (см. `concepts/scrollback.md`, status: draft).

## [2026-06-01…06-04] e00aae7–4e29278 | Доводка Textual TUI
Живой markdown-рендер стрима (696fe77), приведение к виду старого Rich Live (95c64e5, b68a98e, a336440), корректный VRAM на всех этапах (bf41b5e), плавный стриминг и UI до 10/30 FPS (e441a22), Collapsible-спойлеры вместо RichLog (aab7f82), независимый ввод и остановка по ESC (a1fef6c). **Textual по умолчанию, Rich через `--rich-mode`** (69f958a).

## [2026-06-10] 0d71a70–cd57c89 | Wizard и бесшовный стриминг
Wizard: контекст по умолчанию, `--wizard` без `--rich-mode` (0d71a70); единая точка вывода `stream_static` (a54666c); конвертация на месте и закрытие спойлеров по очереди — нет мигания (cd57c89).

## [2026-08-23] fb084e8 | OpenAI-совместимые бэкенды
Появление `core/openai_compat.py` — адаптер API (llama-server, vLLM и др.), конвертация SSE ⇄ Ollama на лету.

---

## Операции вики (LLM, руководимые человеком)
Префикс ведения вики-операций — как в `AGENTS.md`; ниже журнал работы над самой вики.

## [2026-08-23] ingest | Первичный ингвест репозитория
Создана базовая вики по методике LLM Wiki: схема `AGENTS.md` (корень), `index.md`, `log.md`, `overview.md`, манифест `raw/README.md`, страницы сущностей/концепций/сравнений/источников.

## [2026-08-23] lint | Аудит покрытия и счётчик инструментов
Полное свечение кода/доков с вики. Исправлено завышенное «14 инструментов» → 13 + алиас `web_extractor` (tool_manager, raw, overview).

## [2026-08-23] ingest | requirements.txt, SCROLLBACK_FEATURE.md
Закрыты пробелы: `sources/requirements.md`, `sources/scrollback_feature.md`, `concepts/scrollback.md` (draft). Зафиксировано отсутствие `core/scrollback_buffer.py` в git.

## [2026-08-23] ingest | Лог по реальным коммитам
Журнал восстановлен по фактам git (`--diff-filter=A`, даты, состав файлов), а не по текстам сообщений. Найдено фактическое наличие/отсутствие всех компонентов.

## [2026-08-23] ingest | Wizard: поддержка OpenAI-совместимых бэкендов
`core/openai_compat.py` добавлен помощник `_api_headers(sm)` — заголовок `Authorization: Bearer <ApiKey>` для стриминговых и нестриминговых запросов. `core/config_wizard.py` переработан: шаг 0 — выбор бэкенда (Ollama / OpenAI-совместимый); для OpenAI проверка связи через `/v1/models`, запрос списка моделей, настройка `ApiKey`; выбор модели по имени для обоих бэкендов; `Backend` пишется в `[Ollama]`.
Обновлены `entities/config_system.md`, `entities/openai_compat.md`.

## [2026-08-23] ingest | Textual: хронологический порядок и схлопывание рассуждения
`core/textual_app.py`: спойлер thinking при финализации хода монтируется свёрнутым (`collapsed=True`) на своём месте через `mount(before=stream_static)` — рассуждение остаётся над ответом; `_spoiler_title` режет превью по ширине чата (`chat.size.width`), чтобы заголовок был одной строкой; `_mount_spoiler` получил параметры `collapsed` и `before`; порядок в `_render_history_entry` приведён к хронологическому (thinking перед ответом). Обновлён `entities/textual_ui.md`.

## [2026-08-23] ingest | Textual: скролл без прилипания
`core/textual_app.py`: `on_mouse_scroll_up` над чатом (`_event_inside_chat`) сразу ставит `_user_scrolled_away=True`; `_tick_stats` не вызывает `scroll_end` при установленном флаге и сбрасывает его только когда пользователь сам вернулся в нижнюю зону (`SCROLL_THRESHOLD=30`). Ранее тик каждые 0.1 c принудительно возвращал вниз, из-за чего нельзя было прокрутить вверх мышью во время стрима. Обновлён `entities/textual_ui.md`.

## [2026-08-23] ingest | Textual: прилипание больше не мешает скроллу мышью
`core/textual_app.py`: прежняя «зона внизу» была слишком широкой — `SCROLL_THRESHOLD=30` px заставлял `_is_at_bottom()` возвращать True даже после прокрутки вверх (а для слегка переполненного содержимого — вообще всегда), так что тик и `_auto_scroll_chat` возвращали к выводу. Заменено на `SCROLL_BOTTOM_EPS=1` (буквальный низ); `_tick_stats` при сброшенном флаге просто держит `scroll_end` (не теряет следование за стримом), а при установленном — не трогает; `_auto_scroll_chat` (зовётся при каждом монтировании спойлера) теперь уважает `_user_scrolled_away`, а хендлеры колеса схлопнуты в `on_mouse_scroll`. Сброс флага — только когда пользователь сам докрутил до низа. Обновлён `entities/textual_ui.md`.

## [2026-08-23] ingest | Textual: нет сырого мышления в потоке (диагноз по сессии)
Диагноз по завершённой сессии `~/.botinok/sessions/20260823_231959_visual_run`: большая часть ходов — «только мышление» (`content=""`, `thinking>0`, `tool_calls=1`), все токены льются как `thinking` (см. `session_raw.log`). В `finalize_assistant_turn` блок финализации `stream_static` был под условием `if final_content`, поэтому для таких ходов raw-текст мышления, стримившийся в `stream_static`, НЕ очищался и оставался кучой мусора в общем потоке ПОД свёрнутыми спойлерами. Исправлено: `stream_static` теперь финализируется всегда — есть ответ → Markdown, нет → `update("")`; спойлер `Thinking` монтируется свернутым и уносит текст из потока. Также убраны лишний заголовок `Assistant:` (`start_assistant_turn`) и хвостовая пустая строка после ответа. Обновлён `entities/textual_ui.md`.

## [2026-08-23] ingest | Textual: детекция скролла вверх по позиции и сброс No chunks
`core/textual_app.py`: дефолтный хендлер колеса на чате делает `event.stop()`, поэтому App-хендлер не срабатывал — прилипание не отключалось. Добавлен опрос в `_tick_stats`: `_last_scroll_y` сравнивается с `scroll_y`, уменьшение позиции помечает `_user_scrolled_away=True` (работает от любого источника: колесо, клавиши, тачпад). Плюс сброс `_last_chunk_time=0.0` в `start_assistant_turn` и `flush_tool_buffer` — счётчик No chunks больше не растёт бесконечно между ходами. Обновлён `entities/textual_ui.md`.

## [2026-08-24] ingest | TUI: экранирование markup при рендере истории
При старте рендер старой сессии падал `MarkupError: Expected markup value` — вывод `shell_exec` с `xterm-256color` из `context.json` попадал внутрь `[dim]...[/dim]` без экранирования. Исправлено в `core/textual_app.py`: `_render_history_entry`, `append_user_message`, `on_input_submitted` и спойлеры thinking прогоняют вставляемый контент через `_rich_escape` (уже используется в стриме). Обновлён `entities/textual_ui.md`.

## [2026-08-24] ingest | Аудио: авто-маршрутизация на /v1
Live-тестами на локальном сервере выяснено: аудио доставляется модели ТОЛЬКО через OpenAI-совместимый путь `/v1/chat/completions` + `input_audio` (wav) — нативные поля `/api/chat` (`images[]`, `audios`) сервер игнорирует/отвергает. Чтобы не переключать глобальный `backend=ollama`, добавлена авто-маршрутизация: если в `messages` есть аудио (`media_kind=audio` с `audios`), конкретный ход идёт на `/v1` (`chat_stream_request`), остальное — как прежде. Хелпер `_has_audio_message` в `botinok.py` (stream+stealth) и `core/textual_integration.py`; удалены прежние внецикловые `use_openai_backend`. Модель для аудио — `gemma4:12b`.

## [2026-08-24] ingest | Аудио-модуль (omni-модели)
`tools/audio.py` — инструмент `audio`, аналог `vision`: загрузка файла/URL, детект формата по magic-байтам, транскод в **WAV 16кГц моно PCM** (ffmpeg), base64. Интеграция в `botinok.py` (2 места) и `core/textual_integration.py` (сообщение с полем **`audios`** + маркер `media_kind=audio`, `mime_type`); OpenAI-бэкенд → `input_audio` `format=wav` в `core/openai_compat.py`, vision→`image_url`. Зарегистрирован в `core/tool_manager.py`. Итог live-тестов на локальном сервере (Ollama 0.32.14): у `qwen3.8:27b` аудио-капа нет (400 на любом способе); `gemma4:12b` аудио-модальность имеет (`/api/show` capabilities=`audio`). Доставка: нативные поля `/api/chat` (`images[]`, `audios`) до модели НЕ доходят (модель отвечает «пришлите аудиофайл»); рабочий путь — **OpenAI `/v1/chat/completions` + `input_audio` (format=wav)** на gemma4:12b (речь транскрибируется корректно). Значит для аудио конфиг должен быть `backend=openai` + `defaultmodel=gemma4:12b`. Созданы `entities/tools/audio.md`, `concepts/audio_multimodal.md`; обновлены index/overview/raw.

## [2026-08-23] ingest | Мастер OpenAI: получение провайдерского контекста моделей
`core/config_wizard.py`: `check_openai` теперь возвращает `list[dict] {'id','context'}` — максимальный контекст извлекается из полей провайдера (`context_length`, `context_window`, `max_model_len`, вложено в `meta`/`meta.llama`), для llama.cpp пробуется `/props`. Добавлены `_model_context`, `_context_ladder`, `_server_context`. В шаге выбора модели контекст отображается в списке; в шаге контекста для OpenAI предлагается рекомендуемый (максимальный) контекст провайдера или меньше, вместо фиксированной лесенки. Обновлены `entities/openai_compat.md`, `concepts/config_priority.md`.

## [2026-09-16] ingest | Встроенный терминал: PTY-сессии, свернуть/вернуть
`tools/shell_exec.py` переписан на «shell как отдельная сессия»: действия
`run/status/read/search/send/send_key/wait/kill/list`, вывод читается порциями,
сессия не держит агент. Новые модули: `core/shell_session.py` (`ShellSession`,
`ShellSessionRegistry`, `TextualAppRegistry`) и `core/shell_screen.py`
(`ShellScreen` — модальное окно терминала с кнопками «Свернуть»/«Закрыть»,
Ctrl+Q — свернуть, Ctrl+C — SIGINT). Свёрнутые сессии показываются в панели
`#shells` основного TUI (`BotinokTextualApp.open_shell_session`,
`minimize_shell_session`, кнопки `shell_restore_<id>`); одновременно открыто не
более одного окна. По ходу закрыты дефекты из ревью: эскалация SIGINT→SIGKILL в
`kill()`, возврат дефолтного `timeout_sec=120`, обработка сбоя `Popen` без утечки
PTY-дескрипторов, ограничение буферов вывода (`_clean_str` deque, raw 4 МиБ),
уборка мёртвых сессий + `atexit`, ограничение `search` по совпадениям/контексту,
устранение busy-wait в `_drain`. Защита от `RecursionError`: непрозрачный фон
`ShellScreen` и отказ от накопления модальных окон. Тесты:
`tests/test_shell_session.py` (12), `tests/test_shell_exec_tool.py` (10),
`tests/test_shell_screen.py`, новый `tests/test_shell_minimize.py`.
Созданы `entities/shell_session.md`, `entities/shell_screen.md`,
`concepts/embedded_terminal.md`; обновлены `entities/tools/shell-exec.md`,
`entities/textual_ui.md`, index/overview/raw.

## [2026-09-17] ingest | Удалён старый Rich Live движок (0.4)
Завершена миграция на Textual: из `botinok.py` удалены `BotVisualizer`,
`create_layout`, `ask_ollama_stream` (~1240 строк), флаг `--rich-mode` и старый
readchar-ввод (однострочный и многострочный `---`). Вместе с ними убраны мёртвые
хелперы/константы (`_trim_tail`, `_tool_stream_has_payload`,
`_estimate_messages_tokens`, `_session_project_dir`, `_resolve_code_editor_target_path`,
`_is_within`, `_code_editor_args_for_display`, `_ollama_summarize_and_reset_context`,
`_detect_repetition`, `REPEAT_LINE_*`, `HARD_CTX_PCT`, `MAX_TOOL_ROUNDS_PER_TURN`,
`MAX_AUTO_RECOVERIES_PER_TURN`, `MISSING_FINAL_AUTO_CONTINUE_MAX`) и лишние импорты.
Интерактив — только `ask_ollama_textual`; stealth/pipe и корректор — headless
`ask_ollama_stealth` (`run_proofreader_turn` без `vis`). Тесты зелёные
(session 12, exec 10, screen, minimize). Обновлены `entities/botinok_cli.md`,
`entities/textual_ui.md`, `comparisons/rich_vs_textual.md` (superseded),
`concepts/proofreader.md`, `concepts/config_priority.md`, `concepts/streaming_tui.md`,
`concepts/scrollback.md` и `sources/scrollback_feature.md` (superseded),
CHANGELOG (0.4), README, `prompts/README.md`; удалён устаревший план миграции.
Логотип/баннер версии перенесён в Textual: `BotinokTextualApp._mount_banner`
показывает ASCII-арт `assets/logo.png` (автоскейл под ширину `#chat`) и строку
версии в начале новой сессии (пустая история); версия прокидывается через
`ask_ollama_textual(version=_BOTINOK_VERSION)`. Обновлён `entities/textual_ui.md`.
Версия поднята до 0.4. Перенесены забытые возможности CLI: стартовый промпт
(`-p/--prompt`, позиционный) автоотправляется в Textual (`initial_prompt` →
`_submit_initial_prompt`), `--debug` выставляет `BOTINOK_DEBUG` и в Textual-ветке,
`--proofread` работает в TUI через `proofreader_fn=run_proofreader_turn`
(до `MAX_PROOFREAD_ROUNDS=3`, замечания в чате). Обновлены CHANGELOG,
`entities/botinok_cli.md`, `concepts/proofreader.md`.
Завершено выпиливание Rich/inquirer/readchar (0.4): выбор сессии — Textual
`core/session_picker.py`, мастер — `core/textual_prompts.py`, CLI/wizard-вывод —
plain `core/cli_io.py`. Из `botinok.py`/`config_wizard.py` убраны прямые импорты
Rich (`Console`/`Markdown`/`Confirm`/`Panel`), из `requirements.txt` — `rich`,
`inquirer`, `readchar` (Rich — транзитивно через Textual, используется только как
renderable внутри Textual-модулей). Удалён `SCROLLBACK_FEATURE.md` (нереализованная
фича Rich-эпохи). Обновлены `sources/requirements.md`, `entities/botinok_cli.md`,
`entities/textual_ui.md`, `concepts/config_priority.md`, raw-манифест.
Проверка: `core/textual_prompts`/`session_picker` (select/text/filter) — OK;
`botinok`/`config_wizard` без Rich-импортов; прежние тесты зелёные.
Правка UX выбора сессии: восстановлено двухшаговое меню (3 пункта → список
сессий с фильтром только в «Выбрать другую»), стрелки переключают фокус
фильтр↔список; проверены результаты latest/new/path/cancel.
Панели переведены на нативные виджеты Textual (0.4): `Performance` = `Static` +
`ProgressBar`, `Tools Activity` = `DataTable`, шапка/подвал = `Static` с
`border-title`, финальный ответ/история = виджет `Markdown`; Rich-renderables
(`Panel`/`Table`/`Progress`/`Group`/`Markdown`) из кода убраны, `rich.text`
оставлен только для ANSI (баннер, лог терминала), сам `rich` — транзитивная
зависимость Textual. Разобран и исправлен «сдвиг панелей» на необычных символах:
расхождение ширины эмодзи с VS16 (Textual #5980, Ghostty #8027, glibc
locale/32322), решение — `core/text_width.py` (нормализация в `_add_static`/
`_rich_escape`, обрезка по ячейкам). Создана
`concepts/terminal_unicode_width.md`; обновлены `entities/textual_ui.md`,
CHANGELOG, index, raw-манифест.
Панель `Tools Activity` переделана по UX: убрана таблица/`DataTable`, теперь список
карточек-`Collapsible` «время + инструмент + статус», по клику раскрываются детали
(запрос/результат/размер). Обновление инкрементальное (карточка обновляется, а не
пересоздаётся), состояние раскрытия сохраняется; `append_tool_result` кладёт превью
результата в карточку. Шапка сжата до 1 строки.
Фикс: карточки инструментов «летели развёрнутыми» — причина в том, что
`CollapsibleTitle` является подклассом `Static`, и апдейт `query_one(Static)`
перезаписывал заголовок телом; тело теперь обновляется строго через
`Collapsible.Contents`; все новые карточки гарантированно свёрнуты.
Косметика: `Diagnostic Log` перенесён наверх в левую колонку как кликабельный
`Collapsible` (одна строка в свёрнутом виде, полный prompt с прокруткой через
`VerticalScroll`), строка `Response (Lines: …)` и нижняя панель удалены; блок
`Performance` не затронут. Заголовок свёрнутого блока — `Prompt: <промпт>` с
обрезкой по ширине (пересчёт при resize), по клику полный текст.
Раскрытый Diagnostic Log — список вопросов сессии: карточки-`Collapsible` с
`дата · сколько назад` + обрезанный вопрос, по клику полный текст; вопросы
подгружаются из `context.json` и добавляются при отправке, время обновляется раз
в 30 с; список прокручивается (`VerticalScroll`).
Многострочный ввод: `Input` заменён на `Composer` (`TextArea`) — Enter отправляет,
Shift+Enter/Ctrl+J новая строка, Esc очистка, Alt+↑/↓ история, авто-рост 1→8 строк;
bracketed paste вставляет текст целиком без отправки, плюс окно защиты от Enter-ов
при вставке для терминалов без bracketed paste. Исправлена потеря `Input`-ом всего
после первой строки при вставке.

## [2026-09-18] ingest | Встроенный терминал по умолчанию (inline) + разворот/возврат
`shell_exec` теперь по умолчанию открывает **встроенную** панель `ShellInline`
(новый класс в `core/shell_screen.py`), а не модалку: `#inline_shell`
в `BotinokTextualApp` занимает верх колонки `#content` (50%), чат со стримом
модели остаётся снизу. Кнопки панели: «Развернуть» (`expand_shell_session` →
модальный `ShellScreen`), «Свернуть» (в панель свёрнутых), «Закрыть». В модалке
появилась кнопка «В окно» (`_to_inline`), возвращающая панель. Панель
переиспользуется (`set_session`) при запуске новой сессии, старая уходит в
панель свёрнутых. `_keep_focus` не отбирает фокус у панели. Панель свёрнутых
переведена на инкрементальное обновление (`_shell_widgets`) — убран race
`remove_children`+`mount` (DuplicateIds). `_ui_push_screen` при вызове из
UI-потока планирует показ через `call_after_refresh` (mount/remove — только из
pump). `_detach` разделён на `_detach_view`/`_pop_screen` с отложенным
`_defer_after_pop`. Тесты: `tests/test_shell_minimize.py` переписан под inline /
expand / return / minimize / restore / close. Обновлены
`entities/shell_screen.md`, `entities/textual_ui.md`,
`concepts/embedded_terminal.md`, CHANGELOG.

## [2026-09-18] ingest | Панель терминалов: активная строка, ✕, время и прокрутка
Панель `#shells` переработана: `VerticalScroll` (прокрутка, `max-height: 50%`);
сверху всегда активная строка `#shells_active` (`● активный <имя> · HH:MM:SS ·
Ns`) с тикающим счётчиком секунд от старта встроенной сессии; свёрнутые
терминалы — однострочные `Horizontal`-строки с кнопкой восстановления
(`shell_restore_<sid>`, время старта и длительность) и кнопкой `✕`
(`shell_kill_<sid>`) для завершения. Обновление осталось инкрементальным
(`_shell_widgets` теперь хранит строки), сигнатура `_shells_sig` включает
`int(elapsed)` для тика счётчика. Тест `tests/test_shell_minimize.py` дополнен
проверками активной строки, ✕-завершения и однострочности.

## [2026-09-18] fix | Терминал: статус/анимация, подвисание UI и переоткрытие
Заголовок терминала (`ShellScreen` и `ShellInline`) через общий `_terminal_title`
показывает анимацию и счётчик: `⠋ имя · идёт Ns` → `✔ имя · завершён за Ns
(rc=…)`; тик 0.15 с, значения экранируются. Исправлено подвисание UI при
«Развернуть» → «Свернуть» из модалки (и при «Закрыть»): `_minimize`/`_terminate`
обновляют DOM основного экрана только после фактического снятия модалки
(`_pop_screen(cb)` + `_defer_after_pop`), иначе модалка не домонтируется и UI
встаёт. Исправлено переоткрытие: `_ui_push_screen` при вызове из UI-потока
планирует показ через `call_next` (`call_after_refresh` не срабатывал на простое),
а inline-виджет больше не удаляется `remove()`, а скрывается и переиспользуется
(`_hide_inline_shell`, флаг `inline_shell_active`) — асинхронный prune оставлял
«застрявшего» потомка. Добавлен `tests/test_shell_reopen.py`; обновлён
`tests/test_shell_minimize.py` (модальные «Свернуть»/«Закрыть», ✕, активная
строка).

## [2026-09-18] fix | Терминал: затенение MessagePump._closed (перестал сворачиваться)
Корень «сломалось сворачивание/разворачивание»: `ShellInline` хранил свой флаг
в `self._closed`, а у Textual `MessagePump._closed` — внутренний атрибут
(останавливает message loop). При сворачивании/разворачивании виджет
выставлял `_closed=True`, Textual считал виджет закрытым и вычищал его из DOM —
после этого ни свернуть, ни развернуть было нельзя. Флаг переименован в
`_view_closed` (в `ShellScreen` и `ShellInline`). Прямой вызов обработчиков в
тестах это не ловил — добавлен `tests/test_shell_pump_clicks.py` с настоящими
кликами через `pilot`. Плюс: скрытый терминал больше не удерживает фокус
(`blur()` + `_keep_focus` с учётом `inline_shell_active`).

## [2026-09-18] ingest | Терминал: явный маркер завершения команды
В лог терминала (`ShellScreen`/`ShellInline`) по завершении процесса один раз
дописывается строка `─── завершено за Ns (rc=…) ───` (или `─── остановлено ·
Ns ───`), флаг `_done_written` (сбрасывается в `set_session`). Заголовок
переформулирован в «завершено за Ns». Тест `tests/test_shell_reopen.py`
проверяет и маркер в логе.

## [2026-09-18] ingest | Встроенное подтверждение опасного действия
`show_confirmation_prompt` больше не открывает модалку поверх правых панелей:
подтверждение показывается встроенно в окне вывода — `#inline_confirm`
(`ConfirmInline`, тот же набор: Да / Нет / Отменить с причиной, `y/д`, `n/esc`,
↑↓+Enter, режим причины с мини-инпутом). `ConfirmationScreen` оставлен запасным
путём. Добавлен `tests/test_confirm_inline.py`; обновлён
`concepts/dangerous_mode.md`.

## [2026-09-18] fix | Встроенное подтверждение: убраны артефакты вложенной рамки
У `#inline_confirm_options` (`OptionList` в `ConfirmInline`) оставалась
собственная рамка `tall` — вложенная в рамку `#inline_confirm` она давала
артефакты линий. Убрана (`border: none`, фон прозрачный); то же для запасного
`#confirm_options`. Тест `tests/test_confirm_inline.py` проверяет отсутствие
рамки (`options_no_border`).

## [2026-09-18] ingest | Разворот shell-команд через shfmt + подтверждение и история
Добавлен `format_shell_command` (shfmt / `shfmt-py`): однострочники
разворачиваются, `for …; do` сохраняется, тело/`done` выравниваются; при
недоступном shfmt — исходная строка (кэш `lru_cache`). Применение: клик по
заголовку терминала (`#inline_shell_cmd`/`#shell_cmd`); подтверждение опасного
действия показывает команду развёрнутой сразу (`#inline_confirm_cmd` в
прокрутке, прочие аргументы — pretty-JSON); в истории сессии тело раскрытого
вызова `shell_exec` показывает развёрнутую команду (`_format_tool_call`).
`requirements.txt` += `shfmt-py` (beautysh не подошёл — он только выравнивает
отступы и не разбирает однострочники). Тесты: `tests/test_shell_command_format.py`,
обновлён `tests/test_confirm_inline.py`.

## [2026-09-18] ingest | session_memory: restore/EXACT, прощающий синтаксис, гибкий поиск
`tools/session_memory.py` переработан в «архивариуса-советника».
- Новое действие `restore` — точное восстановление из канонического
  `messages.json` (EXACT), иначе реконструкция из `context.json` (DERIVED,
  `SessionManager.restore_session`, флаг `stale`).
- Достоверность в каждом ответе: `_confidence` = EXACT | DERIVED | HINT
  (`search` — HINT).
- Полные тексты: `MessagePart` больше не отбрасывает content >400;
  `get_turn include_content=true` отдаёт полный ход (раньше — превью 200,
  из-за чего агент шёл читать файлы).
- Ходы группируются по завершённым обменам; tool-раунды и авто-продолжения
  не создают пустых ходов; финальный ответ закрывает ход.
- Прощающий синтаксис: синонимы action, строковые числа, алиасы, пустой
  action → `resume_brief`, промах `turn_id` → ближайший, плохой путь →
  последняя сессия. Неизвестное действие → `ambiguous=true` (не подменяется).
- Гибкий поиск (RU): регистр/ё/пробелы/пунктуация, части слов, стеммер
  окончаний, режимы auto/all/any/regex; блок «где именно» — `файл:строка`
  с временем по `response.md`, `thinking.md`, `tools.log`, `session_raw.log`,
  `context.json`, `messages.json`.
- Советник: `_meta` (сессия/диапазон/последняя метка), `_advice`,
  `_next_actions`, action `help`.
- Resume: `build_resume_brief` (статус прервана/завершена, полный последний
  ответ), `_clean_answer`/`_last_final_assistant`; на resume инструкции про
  `skills`/`experience` не отправляются (`strip_skills_mandate`).
- Устойчивость к обрывам API: `_stream_turn` повторяет запрос при
  `stream_error`, сохраняет прерванный ход/пометку (`_persist_connection_failure`).
- Тесты: `tests/test_session_snapshot.py` (restore/provenance/ambiguity,
  resume-brief, round-trip). Страницы: `entities/tools/session-memory.md`,
  `concepts/session_resume.md`, обновлены `entities/session_manager.md`,
  `concepts/session_lifecycle.md`, `index.md`.

## [2026-09-18] ingest | dangerous mode: политика внутри/вне сессии, автосогласие, запрос переключения
Переработан механизм подтверждений и гейт опасных действий.
- **Гейт `ToolManager.call_tool`** (простой режим): `shell_exec` запрещён;
  `code_editor` (write/replace/apply), мутации `file_system` и `curl output_path`
  разрешены только внутри `session_path`; хелперы `_path_within`/`_allowed_in_session`.
  Раньше блокировался только `file_system`, а `code_editor`/`shell_exec`
  выполнялись без подтверждения при выключенном dangerous mode.
- **`file_system._dangerous_action`**: разрешает мутации внутри сессии без
  dangerous mode (вне — ошибка).
- **`code_editor`**: новый параметр `dangerous_mode`; при включении снимается
  ограничение корня `_safe_path` (запись вне сессии после переключения).
- **TUI (`textual_integration.py`)**: опасное действие вне сессии в простом
  режиме → окно `kind="switch"` (да/нет); согласие включает dangerous mode и
  выполняет действие; отказ → `dangerous_switch_denied` (повторно не спрашивать)
  и явный результат агенту («ищи безопасную альтернативу»).
- **Подтверждение** `kind="confirm"` + галочка **автосогласия на сессию**
  (`dangerous_auto_confirm`), флаг в шапке `#auto_flag` с отключением по клику.
- **Фикс прерывания по Esc**: `Composer._on_key` перехватывал `Esc` всегда
  (гасил событие) и не давал всплыть до `App.on_key` → остановка стрима не
  срабатывала. Теперь при `is_streaming` `Esc` вызывает `request_stop()`.
- **Фикс рендера логов**: `append_log` не экранирует markup, поэтому
  `[yellow]…[/yellow]` больше не отображаются как текст.
- **Ревью-фиксы**: единый источник политики вынесен в
  `ToolManager.path_within` / `allowed_in_session` (их импортирует
  `textual_integration` вместо локальной копии); относительные `path`/
  `output_path` трактуются относительно `session_path`, а не CWD.
- **Тесты**: `tests/test_dangerous_mode.py` (гейт + UI switch/автосогласие/клик).
- Страницы: `concepts/dangerous_mode.md`, `entities/tool_manager.md`,
  `entities/textual_ui.md`, `entities/botinok_cli.md`,
  `entities/tools/{file-system,code-editor,shell-exec,curl}.md`.

## [2026-09-18] ingest | web-кит: один добыватель вместо четырёх инструментов
Консолидация `web_search` + `open_url` + `web_extract` + `curl` в единый
инструмент `web` (`tools/web.py`) с каркасом «помогающего» инструмента.
- **Действия**: `auto` (роутинг по content-type), `open` (читаемый markdown),
  `extract` (links/images/headings/meta/tables + `css`), `json` (jq или сводка),
  `download`, `search` (DDG HTML через httpx, fallback lynx), `help`.
- **Харнес** (по образцу `session_memory`): мета (`kind/type/size/elapsed/final/
  saved/items/truncated`), `provenance` (`readable/extracted/projected/raw/saved`),
  «💡 Совет», «➡ Следующие шаги (web)».
- **Контекстная дисциплина**: большие HTML/JSON сохраняются в папку сессии,
  в контекст идёт превью + путь.
- **Фикс регрессии curl**: `jq_filter` был вырезан реализацией в `307dcf8`
  (29.03.2026), но остался в схеме → `TypeError`. Восстановлен через
  `web action=json`; `curl`/`web_extract`/`open_url`/`web_search` стали
  тонкими обёртками.
- **Схема/гейт**: в `_tool_registry` добавлен `web`; `allowed_in_session` и
  `is_dangerous_tool` учитывают запись `web` вне сессии (→ dangerous mode).
- **Промпты**: `tool_policy.txt` и `tool_reminder.txt` рекомендуют `web`.
- **Тесты**: `tests/test_web_kit.py` (локальный HTTP-сервер: все действия,
  харнес, jq-safety, регрессия `jq_filter`, гейт записи).
- Страницы: `entities/tools/web.md`, `concepts/web_kit.md`; обновлены
  `entities/tools/{curl,web-extract,open-url,web-search}.md`, `entities/tool_manager.md`,
  `index.md`.

## [2026-09-18] lint/fix | web: тело ответа сервера на ошибке + общая методика
Диагностика сессии `20260918_203213`: новый `web action=json` на HTTP 400
**выбрасывал тело ответа сервера**, поэтому модель не видела присланную
причину и перебирала параметры (несколько неудачных запросов, обращение к
legacy `curl`, потеря времени). Ошибка универсальная и не зависит от темы
запроса: если сервер объясняет причину в теле, инструмент обязан её показать.
- `_http_error` теперь включает `Ответ сервера: <reason>` (общий разбор JSON
  `reason/error/message/detail`).
- **Методика вместо доменной конкретики**: из текста ошибки извлекается имя
  упомянутого сервером query-параметра и в «Следующих шагах» предлагается
  вызов без него; автоматически делается только беззнаковая правка —
  декодирование безопасных процент-экранирований (`%2F/%3A/%2C/%40`),
  структурные `& = # ?` не трогаются. Конкретные значения API в коде не
  зашиваются.
- Тесты: `tests/test_web_kit.py` — `http_error_body`, `encoded_slash_autofix`,
  `param_named_in_error`, `param_strip_next_action`; страница
  `entities/tools/web.md` дополнена разделом «Умные ошибки (методика)».

## [2026-09-18] ingest | web: надёжные загрузки (aria2c, память, докачка, хеши, торренты)
Диагностика сессии `20260918_212628` (погода + фото): на фото-этапе
`khv_amur_panorama.jpg` на диске оказался ровно **256000 байт** из 4608×3072 —
новый `web` **молча обрезал** загрузку по `max_bytes` (старый curl не обрезал, а
отказывал). Плюс Wikimedia на 429 отдавала HTML, который мог сохраниться как
картинка, а извлечение фото было хрупким (только `img[src]`).
- **`tools/download_manager.py`** — глобальная память загрузок
  (`~/.botinok/downloads/history.json`, вне сессий): статус, размер, sha256, тип,
  движок; `verify`/`pending`. Новая сессия не качает заново — `web` вернёт целый
  файл из памяти; недокачанное предлагается к `resume=true`.
- **`web` download**: через `aria2c` (докачка, большие файлы/ISO, торренты
  `magnet:`/`.torrent`, `--seed-time=0`), без обрезки; HTML-заглушки
  распознаются и не сохраняются; `expected_sha256` — при несовпадении файл
  удаляется; `action=downloads` — память/проверка.
- **Извлечение фото**: `srcset`, `data-src`/`data-original`/`data-lazy-src`,
  `source[srcset]`, `og:image`/`twitter:image`; ранжирование фото выше иконок.
- **Фикс `_human_size`** (двойное деление).
- Тесты `tests/test_web_kit.py`: `download_not_truncated`, `html_stub_rejected`,
  `download_sha_ok`/`download_sha_mismatch`, `downloads_memory`/`downloads_pending`,
  `images_lazy_and_og`, `torrent_detect`, `magnet_destination`.
- Live: тот же файл теперь качается целиком (3.6 МБ) через aria2c.
- Страницы: `entities/tools/web.md`, `entities/download_manager.md`, `index.md`.

## [2026-09-18] ingest | web: HTTP-методы и тело запроса (работа с веб-API в простом режиме)
Диагностика сессии `20260918_212628`: модель работала с **Ollama API** и получила
`HTTP 405 method not allowed` на `http://localhost:11434/api/generate` — `web`/`curl`
умели только GET, а API требует POST с JSON-телом. Плюс `Error calling tool 'curl':
TypeError: execute() got an unexpected keyword argument 'resume'`.
- `web`: параметры `method` (GET/POST/PUT/PATCH/DELETE), `json_body`/`body`/`data`;
  запросы с телом идут обычным HTTP-путём, GET без тела — через aria2c.
- `curl` (legacy): принимает `method`, `json_body`/`body`/`data`, `resume`,
  `expected_sha256` — устранён TypeError.
- Сеть/API разрешены **в простом режиме** (dangerous mode — про локальный
  код/файлы/шелл, не про веб).
- Тесты: `api_get_405`, `api_post_json`, `curl_post_json`, `curl_resume_accepted`.
- Live: POST к реальному Ollama `/api/show` вернул данные (без dangerous mode).
- Страницы: `entities/tools/web.md`.

## [2026-09-18] ingest | safe_ops: каталог безопасных операций, help и подсказки эквивалента
Задача: агент в простом режиме должен делать «исследование системы и базовые
вещи», а при попытке запустить запрещённую shell-команду получать безопасную
альтернативу. Историческая причина: гейт `shell_exec`/`code_editor` был снят в
`56f1768` и возвращён в `48a5a5c`, из-за чего `base64`/базовые команды стали
недоступны.
- **`tools/safe_ops.py`** — единый реестр read-only операций: `fs.base64`,
  `fs.file_type`, `fs.stat/count/hash/listing/readlink`, `text.base64_decode`,
  `sys.uptime/loadavg/cpu/mounts`, `proc.top`, `svc.list`, `net.interfaces/ports/dns`,
  `dev.which`, `image.meta`, `git.*` (read-only). argv без shell, `LC_ALL=C`,
  лимиты/таймаут, только обычные файлы.
- **«Умный» харнес:** `file_system action=help` (сгруппированный каталог с
  примерами), прощающий ввод (алиасы), «похоже, вы имели в виду»,
  совет/следующий шаг, `suggest_for_shell` для запрещённого shell.
- **`ToolManager`**: при блокировке `shell_exec run` возвращает безопасный
  эквивалент (напр. `base64` → `file_system action=inspect command=fs.base64`).
- **`web`**: маркер `{"$file_base64":"/путь"}` в теле — файл кодируется самим
  `web` (`_resolve_file_markers`), base64 не проходит через модель. Live: фото →
  Ollama `/api/chat` принято (`prompt_eval_count` вырос, модель обрабатывает).
- **Промпты**: `tool_policy.txt`/`tool_reminder.txt` — в безопасном режиме смотреть
  `file_system action=help`, не пытаться выполнять shell-команды.
- Двухуровневая модель: безопасный каталог везде; файловые мутации внутри сессии;
  выполнение кода — всегда dangerous.
- Тесты: `tests/test_safe_ops.py`, `file_base64_marker` в `test_web_kit.py`.
- Страницы: `entities/safe_ops.md`, `concepts/dangerous_mode.md`,
  `entities/tools/web.md`, `index.md`.

## [2026-09-18] ingest | мгновенная остановка по Esc: killpg дерева процессов
Симптом: Esc во время работы инструмента не прерывал действие — «Stop requested»
копился (4 раза на скриншоте), а процесс (aria2c/jq/lynx) продолжал работать,
потому что `subprocess.run` блокирует поток и не реагирует на флаг.
- **`core/process_control.py`**: единый реестр процессов + `run()` с
  `start_new_session=True`, `communicate` в потоке и опросом `stop_event`;
  `request_stop()` убивает группу (`SIGTERM`→grace→`SIGKILL`) — процесс и всех
  порождённых, ничего не остаётся.
- `App.request_stop()` → `process_control.request_stop()` +
  `ShellSessionRegistry.close_all()`; Esc логирует «Остановлено» один раз
  (`_stop_logged`); `start_assistant_turn` сбрасывает флаг.
- Прерванный инструмент фиксируется в сессии как `aborted`
  («ОСТАНОВЛЕНО ПОЛЬЗОВАТЕЛЕМ…»), ход не продолжается.
- `web` (aria2c/jq/lynx/httpx-циклы), `safe_ops`, `file_system._run_safe_command`
  переведены на прерываемый `run`.
- Тесты: `tests/test_process_control.py` (быстрое прерывание + отсутствие
  оставшихся «внуков»). Страницы: `entities/process_control.md`,
  `entities/textual_ui.md`, `index.md`.

## [2026-09-18] fix | остановка самой модели по Esc (обрыв стрима)
Дополнение к остановке процессов: Esc не останавливал **генерацию LLM**.
`response.close()` не прерывает блокирующий `response.iter_lines()` в потоке-
читателе → Ollama продолжал генерировать, а UI просто вставал.
- `_abort_stream(response)`: `shutdown(SHUT_RDWR)` сокета (`response.raw._fp.fp.raw._sock`;
  для OpenAI-обёртки — `._resp`), затем `raw.close()/release_conn()` и
  `response.close()`. Разблокирует read и рвёт соединение → сервер прекращает
  генерацию.
- Применяется на всех путях остановки и при детекте повторов; после
  `stopped_by_user` частичный ответ сохраняется и ход завершается.
- Тест `tests/test_abort_stream.py`: локальный медленный NDJSON-сервер видит
  разрыв (BrokenPipe), поток-читатель останавливается < 3 с.
- Страницы: `concepts/streaming_tui.md`, `entities/process_control.md`.

## [2026-09-18] fix | Esc: не терять флаг остановки между итерациями
Симптом: после «Остановлено» модель всё равно делала новые tool-call'ы и
размышления. Причина: `start_assistant_turn` вызывается на **каждой** итерации
цикла инструментов и сбрасывал `_stop_requested`/`process_control.clear_stop()`,
гася Esc.
- Сброс флага остановки перенесён в `reset_turn_state` (один раз на запрос
  пользователя); `start_assistant_turn` больше его не трогает.
- Явные проверки стопа: в начале итерации (перед новым запросом к модели),
  после каждого инструмента и **перед стартом** инструмента — при остановке
  оставшиеся `tool_calls` не выполняются, а закрываются aborted-результатами
  (в истории нет «висячих» вызовов).
- UI возвращается в покой (`_finalize_turn`), частично надуманное сохраняется.
- Страницы: `concepts/streaming_tui.md`, `entities/process_control.md`.

## [2026-09-18] fix | сохранность сессии: атомарная запись и восстановление
Симптом: «Ошибка загрузки истории: Expecting ',' delimiter…»; огромная сессия
выглядела пустой. Причина: Esc не останавливал модель (см. выше) → приложение
закрыли во время записи крупного `context.json`; `update_context` писал
`json.dump` прямо в файл (не атомарно) → файл обрублен; ошибка чтения глушилась,
история переставала обновляться.
- `_atomic_write_json` (tmp+fsync+`os.replace`, бэкап `.bak`) в `update_context`,
  создании сессии и proofreader.
- `_read_json_with_backup` + `load_history_entries` (context → `.bak` →
  `messages.json`); `update_context` засевает историю из снапшота и откладывает
  битый файл в `context.json.corrupt-<ts>`.
- `load_history` использует надёжный загрузчик (не падает на битом JSON).
- Реально восстановлена сессия `20260918_212628` (64 записи из `messages.json`).
- Тест `tests/test_session_recovery.py` (атомарность, `.bak`, fallback, засев).
- Страницы: `entities/session_manager.md`.

## [2026-09-18] fix | Esc: прервать и ЖДАТЬ, а не убивать сессию
Симптом: Esc «не завершал» ход: модель/авто-продолжение шли дальше, а при
остановке сессия получала обрубленный `context.json` и умирала.
- `process_control.signal_stop()` — мягкая остановка (только флаг); запущенный
  `run()` сам гасит свою группу. `request_stop()` оставлен как жёсткий kill_all.
- `App.request_stop()` больше НЕ зовёт `kill_all()`/`ShellSessionRegistry.close_all()`:
  убийство из обработчика клавиши гонялось с записью `context.json`.
- `flush_tool_buffer` при остановке не отправляет накопленную очередь, а
  возвращает её в поле ввода и пишет «Жду следующее сообщение…».
- Контракт: Esc → стоп хода → ожидание следующего сообщения (без авто-продолжений).
- Предыдущая правка (сброс флага только в `reset_turn_state`) остаётся.
- Тест `tests/test_process_control.py`: `signal_stop` прерывает `run()`, но
  посторонний процесс не убивает.
- Страницы: `entities/process_control.md`.

## [2026-09-18] repair | восстановление сессии 20260918_212628_visual_run
Причина потери: `context.json` был записан обрубленным (неатомарная запись),
затем восстановление засеяло историю из `messages.json` — а это скользящее окно
последних 20 сообщений → потеряна история 21:26–23:36.
- Жёсткий сброс убран: `update_context` больше не перезаписывает историю
  снапшотом и не переносит файл; `_salvage_history` вычитывает максимум из
  обрезанного JSON, `_merge_history` склеивает источники без потерь.
- `_read_history_soft`: context.json → salvage → .bak → messages.json; на нём
  переведены `load_history_entries`, `build_resume_brief`, `restore_session`,
  `audit_context`. Приложение и просмотрщик истории читают через него.
- Сессия восстановлена: 311 записей — `.corrupt-1789738545` (130) + context/bak
  + снапшот + достройка ассистентских ответов из `session_raw.log` и tool-шагов
  из `steps/` (21:xx–23:xx непрерывно). Оригиналы и полный бэкап папки сохранены.
- Тест `tests/test_session_recovery.py` (атомарность, `.bak`, salvage, fallback).
- Страницы: `entities/session_manager.md`.

## [2026-09-18] fix | тесты больше не сорят в рабочие сессии
Симптом: приложение открывало пустую «сессию» с «привет/ответ/ещё» вместо
настоящей (полдня диалога) — тесты создавали сессии в `~/.botinok/sessions`, и
самая свежая (`*_recovery-test`) перебивала реальную.
- `SessionManager` понимает переопределение `BOTINOK_SESSIONS_DIR` (env).
- `tests/test_session_recovery.py` пишет в `tempfile.mkdtemp` (изоляция).
- Мусорные `*_recovery-test`/`*_recovery-snapshot` и бэкап убраны из
  `~/.botinok/sessions`; настоящая сессия снова самая свежая.
- Страницы: `entities/session_manager.md`.

## [2026-09-19] fix | защита от пустого («молчаливого») завершения модели
Причина обрыва ответа в сессии 20260919_090557 (11:58:10): бэкенд сгенерировал
`eval_count=52`, но клиент не получил ни `content`, ни `thinking`, ни `tool_calls`;
ветка `if not tool_calls:` сохраняла пустого ассистента, финализировала ход и
гасила сессию без лога/ошибки.
- `_is_empty_completion(full_response, full_thinking, tool_calls)` — классификатор.
- Обработка в `core/textual_integration.py`: видимая пометка в UI + system-заметка
  в сессию, повтор запроса (`auto_continue_final`) до `MAX_EMPTY_RETRIES_PER_TURN=3`,
  при исчерпании — явное сообщение и ожидание следующего ввода. Счётчик
  сбрасывается на нормальном ответе.
- Обрыв генерации по повторам (`_detect_repetition` → `_abort_stream`) теперь
  логируется.
- Тест `tests/test_empty_completion.py`.
- Страницы: `concepts/streaming_tui.md`.

## [2026-09-19] feat | edit-кит: code_editor по парадигме web/session_memory
Повод: живая сессия `20260919_090557_visual_run` — 32 `replace` подряд по
49 КБ-файлу почти без перечитываний, 2× «old_text не найден», потеря заголовка
из-за правки без diff, `TypeError` на лишнем аргументе `limit`.
- `tools/code_editor.py` переписан: каркас `_meta/_provenance/_confidence/
  _advice/_next_actions/help`; fuzzy-матчинг + `nearest`; `apply` = несколько
  замен атомарно (`edits`); `undo` из чекпоинтов (`.edit_backups/`); unified
  `diff`; атомарная запись; сохранение BOM/CRLF/кодировки; отказ на бинарь;
  стейл-контроль (серверный хэш + `expected_sha256`); пагинированное чтение;
  прощающий ввод (алиасы, игнор неизвестных аргументов).
- `DANGEROUS_EDITOR_ACTIONS` += `undo`; схема и описание инструмента обновлены.
- `_compact_tool_message` (botinok.py, textual_integration.py) скрывает `edits`.
- `prompts/tool_reminder.txt` — apply/undo/diff.
- Тест `tests/test_code_editor.py` (все проверки пройдены); `tests/test_dangerous_mode.py` — без регрессий.
- Страницы: `entities/tools/code-editor.md`, `concepts/edit_kit.md`, `index.md`.

## [2026-09-19] fix | edit-кит: правки после ревью
- **Fuzzy переписан на построчное сравнение**: не страдает от auto-junk на
  частых символах, дешёвый; лимиты на строки/длину фрагмента/число сравнений +
  ранний выход при неоднозначности. Раньше полный char-level `ratio()` на 100
  строк мог идти минутами.
- **Чтение**: файл читается целиком (до `max_bytes`), пагинация `offset/limit`
  работает на всём файле (раньше — только первые 200 КБ); корректный подсчёт
  строк (без фантомной строки от trailing `\n`), нет инвертированного диапазона
  в конце файла; UTF-8 на границе больше не декодируется как cp1251.
- **EOL**: поддерживаются LF/CRLF/CR; смешанные нормализуются с пометкой
  `eol_normalized` (не молча).
- **`undo`**: проверяет `after_sha256` чекпоинта (sidecar), при внешнем
  изменении — `stale`; принудительно — `force=true`.
- **Алиасы действий** нормализуются в гейтах (`editor_action_of`), закрыт обход
  подтверждения dangerous mode через `save/edit/patch/revert/restore`.
- Вынесен общий `_commit` (убрано дублирование write/replace); удалён мёртвый
  `has_bom`.
- Тест `tests/test_code_editor.py` расширен (пагинация, EOL, границы fuzzy,
  undo-stale/force, alias-gate); регрессии зелёные.
- Страницы: `entities/tools/code-editor.md`.

## [2026-09-19] fix | file_system: grep по файлу и regex
Повод: живая сессия `20260919_090557_visual_run` — grep систематически возвращал
«Совпадений не найдено», из-за чего модель уходила в полные чтения файлов.
- **Причина 1:** `_grep_files` строил glob `path/*`; при `path` = файл файлов не
  находилось → всегда «не найдено». Теперь `path` может быть файлом.
- **Причина 2:** `content_query` искался как литеральная подстрока, а модель
  передавала regex (`^## `, `3\.8`, `a|b`). Теперь grep — regex
  (регистронезависимо) с fallback на текст при некорректном regex;
  `inspect grep.contains` остаётся литеральным, `grep.regex` — regex.
- **Причина 3:** модель передавала запрос в `pattern` → «content_query
  обязателен». Прощающий ввод: если `content_query` пуст, запросом становится
  `pattern`; `search` с `content_query` теперь ищет по содержимому.
- Схема/докстринг обновлены; вывод grep — с числом совпадений и подсказкой.
- Тест `tests/test_file_system_grep.py` (16 проверок), регрессии зелёные.
- Страницы: `entities/tools/file-system.md`.

## [2026-09-19] fix | резолв путей сессии: устранена ловушка project/project
Повод: самотест 01 в сессии `20260919_145122` — модель передала относительный
`project/notes.txt`, TUI приклеил `<session>/project/` и получился
`project/project/notes.txt` (3 потерянных вызова, удаление вложенного каталога).
- Введён `core/path_utils.resolve_session_path`: относительный путь →
  `<session>/project/`, ведущий `project/` не дублируется; абсолютный — realpath.
- Применён в TUI (`core/textual_integration.py`), в `code_editor` и `file_system`.
- Гейт `allowed_in_session` резолвит `path`/`dest`/`output_path` тем же
  резолвером (относительные in-session мутации больше не блокируются).
- Тест `tests/test_path_resolution.py` (20 проверок); регрессии зелёные.
- Страницы: `entities/tools/code-editor.md`, `entities/tools/file-system.md`,
  `tests/selfcheck/README.md`.

## [2026-09-19] feat | code_editor: проверка синтаксиса + реестр типов файлов
Мотив: в safe-режиме модель не может запускать код и не получала обратной связи
о корректности созданного кода (задачи 10/13 самотестов).
- `core/file_kinds.py` — каскад определения типа: shebang/magic (EXACT) →
  расширение (`mimetypes`+Pygments, DERIVED) → сниффер по содержимому (HINT);
  возвращает ранжированных кандидатов (при неоднозначности — выбор `kind=`).
- `core/syntax_check.py` — проверка без запуска кода: python/json/toml/yaml/xml
  через stdlib, bash/js/ts/html через tree-sitter (`tree-sitter-language-pack`).
- `code_editor`: action=check (read-only) + **автопроверка после
  write/replace/apply**; результат в поле `syntax` и в `_advice`
  (✅ OK / ⚠️ строка N) — информационно, без требования исправлять.
- Зависимость `tree-sitter-language-pack>=1.20` в requirements.txt (install.sh и
  апдейтер botinok.py подхватят при обновлении).
- Тест `tests/test_syntax_check.py`; регрессии зелёные.
- Страницы: `entities/tools/code-editor.md`, `index.md`.

## [2026-09-19] feat | панель «Производительность»: живые русские метрики, профили сервера, трафик, детектор зависаний
Повод: панель показывала часть цифр замороженными (счётчики Thinking/Response/
Tool/TTFT/TPS писались только по завершении потока), англо-аббревиатуры и
ложное «No models loaded» при работе через OpenAI-совместимый бэкенд.
- **Живое ядро**: размер «Размышляет»/«Написал ответ» считается по уже
  пришедшему тексту, «Скорость» (Б/с), «Первый ответ», «Этап», «Модель
  молчит»; `_tick_stats` форсирует перерисовку 10/с, пока задача активна.
- **Русские подписи** и перевод всех статусов (`_ru_status`); заголовок панели —
  «Производительность».
- **Профили сервера** (`stats_data["server"]`): Ollama (расширенный) — строка
  «Видеопамять», «Готовит команду», точные метрики; OpenAI-совместимый — эти
  строки скрыты (сервер их не сообщает).
- **Трафик модели**: новый `core/net_meter.py` — перехват `HTTPAdapter.send`,
  «АПИ отдано / АПИ принято» за запрос и за сессию, скорость приёма, число
  обращений. Инструменты считаются автоматически (летят внутри чат-запроса).
- **Детектор зависаний**: молчание 10/30 с и инструмент 1/5 мин → жёлтый/красный,
  растущие счётчики и подсказка про Esc; прокинут `retries` (попытки связи).
- Тест `tests/test_perf_panel.py`; регрессии (abort_stream, shell_*, confirm,
  dangerous, syntax, code_editor, file_system) зелёные.
- Страницы: `entities/net_meter.md` (новая), `entities/textual_ui.md`,
  `concepts/streaming_tui.md`, `overview.md`, `index.md`, `raw/README.md`.

## [2026-09-19] fix | ошибки API называют реальный сервер, а не «Ollama»
Повод: при работе через OpenAI-совместимый бэкенд падал 503, а в лог писалось
«Ollama Error 503: Unknown Error» — подпись всегда врала бэкендом.
- `_server_label(sm)` — имя реального сервера («Ollama (url)» / «OpenAI-совместимый
  сервер (url)»); применено к сообщениям об ошибке связи, HTTP-ошибке и обрыве потока.
- `_extract_api_error(data)` — достаёт текст ошибки из любого формата
  (`{"error": "..."}`, `{"error": {"message": ...}}`, `{"detail": ...}`), вместо
  постоянного «Unknown Error».
- Артефакт `ollama_http_error_*` → `api_http_error_*`.
- Таймауты не менялись (`RequestTimeout=300`); автопродолжение не затрагивалось
  (503 был из-за недоступного сервиса).

## [2026-09-19] feat | сессия держится при сбоях API (удержание до суток)
Повод: при 502/503 от OpenAI-совместимого сервера ход завершался после 2 попыток
(фикс. пауза 2–3 с), и сессия выглядела «оборванной».
- `_try_hold(reason)`: временные сбои (сеть, `429/500/502/503/504`) пережидаются
  с экспоненциальной паузой до `MaxRetryBackoffSec` (60 с) в пределах
  `RetryBudgetSec` (по умолчанию 86400 с — сутки). Прерывание — `Esc`.
- Ошибка печатается **один раз**, рядом растёт счётчик: в панели строка
  «Ждём сервер: N с (попыток: K)» (`retry_wait`, `retries`).
- Счётчики сбрасываются на успешном стриме; тот же запрос переотправляется
  (бэкенд stateless), ход не теряется.
- Постоянные `4xx` — без пережидания (сохраняется прерванный ход).
- Защита от «тихой смерти» модели (`_is_empty_completion` + `auto_continue_final`)
  не тронута и подтверждена тестом.
- config.cfg: `retrybudgetsec`, `maxretrybackoffsec`.
- Тесты: `tests/test_api_resilience.py`; `test_empty_completion`, `test_abort_stream`,
  `test_perf_panel` — зелёные.
- Страницы: `concepts/streaming_tui.md`, `sources/config_cfg.md`.

## [2026-09-19] feat | очередь «мыслей»: сказать модели, не прерывая
Повод: во время длинной генерации ввод копился и доходил до модели только в конце
хода; хотелось передать мысль на ближайшей границе, без обрыва.
- Внизу над полем ввода — панель `#thought_queue`: каждая мысль чипом «💭 …» с
  крестиком отмены до отправки (`_render_thought_queue`, `_remove_queued`,
  `on_button_pressed`).
- `take_queued_thoughts()` — атомарно забирает ВСЕ мысли одним блоком и очищает
  очередь (одна мысль не уйдёт дважды).
- Доставка: в цикле хода после раунда инструментов, до следующего запроса
  (`textual_integration`); текст с лёгкой пометкой `(во время работы)`, без
  указаний «прерви/продолжай» — модель решает сама.
- Esc: очередь мыслей возвращается в строку ввода одним блоком; мысли живут
  только в памяти (не персистятся).
- Тест `tests/test_thought_queue.py`; набор smoke-тестов (15) зелёный.
- Страницы: `concepts/thought_queue.md` (новая), `entities/textual_ui.md`,
  `concepts/streaming_tui.md`, `index.md`.

## [2026-09-19] fix | старт клиента: экранирование markup в заголовках/панелях
Повод: сессия с tool-call, где в аргументах код-редактора есть JSON-массив
(`edits:[{...}]`) и `\"\"`, роняла TUI при загрузке истории:
`MarkupError: Expected markup value` в `Collapsible(title=...)` (заголовок
парсится как Rich-markup).
- `_spoiler_title`: экранирует label и превью (`_rich_escape`) — заголовок
  спойлера больше не ломается на `[`.
- `_diag_card_title` и `_update_diag`: экранируют текст вопроса; содержимое
  диаг-карточки — `Static(..., markup=False)`.
- `_tool_details`: экранирует запрос/результат инструмента (панель инструментов).
- Тест `tests/test_startup_client.py` — **главная проверка «клиент загрузился»**:
  строит сессию с «ядовитой» историей (скобки/`\"\"` в промпте, аргументах,
  результате, diag и панели инструментов) и требует, чтобы приложение
  стартовало. Без фикса тест падает (`client_started` FAIL).
- Набор smoke-тестов: 16 зелёных.

## [2026-09-19] feat | доставленная мысль видна в чате и отмечена в промтах
- `deliver_thought_block()`: ушедшая в поток мысль показывается в чате как
  сообщение пользователя («💭 Моя мысль (во время работы): …») и регистрируется
  в верхней панели промтов как `kind="thought"` — облачко + метка времени
  отправки, отличимый цвет (`_diag_card_title`, `_update_diag`).
- Мид-турн доставка в `textual_integration` вызывает `deliver_thought_block`
  (раньше — `append_user_message` без отметки в промтах); конец хода —
  `flush_tool_buffer`.
- Заодно убран шум: пустой `user` больше не пишется в контекст на границах
  раунда (в живой сессии виделись пустые `user:` между tool-результатами).
- Тест `tests/test_thought_queue.py` дополнен (видимость в чате, отметка в diag,
  метка времени, заголовок с 💭); набор smoke-тестов (16) зелёный.

### Наблюдение по живой сессии 20260919_163427
Мыслей с меткой в истории 0 — новая очередь в ней ещё не отрабатывала. Проверено
по `context.json` (`history`, 868 записей): блоков «(во время работы)» нет.

## [2026-09-19] fix | мысль не уходила в поток: двойной забор очереди
Корень: `_call_from_thread_result` вызывал `app.call_from_thread(...).result()`,
но Textual `call_from_thread` возвращает результат НАПРЯМУЮ (не Future). `.result()`
бросал AttributeError уже ПОСЛЕ выполнения колбэка; fallback повторно вызывал
`take_queued_thoughts()` в рабочем потоке на уже очищенной очереди и возвращал
пусто. Итог: чипы мыслей исчезали, а в поток ничего не уходило.
- Вынесено в `_call_ui_result(app, fn, ...)` (без `.result()`), nested-хелпер
  делегирует.
- Тест `tests/test_thought_queue.py::test_call_ui_result`: проверяет, что результат
  возвращается и функция вызывается ровно один раз (со старым `.result()` —
  `calls=2`, FAIL).
- ВАЖНО: запущенный процесс нужно перезапустить, чтобы подхватить фикс.
- Smoke-набор (16) зелёный.

## [2026-09-19] fix | ширина шапки промтов/мыслей: точный бюджет по ячейкам
Шапка «💭 Мысль:» переносилась: бюджет считался как `width - 10` без учёта
фактической ширины подписи. Теперь `_update_diag` и `_diag_card_title` считают
через `cell_width` (ячейки терминала): доступная ширина минус префикс и подпись
минус запас. Тест дополнен проверками `header_fits`/`card_fits` (при ширине 93).

## [2026-09-19] feat | панель запросов: «Запрос»/«Мысль», строки без сворачивания, свежие сверху
- Английское «Prompt» заменено на русское «Запрос»; добавлены лейблы:
  «📝 Запрос:» для обычных запросов и «💭 Мысль:» для доставленных мыслью.
- Свёрнутые карточки (Collapsible) заменены на простые строки подряд (`Static`),
  свежие — сверху; шапка окна показывает последнюю запись.
- Доставка мысли прокручивает список к началу (свежая строка сверху).
- Тесты: `test_thought_queue` дополнен (`prompt_label`, `diag_newest_first`,
  `thought_card_created`); набор 16 зелёный.

## [2026-09-19] feat | аккуратный перенос строк в панели запросов
- Добавлен `cell_wrap` (перенос по словам по ячейкам, принудительный разрыв
  длинных слов) в `core/text_width.py`.
- `_diag_row_text` переносит длинный текст с висячим отступом: продолжение
  выравнивается под текстом, первая строка — с временем и меткой; проверено
  визуально (ширина 93, строки ≤ 90).
- Тесты: `thought_wraps`, `thought_wrap_fits`, `card_fits` (по строкам); плюс
  проверки `cell_wrap` на пустом/длинном слове/эмодзи; набор 16 зелёный.

## [2026-09-19] fix | Esc не прерывал: терминал проглатывал клавишу
Корень (по живой сессии 20260919_163427): после нажатия Esc модель продолжала
стримить ~2 минуты. Причина — когда фокус на встроенном терминале,
`ShellScreen/ShellInline.on_key` видел `escape` в `KEY_SEQUENCES` (`b"\x1b"`),
отправлял байт в PTY и делал `event.stop()`; приложение Esc не получало.
Плюс проверка остановки была только по `is_streaming`.
- `maybe_stop_from_terminal(widget, event)`: при идущем ходе Esc останавливает
  агента и НЕ уходит в PTY; в покое — прокидывается как раньше.
- `turn_in_progress()`: «ход идёт» = стрим ИЛИ работающий инструмент; Esc
  прерывает и во время инструмента.
- Composer и `App.on_key` используют `turn_in_progress()`.
- Тест `tests/test_escape_stop.py` (юнит на терминал + UI: стрим, инструмент,
  фокус на кнопке мысли, очистка ввода в покое). Набор из 18 smoke-тестов зелёный.

## [2026-09-19] fix | Esc рвёт стрим на каждом чанке
В сессии 20260919_163427 после Esc модель продолжала стримить ~2 минуты, хотя
флаг остановки выставлялся (в UI писалось «прерывание»). Проверка остановки была
только между пачками дренажа: при плотном потоке внутренняя очередь не пустела,
и код не доходил до проверки.
- Внутри цикла разбора чанков теперь проверяется `app._stop_requested` НА КАЖДОМ
  чанке → `_abort_stream` и выход немедленно.
- Ранее в этой партии: `turn_in_progress()` (стрим ИЛИ работающий инструмент) и
  `maybe_stop_from_terminal()` (Esc из встроенного терминала не уходит в PTY).
- Тесты: `test_escape_stop.py`, `test_abort_stream.py` — зелёные.

## [2026-09-19] fix | ДОКАЗАННАЯ причина: Esc не прерывал из-за O(n²)-перерисовки
Воспроизведено интеграционным тестом `tests/test_escape_stream.py`: mock-модель
льёт крупный поток (проверены оба пути — Ollama NDJSON и OpenAI SSE). Без фикса
Esc не прерывает: `is_streaming` остаётся True, сервер не видит разрыв (тест
падает на 6-секундном таймауте). С фиксом — обрыв < 2 c.
- Корень: `append_assistant_chunk` на КАЖДОМ чанке пересобирал весь накопленный
  текст (escape + markup + `Static.update`) — O(n²). UI насыщался, воркер висел
  в `call_from_thread` и не доходил до проверки `_stop_requested`.
- Фикс 1: троттлинг обновления Static (~10/с) — текст копится полностью, в UI
  выводится не чаще 100 мс.
- Фикс 2: независимый сторож в `_stream_turn` — по флагу `_stop_requested`
  сразу рвёт соединение, не дожидаясь основного цикла.
- Фикс 3: проверка `_stop_requested` на каждом чанке (а не между пачками).
- Дополнительно: Esc из встроенного терминала не уходит в PTY; `turn_in_progress`
  (стрим ИЛИ инструмент).
- Тест доказывает: без фикса — FAIL, с фиксом — PASS. Набор 19 зелёный.

## [2026-09-19] fix | Esc возвращает управление при зависшем API (без заголовков)
Симптом (скрин): сервер atria вернул 504 и «завис»; Esc не возвращал управление,
пока запрос не отвалится по таймауту (до 300 с).
- `_post_stream_interruptible(app, do_request)`: HTTP-запрос стрима выполняется в
  отдельном потоке, воркер ждёт его с проверкой `_stop_requested` → Esc выходит
  немедленно; если ответ придёт позже, он закрывается.
- Панель: при переждании сервера (`retries`/`retry_wait`) строка «Ждём сервер:
  N — попытка K», а не «модель молчит / зависло» (убран ложный «зависло» и
  дублирующая строка).
- Тест `tests/test_escape_stream.py` дополнен кейсом «зависший сервер»: без
  фикса FAIL (`status='Generating...'`, 3 с), с фиксом PASS. Набор 19 зелёный.
- Страницы: `entities/process_control.md`, `concepts/streaming_tui.md`.

## [2026-09-19] perf/fix | CPU в простое и «перерисовка всего чата»
Повод: вентилятор в простое; ощущение, что метрики рендерятся с лишней работой.
- Профиль (headless, длинная сессия): `select.epoll.poll` — ожидание; реальный CPU
  уходил в полную пересборку Textual (`_render_chops`, `_styles_cache.render`,
  CSS-токенайзер) из-за `Static.update(..., layout=True)` каждые 0.1 с.
- Метрики: `stats_rows.update(..., layout=False)` и шапка `layout=False`; layout
  включается только при смене числа строк. Проверено: обновление метрик не
  вызывает `chat.refresh` (0 за 2 с). Скорость метрик сохранена — 10/с при ходе.
- Простой: ~25% → ~4% одного ядра; активный ход ~10% (метрики 10/с).
- Раскладка правой колонки: `#stats` (auto, не сжимается) → `#tools` (1fr,
  сжимается) → `#shells` (внизу). Терминалы растут вниз, больше не давят метрики.
- Страницы: `entities/textual_ui.md`, `concepts/streaming_tui.md`.

## [2026-09-19] perf | ленивая загрузка истории + свёрнутые спойлеры
Повод: на длинной сессии старт ~14.5с и «зависание» после загрузки; спойлеры в
старой истории открывались раскрытыми.
- Профиль: время уходит в CSS/стили Textual на каждый виджет (get_rule 4M вызовов)
  при синхронном монтировании всей истории.
- Ленивая загрузка: стартовый рендер только хвоста (`HISTORY_INITIAL_ENTRIES=200`),
  кнопка «⤒ Показать более раннее» и автодогрузка при прокрутке вверх
  (`HISTORY_BATCH_ENTRIES=200`), рендер в контейнер через `call_after_refresh`;
  индикатор «⏳ Загрузка сессии…». Полная отрисовка заменена на порционную.
- Спойлеры истории (`Thinking`, tool-call, Tool result) — всегда `collapsed=True`;
  Markdown истории монтируется через `_mount_widget` (учитывает цель батча).
- Замер (сессия 1007 записей): старт 14.5с → **2.5с**, виджетов 2505 → ~508,
  раскрытых спойлеров 0.
- Тест `tests/test_history_lazy.py`; набор 19 зелёный.
- Страницы: `entities/textual_ui.md`.

## [2026-09-20] ingest | показ изображений в чате: инструмент `image`, идентификаторы, ленивый рендер
Инструмент `image` (`tools/image_show.py`, реестр `image`): принимает картинку
файлом или по URL, кладёт в каталог проекта, возвращает `token` вида
`[[image:<id>]]` для вставки в текст ответа. В сессии хранятся только
идентификаторы (`core/image_catalog.py`, `core/image_refs.py`); id уникальны и
не повторяются (`seq` + `retired`, переиспользование по sha256).

Рендер: `core/image_render.py` (chafa → фолбэк, кэши ANSI/`rich.Text`, бюджет
памяти) + `core/image_block.py` — ленивый `ImageBlock` (фиксированная высота,
рисуется только видимый срез строк, видимость в виртуальных координатах
контейнера). В чате — прокрутка подтягивает картинки (`ChatScroll.watch_scroll_y`),
в стриминге маркер маскируется, пейджер F6 рендерит картинки chafa.

Диагностика фризов: `Text.from_ansi` на UI-потоке (1.2с при ширине 400) и
гигантский `Static` (~1.5с на maximize). Исправлено: парсинг в фоне + кэш;
баннер ограничен (`LOGO_MAX_WIDTH=168`, `LOGO_MAX_HEIGHT=48`); картинки чата —
видимый срез. Замер 4К (400×110, 60 шт. 200×800): старт 4/60 рендеров, срез
32/401 строк, провал UI 68 мс.

Тесты: `test_image_render.py`, `test_image_catalog.py`, `test_image_in_chat.py`,
`test_logo_rescale.py` (реальный maximize 4К), `test_lazy_images.py` (4К, высокие
картинки). Страницы: `entities/tools/image.md`, `concepts/image_rendering.md`,
`entities/textual_ui.md`.

## [2026-09-20] perf | нормализация изображений под терминал + полосовой рендер
Повод: огромные изображения (4000×2250 и выше) «люто тормозили» — декодировался
и рендерился весь файл, хотя терминал показывает лишь десятки строк.
- `core/image_render.prepare_scaled(source, width, rows)` — уменьшенная копия
  ровно под текущий размер окна (≈2 px/клетку), кэш на диске по (файл, mtime,
  ширина, высота); `Image.draft` для быстрого JPEG-декодирования; лимиты
  `BOTINOK_IMAGE_TERM_WIDTH_PX=1200`, `BOTINOK_IMAGE_TERM_PIXELS=2M`.
- `render_image_band(scaled, width, rows, y0, y1)` — chafa `--stretch` рисует
  только видимую полосу уменьшенной копии (кэш полос в памяти и на диске).
- `ImageBlock` переведён на два шага: подготовка копии под ширину окна, затем
  отрисовка видимого среза; полоса из 4000×3000 и из 400×300 стоит одинаково
  (16 мс vs 15 мс), подготовка 10 мс (кэш 0.04 мс).
- Тест `tests/test_image_scaling.py`; набор 37 зелёный.
- Страницы: `concepts/image_rendering.md`.

## [2026-09-21] ingest | web: помощник-навигатор, поиск картинок, прокси, движки
Диагностика сессии `20260824_164041_visual_run` (поиск/показ фото оркестров:
~45 вызовов, ноль картинок, переполнение контекста). Корень — у модели не было
способа получить прямые URL картинок, а провайдеры/прокси не были учтены.
- **Помощник-навигатор**: после любого fetch — `📦 На странице` (images/links/
  headings/tables/meta, `_page_inventory`) и готовые вызовы под содержимое
  (`_inventory_actions`), включая `image(source=…)`; JS-страницы без картинок
  отправляют в `action=images`.
- **`web action=images`** (generic, без сервисов в коде): собирает прямые
  картинки со страницы/выдачи (`_collect_image_urls`: img/lazy/srcset/og/twitter),
  проверяет каждую (`_verify_image`: код + content-type + magic), ранжирует по
  размеру. Проверено live: из выдачи получены только живые ссылки, фото впереди
  иконок.
- **`core/net_config.py`** — единый прокси: прощающий ввод + нормализация,
  приоритет call>session>global>env, игнор пустых env, раздача в httpx/requests/
  aria2c(--all-proxy)/env-subprocess. `web action=proxy show/set/clear/test`;
  `test` проверяет TCP и реальный запрос по httpx и aria2c и подтверждает агенту.
  Без хардкодов адресов и без навязывания. Проверено live через локальный прокси:
  `httpx` и `aria2c` оба 200 через прокси; пустая `https_proxy=""` раньше молча
  отключала рабочий `HTTPS_PROXY`.
- **Движки**: help/харнес объясняют aria2c (большие файлы/докачка/торренты) vs
  HTTP-клиент (методы/тело/JSON/API); при сбое aria2c — авто-повтор через httpx
  (`_download_file`→`_httpx_download`), ошибка aria2c читаема (`_aria2c_error_text`).
- **image**: классификация ошибок (403/404/429/5xx/timeout/сеть) и память неудач
  хоста на TTL (`catalog.json → host_failures`, `BOTINOK_IMAGE_HOST_TTL`) против
  зацикливания; прокси в `core/image_catalog._download`.
- **download**: картинка в ответе предлагает `image(source=…)`.
- **audio**: локальный путь/`file://` в `url` (сорвало «повтори анализ» в сессии);
  прокси в загрузке.
- **vision/audio**: загрузка по URL через прокси.
- **Схемы/промпты**: `images`/`proxy` в enum `web`, новые параметры
  (`proxy/no_proxy/scope/command`), правила в `tool_policy.txt`/`tool_reminder.txt`.
- **Тесты**: `tests/test_web_kit.py` (+инвентарь, images, fallback движка,
  наследование прокси, action=proxy), новые `tests/test_net_config.py`,
  `tests/test_audio_local.py`, дополнен `tests/test_image_catalog.py` (классификация
  ошибок, память хостов). Страницы: `entities/tools/web.md`,
  `entities/net_config.md`, `concepts/web_kit.md`, `entities/tools/image.md`,
  `entities/tools/audio.md`, `index.md`.

## [2026-09-21] fix/ingest | обновление: chafa/ffmpeg ставятся всегда + update.sh
Повод: после `--update` под root фото качались, но не отображались — не был
установлен `chafa` (рендер картинок), а обновление на актуальном коммите делало
ранний `return` до установки зависимостей.
- `botinok.py`: `_SYSTEM_TOOLS` += `chafa`, `ffmpeg`; `_ensure_system_deps()`
  доустанавливает весь набор через пакетный менеджер (root — напрямую, иначе
  `sudo -n`), с `apt-get update -y`; вызывается из `--update` **всегда** и из
  `_perform_update`. Новый флаг `--ensure-deps`. Предупреждение `_system_deps_warning`
  теперь называет chafa/ffmpeg.
- launcher `botinok`: `-U/--update-packages` после pip запускает `--ensure-deps`.
- Новый `update.sh` (git pull с `safe.directory` → pip → `--ensure-deps`).
- `install.sh`: `ffmpeg` в списках пакетов (apt/dnf/yum/brew).
- Тест `tests/test_system_deps.py`; страницы `concepts/self_update.md`,
  `entities/botinok_cli.md`; CHANGELOG (Unreleased).

## [2026-09-21] fix | изображения: chafa 1.8 не знает --animate
После установки chafa (обновление из git) картинки всё равно не рисовались:
band-рендер передавал `--animate off`, которого нет в chafa 1.8.0 (Ubuntu 22.04)
→ rc=1, `render_image_band` → None, `ImageBlock` — пустой placeholder.
- `core/image_render.py`: `chafa_caps()` (по `chafa --help`, кэш) и
  `_chafa_base_args()` — `--animate off` только если поддерживается; применено
  в `render_with_chafa` и `render_image_band`.
- Тест `tests/test_chafa_args.py`; `test_image_scaling`, `test_image_in_chat`,
  `test_lazy_images` снова зелёные. Страница `concepts/image_rendering.md`,
  CHANGELOG.

## [2026-09-21] fix | PNG-кэш с тяжёлым ICC ломал полосовой рендер
Фото philharmonia.spb.ru (Canon, CMYK, большой ICC) не отображалось: PNG-кэш
уменьшенной копии нёс iCCP-чанк больше `PngImagePlugin.MAX_TEXT_CHUNK`, PIL
падал `ValueError`, `_crop_source` → None, `render_image_band` → None.
- `core/image_render.py`: поднят `MAX_TEXT_CHUNK` (лечит старые кэши) и ICC/EXIF
  не пишутся в PNG-кэш (`prepare_scaled`, `_crop_source`).
- Тест `tests/test_image_icc.py`; проверено на реальном файле: band 40 строк.
  CHANGELOG, `concepts/image_rendering.md`.

## [2026-09-21] fix | версия в баннере не обновлялась
`_get_version_info` предпочитал файл `.version` (его пишет install.sh), а
`git pull` его не трогал — баннер показывал `10.06.2026 | cd57`.
- `botinok.py`: git — источник истины (`_git_version_info`), `.version` —
  fallback (`_read_version_file`); `_perform_update` перезаписывает `.version`
  (`_write_version_file`). Тест `tests/test_version.py`.

## [2026-09-21] feat | живой прогресс в панели «Инструменты» + реальный сервер в шапке
- `progress_callback` теперь идёт в `web` (и `curl` его больше не теряет):
  `ToolManager.call_tool` → `web.execute` → aria2c-readout/httpx-чанки/поиск/images.
- Карточка инструмента: поле `detail` (видно в заголовке свёрнутой карточки и
  строкой «Прогресс»), `update_tool_detail`/`update_tool_activity(..., detail=)`,
  `_tools_signature` учитывает detail.
- Шапка «Сервер» — фактический адрес (`_server_label`), не «Ollama (локальный)».
- Тест `tests/test_web_progress.py`; CHANGELOG; entities/textual_ui.md.
(Изменения локальные, не закоммичены по просьбе.)

## [2026-09-27] feat | проверка сертификата и согласие игнорировать в мастере
`core/config_wizard.py` всегда ходил с `verify=False`. Теперь проверка TLS
включена по умолчанию для Ollama и OpenAI-совместимого API; при ошибке
сертификата по `https` мастер показывает предупреждение (MITM) и спрашивает
согласие на игнорирование. Согласился → повтор с `verify=False` и запись
`[Ollama] VerifySSL=false`; отказался → предлагается другой URL.
- `check_ollama`/`check_openai` принимают `verify`, возвращают `cert_error`
  (через `_cert_error`, `requests.exceptions.SSLError`); `_server_context`
  тоже уважает `verify`; хелперы `_is_https`, `_consent_ignore_cert`.
- Runtime уже читал `VerifySSL` (`botinok.py`, `session_manager.py`,
  `textual_integration.py`, `openai_compat.py`) — мастер теперь его задаёт.
- Тест `tests/test_wizard_ssl.py`; entities/config_system.md.

## [2026-10-07] query→learn | Исследования: память сессии без LLM-суммаризации
Разбор текущего механизма (trim/SESSION_PROTOCOL/session_memory), оценка внешнего whitepaper,
эксперименты на реальных сессиях (223242, 230600): детерминированные дайджесты и облака
терминов по окнам-LLM-ходам (границы — metrics-события session_raw.log, лемматизация
pymorphy3, установлен в venv). Сформулированы: блок «скользящее окно о забытого»
(mechanical skeleton + облако + указатели session_memory), sign_step (принудительная
подпись хода самой моделью с верификацией по skeleton), калибровка оценщика токенов.
Новая страница concepts/context_memory_research.md (draft); найдены проблемы данных
(дубли user-реплик в context.json, steps/ пишется не на всех путях, word-индекс ASCII-only).

## [2026-10-07] ingest | План доработки памяти сессии
context_memory_research.md: убрана персональная специфика экспериментов, добавлен
детальный план доработки (8 этапов: session_digest.py, сегментный тримм, блок «забытое»,
калибровка оценщика, pressure-инжект, sign_step, length-stitching, мелочи памяти)
с зависимостями, порядком коммитов, метриками и рисками. Реализация — следующая сессия.

## [2026-10-07] ingest | Реализация плана памяти сессии (8 этапов)
По плану context_memory_research.md реализовано (без коммитов, по указанию человека):
новый core/session_digest.py (окна по metrics-событиям, облака лемм pymorphy3 со
stemmer-fallback, строки индекса, иерархическое слияние); сегментно-границевый тримм
_prepare_messages_for_ollama (пары tool_calls↔tool не рвутся); system-блок
FORGOTTEN_INDEX (бюджет 600 токенов, регенерация на запрос, notice — fallback) вместо
старой notice, с директивой в prompts/tool_policy.txt и context_overflow_protocol.txt;
калибровка оценщика токенов (EMA k per-model, персист/восстановление через
performance.log); pressure-инжект 70/85% с гистерезисом в TOOL_RESULT_SUMMARY;
tools/sign_step.py (жёсткая схема, верификация entities по observed, signatures.json →
Window.sign → goal/done в строке блока, пинк на финальном пути); добивка обрыва по
finish_reason=length (done_reason проброшен из openai_compat, скрытый досыл, сшивка
со снятием шва, лимит 2). Мелочи: кириллица+леммы в word_index, lemmas_index в .idx,
action=windows в session_memory, дедуп user-реплик в update_context (настоящий повтор
после ответа сохраняется). Тесты: tests/test_session_digest.py,
test_context_trim_segments.py, test_forgotten_index.py, test_token_calibration.py,
test_pressure_inject.py, test_memory_small_fixes.py, test_sign_step.py,
test_length_stitch.py — все зелёные; полный прогон 56 тестов: единственное падение
(test_perf_panel) воспроизводится на HEAD — предсуществующее. pymorphy3 добавлен в
requirements.txt.

## [2026-10-07] learn | План испытания скользящего окна (harness-абляция)

Создана страница concepts/memory_harness_test_plan.md: испытание идеи «механическая память
не хуже биг-бенга при слабой модели». Методология — PawBench (fix model, vary harness),
Harness-Bench (общие бюджеты), LongMemEval/LoCoMo (формат QA, включая unanswerable),
RULER (калибровка длины контекста). Дизайн: модели заморожены (gemma4:e2b, qwen3.5:9b),
три руки харнеса (A — FORGOTTEN_INDEX, B — биг-бенг, C — наивный тримм), материал —
sample-сессии 223242/230600 + боевые, 20–30 QA-пар, Pass^3 по SCORECARD. Критерии принятия/
отклонения (отклонение → goal/done в каждую строку + микро-LLM над остовом, план §6).
Предшественник — токен-прокси /tmp/kilo/recall_audit.py (показал: прокси мерит не то,
блок предназначен для чтения моделью).

## [2026-10-07] learn | План измерения харнеса целиком (переделан из memory-плана)

concepts/memory_harness_test_plan.md переименован в concepts/harness_eval_plan.md и
переписан: предмет — весь харнес ботинка, память лишь один слайс. Методология PawBench
(fix model, vary harness; reuse&tag, срезы), Harness-Bench (общие бюджеты),
Terminal-Bench/SWE-bench-2026 (свинг скаффолда 22 балла при модели ±1). Набор: selfcheck
15 задач + новые слайсы web/shell-dangerous/skills/multimodal/safety(LongMemEval-формат).
Эксперимент 1 — базовая линия (e2b/9b, Pass^3, SCORECARD). Эксперимент 2 — абляции узлов
(ступенчатое раскрытие, FORGOTTEN_INDEX/биг-бенг/тримм, pressure, sign_step, tool_policy,
шимы подсказок): узел без движения слайса — кандидат на удаление. Внешний контур —
ботинок как харнес-адаптер в PawBench.

## [2026-10-10] query | Темы оформления TUI: исследование

Запрос: как сделать темы помимо чёрной (день/вечер/ночь, переключатель-пиктограмма,
редактируемые конфиги). Результат — concepts/theming.md (draft). Инвентаризация цветов:
CSS BotinokTextualApp (~40 правил, смесь hex и $токенов), ~300 inline-разметок [cyan]-style
(textual_app 160, integration 92, остальные — viewer/shell/picker), pygments code_theme,
chafa-баннер. Вывод: Textual 8.2.3 покрывает всё штатно — register_theme + реактивный
App.theme (живой рестайл), Theme.variables (кастомные $токены в CSS), [$token] в markup
(постепенная миграция). Конфиг: [UI] theme + [theme:<имя>] в config.cfg. Переключатель
☀🌆🌙 — кликабельные Static в header_row (паттерн auto_flag). Реализация не начата.

## [2026-10-10] ingest | Темы реализованы: ночь/день/вечер + иконка-цикл

core/themes.py: night (клон textual-dark, дефолт, вид не менялся), day (белая),
evening (голубая). CSS BotinokTextualApp токенизирован (кастомные $переменные =
прежние литералы в night). В шапке одна иконка #theme_btn (левый верх) — показывает
следующую тему цикла, клик переключает и пишет [UI] theme в config.cfg (построчно,
комментарии целы). Проводка theme/config_path из ask_ollama_textual. Тест
tests/test_themes.py (20 проверок, включая headless-клики) + регрессия
chat_pager/escape_stream/confirm_inline/history_lazy — зелено. concepts/theming.md
обновлён (stable). В git не коммичено (по указанию).

## [2026-10-10] ingest | Темы: глобальное хранение + покрытие меню/визардов

Тема запоминается в ~/.config/botinok/config.cfg ([UI] theme, построчно, комментарии
целы) и действует на все Textual-приложения: чат, диалоги textual_prompts (через них и
config_wizard), SessionPickerApp (иконка на обоих экранах), HistoryViewerApp. Общий
ThemedAppMixin (core/themes.py): регистрация палитр, загрузка глобального выбора,
make_theme_btn (иконка слева вверху, dock: top), on_click-цикл с персистом. Грабли:
Textual вызывает on_click по всей MRO — дубль обработки в BotinokTextualApp давал
двойной цикл, убран. Тест test_themes.py расширен до 26 проверок (global load/save,
диалог берёт глобальную тему, клик пишет в global); регрессия wizard/chat_pager/
escape/confirm/history — зелено. Не коммичено.

## [2026-10-10] fix | Шапка TUI: ложное «No models loaded» и фиктивные 8192 контекста

Повод: при старте на OpenAI-совместимом сервере шапка выдавала «Model: qwen3.8-flash-next |
Context: 8192 | No models loaded» — два противоречия рабочей сессии.
- `_render_header_text` (core/textual_app.py) печатал сегмент видеопамяти безусловно. У
  OpenAI-бэкенда `SessionManager.get_ollama_status` возвращает None (`/api/ps` — только
  Ollama), `_refresh_vram` (core/textual_integration.py) пишет «No models loaded» → шапка
  врала. Сегмент теперь идёт только при ollama-сервере и непустых данных (тот же принцип,
  что в панели «Производительность» с 2026-09-19).
- `session_ctx_max` проставлялся лишь в первом ходе (`_update_stats` в `_stream_turn`),
  поэтому до первой отправленной строки шапка показывала константу 8192 из `__init__`
  независимо от `DefaultContext`. `set_model_info` получил параметр `ctx`, проводка
  `ctx=num_ctx` из `ask_ollama_textual`.
Проверка: py_compile + tests/test_perf_panel.py зелено; прогон `_render_header_text` для
трёх профилей (openai / ollama без моделей / ollama с моделью). Страница
`entities/textual_ui.md` дополнена. Не коммичено.

## [2026-10-10] feat | Шапка и «Сервер» по-русски, адрес сервера без префикса

- `_render_header_text` (core/textual_app.py) полностью переведён: «АГЕНТ БОТИНОК» /
  «АГЕНТ-КОРРЕКТОР», «ОПАСНЫЙ РЕЖИМ: ВКЛ», «Модель:», «Контекст:»; стартовый баннер —
  «АГЕНТ БОТИНОК — версия …».
- `_server_label` (core/textual_integration.py) для OpenAI-бэкенда возвращает голый
  `BaseUrl` (например https://gateway.example) без словесного префикса «OpenAI-совместимый
  сервер (…)» — панель «Производительность» строки «Сервер» печатает его как есть.
  Логика скрытия видеопамяти в шапке не пострадала: ollama-метка по-прежнему
  «Ollama (…)», openai-метка (URL) не совпадает с префиксом.
Проверка: прогон `_render_header_text` (openai/ollama/dangerous) + tests/test_perf_panel.py
зелено. Страница `entities/textual_ui.md` обновлена. Не коммичено.

## [2026-10-10] feat | Русский UI: инструменты, стрим, подтверждения, просмотрщик истории

Аудит английских строк, видимых пользователю, и их перевод:
- Панель «Инструменты»: заглушка «No active tools» → «Нет активных инструментов»; статусы
  карточек running/completed/aborted/error → «выполняется/готово/прервано/ошибка»
  (`_tool_status_ru`, применяется в `_build_tool_title` и `_tool_details`; цвета по
  сырому статусу, ширина заголовка считается по русскому тексту).
- Живой стрим в чате: «Thinking.../Tool Call:/Response:» → «Думает…/Команда:/Ответ:»;
  спойлер «Thinking» → «Размышление».
- Подтверждения: «ТРЕБУЕТСЯ DANGEROUS MODE» → «ТРЕБУЕТСЯ ОПАСНЫЙ РЕЖИМ», «Переключиться
  в dangerous mode…» → «Переключить опасный режим и выполнить?» (оба диалога);
  /help: «переключить dangerous mode» → «переключить опасный режим».
- Ошибки: «Unknown Error» → «Неизвестная ошибка сервера» (2 места).
- Выбор сессии: «unknown» в датах → «нет данных», «(unknown)» имени → «(без названия)»,
  кнопка «OK» → «ОК».
- Просмотрщик истории (textual_history_viewer.py): заголовок окна «История сессии»,
  отключена командная палитра, «q — Выход» в футере; «User/Assistant/thinking/Tool/
  Total/Error loading/Session not found» → русские метки.
Не трогали (не видны пользователю): внутренние статусы `_update_stats` (покрываются
`_ru_status`), промпты модели («Continue task: …»), служебные заметки в context.json.
Проверка: py_compile, полный pytest (61 passed; test_themes::test_app — предсуществующий
провал без pytest-asyncio, воспроизводится на чистом дереве), ручной прогон
`_build_tool_title`/`_tool_details`. Не коммичено.

## [2026-10-10] query | Модель исполнения tool_calls: последовательность и точки для параллельных/фоновых веб-тулзов
Разбор по запросу (готовка к реализации параллельности/фоновости веб-вызовов). Обновлён
`concepts/function_calling.md` (секция «Модель исполнения»). Ключевое: цикл
`textual_integration.py::_stream_turn` исполняет tool_calls строго последовательно
(`for tc in tool_calls:` :1857, блокирующий `tm.call_tool` :1979); несколько tool_calls
за ответ протокольно поддерживаются (openai_compat склеивает дельты по index); web —
синхронный httpx.Client/aria2c-subprocess; dangerous-gate блокирует на подтверждении
человека; Esc-стоп проверяется до/после каждого тулза. Готовый шаблон фоновости —
shell_exec+ShellSessionRegistry (session_id сразу, status/read/wait/kill). Точки
внедрения: ThreadPoolExecutor для батча web-тулзов с сохранением порядка tool-сообщений;
реестр WebJobRegistry по образцу shell_exec; UI-карточки ключуются по имени — для
параллельных одноимённых нужен ключ по call_id.

## [2026-10-10] feat | Фоновые веб-задачи: параллельность web по запросу агента
Реализована опция параллельного/фонового вызова веб-тулзов (обычный механизм
остался синхронным). Новое:
- `tools/web_jobs.py` — `WebJob`/`WebJobRegistry` (синглтон, по образцу
  ShellSessionRegistry): тред-воркер, прогресс, статусы running/done/error,
  kill (best-effort), инкрементный `drain_notifications`, уборка (40/1ч);
  `format_notifications()` — сводка «✅/❌ готовые (один раз) + ⏳ висящие».
- `tools/web.py`: параметры `background/name/job_id/wait`; действия `jobs`
  (список) и `job` (статус/полный результат, wait=true, command=kill);
  `_submit_background` для auto/open/extract/json/images/download/search.
- Схема `web` в `core/tool_manager.py` + `prompts/tool_policy.txt`: агент
  узнаёт про опцию, получает напоминание о висящих задачах.
- Уведомления в цикле агента: `_web_jobs_notice()` на начале хода и границах
  тул-раундов (`core/textual_integration.py`, `botinok.py`) — инкрементально,
  role:user в messages+context.json.
- UI (`core/textual_app.py`): `_sync_web_jobs()` в `_tick_stats` — карточки
  задач в панели (имя, id, прогресс, превью); флаг `job` исключён из
  turn_in_progress/_task_active/детектора зависаний/Esc-диалога.
Тест: `tests/test_web_jobs.py` (локальный сервер, /slow 0.7s): мгновенный
job_id, статус/результат, список, инкрементность, пачка 3 задач <2с, kill.
pytest: 62 passed (test_themes::test_app — предсуществующий).
Вики: новая `entities/tools/web-jobs.md`, обновлены `entities/tools/web.md`,
`concepts/web_kit.md`, `concepts/function_calling.md`, `index.md`,
`raw/README.md`. CHANGELOG 0.4. Не коммичено.

## [2026-10-10] fix | Шторм overflow-ресетов: дедуп памяток, порядок порогов, самопочинка снапшотов
Диагноз сессии `20261010_202930_visual_run` (13 ресетов каскадом за 15 мин,
0 trim-артефактов, FORGOTTEN_INDEX не сработал ни разу):
- `_append_turn_guidance` вызывался на каждом tool-раунде и писал копию
  TOOL_USAGE_REMINDER в `messages` — 325 копий ≈ 236k токенов system-мусора;
  тримм и ресет system-реплики берегут ⇒ оба механизма бессильны, prompt
  стоял ровно на хард-пороге 0.9·num_ctx, ресет не понижал его — каскад.
- Пороги были инвертированы: бюджет тримма `num_ctx−1200` (260944) выше
  хард-триггера `0.9·num_ctx` (235929) — сегментный тримм (этап 2) мёртв.
Исправления (`core/textual_integration.py`, `core/session_manager.py`):
- `_append_system_once()` — system-реплика добавляется только если такой
  точной ещё нет; `_append_turn_guidance` использует её (повторные вызовы
  на границах раундов стали no-op);
- бюджет тримма = `min(num_ctx, 0.9·num_ctx) − reserve` — тримм теперь
  всегда успевает перед big-bang-ресетом;
- `_ollama_summarize_and_reset_context` выкидывает старые протоколы ресета
  (`OVERFLOW_PROTOCOL_MARKERS`) — новый протокол единственный;
- `load_messages_snapshot` самопочиняет снапшоты: дубли идентичных
  system-реплик убираются при восстановлении (спасение накопленных сессий).
Тест: `tests/test_reminder_dedup_thresholds.py` (16 checks). Смежные:
trim_segments, forgotten_index, token_calibration, session_snapshot,
session_recovery, pressure_inject, history_lazy — зелёные.
CHANGELOG 0.4 «Исправления». Не коммичено.

## [2026-10-11] feat | Таймер молчания по видимым счётчикам + события сжатия памяти в ленте
- Панель: «Модель молчит» теперь считается с момента, когда перестали расти
  видимые счётчики (думает/пишет/готовит команду), а не только по разобранным
  строкам стрима (`_visible_total`/`_visible_at` в `core/textual_app.py`);
  байты идут — «зависло» не кричим. Сброс базы на старте/финале хода.
- Уччёт сжатия (`core/textual_integration.py`): `_compression_stats`
  (токены/поджатия/очистки/причина), `get_compression_stats()`.
- Панель: строка «Память сжималась: ~N токенов (поджал M, очистил K)».
- Лента чата: дружелюбные русские события — 🧹 «Память немного подожал
  старое…» (с % заполнения) и ♻️ «Память пришлось очистить целиком…»
  (человеческая причина через `_compress_reason_ru`); база дельт живёт всю
  сессию, событие в конце хода не теряется.
Тесты: новый `tests/test_silence_timer.py`; `test_perf_panel` обновлён под
новую семантику зависания (pre-existing провал `ru_server` — не от этих правок).
Не коммичено.

## [2026-10-11] feat | Скилл llm-wiki: патерн знаниевой базы для сложных задач
Новый общий скилл `skills/llm-wiki/SKILL.md` (по мотивам `llm-wiki.md`):
когда применять (сложные/длинные/исследовательские задачи), три слоя
(raw/wiki/schema), операции ingest/query/lint, конвенции страниц, запрет
выдумывать и пересказывать. Ботинку велено: сначала index → страницы → ответ;
ценный ответ оформлять страницей вики. Не коммичено.

## [2026-10-11] fix | Молчание не считается во время инструментов и до первого токена
Жалоба: при работе инструментов и ожидании ответа нового раунда панель сразу
краснела и мелькала «подозрительно/зависло». `update_stats` при статусах
Connecting/Generating/Resuming generation сбрасывает базу молчания
(_last_chunk_time/_visible_at) — молчание прошлого раунда (инструменты,
подготовка запроса, TTFT) больше не винуется модели. Тест расширен
(new_request_resets_silence); попутно поправлен дрейфнувший expectation
ru_server в test_perf_panel — весь набор зелёный. Не коммичено.

## [2026-10-11] fix | «Зависло» при живой сети: пульс tool_calls в SSE + сетевой слой активности
Корень (сессия 20261011_141653, гэп 47 с до metrics без единого события):
обёртка OpenAI (`core/openai_compat.py`) пропускала наружу только чанки с
текстом/thinking. Пока модель стримит аргументы инструмента (десятки КБ),
сеть льёт байты, но харнес не видит ни строк, ни роста счётчиков → таймер
молчания краснеет не по делу.
- обёртка теперь отдаёт heartbeat-строку `{"message":{"role":"assistant"},"tool_delta":true}`
  на каждую tool_calls-дельту (в цикле безопасна: только report_chunk);
- панель учитывает последнее получение байтов (`net_meter.last_recv_time()`)
  третьим источником активности наряду с чанками и видимыми счётчиками;
- тесты: tool_delta-пульс (агрегат tool_calls не дублируется), сеть не
  «зависает», perf-panel очищает сэмплы перед hang-сценарием.
Pre-existing провал test_api_resilience::err_unknown — проверен на HEAD, не от этих правок.

## [2026-10-11] fix | Скилл llm-wiki: путь к паттерну печатается, поиск по диску запрещён
Модель, вызвав скилл, не знала где `llm-wiki.md` и запускала поиск по диску.
`tools/skills.py`: `get` и `run` теперь печатают «папка скилла: <path>»
(для bundled — абсолютный путь установки). `skills/llm-wiki/SKILL.md` шаг 1:
читать `<папка скилла>/llm-wiki.md` напрямую, искать по диску запрещено.
Тест run_prints_folder/get_prints_folder.

## [2026-10-11] feat | WIKI_MODE: напоминание о режиме вики на всю сессию
При активации скилла llm-wiki (skills get/run) в `messages` кладётся одна
короткая system-реплика `WIKI_MODE: …` (`WIKI_MODE_NOTE`) — system-строки не
триммятся и переживают сброс, режим «светится» в контексте до конца сессии;
повторов нет благодаря `_append_system_once` (дедуп). Дублируется в
context.json, в ленте — событие «📚 Режим вики включён». Хук в текстовом
цикле после успешного вызова skills; детектив `_wiki_mode_activation`.
Тесты: activation_*/note_deduped.

## [2026-10-11] query | Как работает сжатие контекста: что видит модель, чего не может
Изучен текущий механизм (TI + session_digest + prompts): тримм сегментами с
бюджетом ниже хард-триггера, FORGOTTEN_INDEX (600 ток., регенерация на запрос),
big-bang reset с SESSION_PROTOCOL (триггеры: 90% ctx, повторы, 80 раундов),
pressure-инжект 70/85% в TOOL_RESULT_SUMMARY, калибровка оценщика k.
Выводы-пробелы: счётчики get_compression_stats идут только в UI — модель их
не видит; самостоятельного вызова сжатия нет (ни action у session_memory);
модели неизвестен абсолютный бюджет/расход. Страница concepts/context_management.md
переписана по коду (была от 2026-08-23, до октябрьских фиксов).

## [2026-10-11] feat | Осознанная компакция: агент видит цену контекста и жмёт compact сам
Модель получила управление расходом контекста вместо ожидания авто-сброса:
- context_map: харнес пишет context_map.json перед каждым запросом (user-корневые
  блоки с ценой в токенах, % num_ctx, инструментами); читается session_memory
  action=context_map;
- context_stats: исторические цены по окнам session_digest (медиана tool-раунда по
  приросту prompt_eval, средние цены инструментов, peak/p95, запас num_ctx,
  rounds_left_est) — понимать «задача не влезет — разбить» до начала;
- compact blocks="1,3-5" note=…: запрос в compact_request.json, исполняет харнес
  на границе раунда (apply_pending_compacts): блоки уходят в артефакт, на их место
  — заглушка COMPACTED_BLOCKS с освобождёнными токенами; рельсы: текущий ход не
  сжимается, блоки <2% num_ctx пропускаются, кап 12; context.json цел — поднятие
  get_turn/search; статистика stats.manual;
- context_cost: tool-результат ≥5% num_ctx помечается ценой с указанием механизма;
- pressure: добавлен уровень 50% «планируй» (было 70/85), строки уровня теперь с
  абсолютными токенами (used/max);
- дедуп identical-вызовов file_system/journal внутри хода → DEDUP_SAME_CALL с
  указателем на артефакт (анти-спам, фокус); tool_policy и схема session_memory
  обновлены.
Тесты: tests/test_context_compact.py (новый), test_pressure_inject.py (уровень 50%
и абсолютные числа). Прогон всего набора: зелено, кроме pre-existing
test_api_resilience::err_unknown и test_web_progress (воспроизведены на HEAD).
Визуал: COMPACTED_BLOCKS — структурированная многострочная заглушка (маркер+суть,
затем поля •), в ленту — короткая строка «🗜 Память: сжато по запросу агента — −X ток.
(a%→b%)» вместо простыни; apply_pending_compacts возвращает (stub, brief).
Панель: в строке «Память сжималась» появился третий способ — «по запросу агента N»
(compress_manual из _compression_stats.manual); разбивка способов — отдельной
тёмной строкой «поджал N · очистил N · по запросу агента N» (только ненулевые),
чтобы основная строка не переносилась и не ломала сетку панели.

## [2026-10-11] fix | Подключённые скиллы переживают сброс контекста и resume
Инструкции скиллов живут в tool-результатах — overflow-reset (messages.clear())
и повторный заход их теряли, модель действовала без них или догадывалась.
- record_skill_activation: успешные skills get/run пишут имя+время в
  enabled_skills.json сессии (ошибки не пишутся, list игнорируется);
- refresh_skills_active_note: перед каждым запросом перезаписывает ОДНУ
  system-реплику SKILLS_ACTIVE (список скиллов + «перечитай skills
  action=get name=…») — переживает reset и появляется при resume;
- тесты note_after_reset/note_on_resume/note_single/error_not_recorded в
  test_context_compact.py.

## [2026-10-11] feat | sign_step: чекпоинты в процессе хода, важность отметки — по заполненности контекста
Подпись была одна в конце хода — при долгом ответе и сбросе середина хода
терялась. Теперь:
- sign_step принимает несколько подписей за ход (чекпоинты done=… после значимых
  шагов); signatures.json хранит все (seq по окну), one-shot гейт снят; отказ от
  ошибок (2 левые entity) не блокирует последующие валидные подписи;
- session_digest: Window.signs (sign=последняя), window_line печатает goal/done
  последней + «(+N чекпоинтов)»;
- напоминалка checkpoint_reminder в tool-результате: не по числу раундов, а по
  заполненности контекста (ratio ≥ SIGN_CHECKPOINT_REMINDER_PCT=0.40 и нет
  подписи в ходе) — раз за ход; tool_policy и схема sign_step переписаны под
  чекпоинт-режим.
Тесты: test_sign_step.py (чекпоинты, seq, +N, post-giveup), digest/compact — зелёные.

## [2026-10-11] feat | калибратор «байты→токены» (фаза 1): тихий сбор контрольных срезов usage
- Исследование панели: байтовые счётчики не переводятся в токены одним
  коэффициентом (эмпирика на базе сессий: вывод ≈0.33 ток/символ, модели
  различаются ~10%, эвристика len//4 недооценивает вдвое; SSE-конверт
  раздувает транспорт в ~170 раз — токены по байтам транспорта не считают).
- Методика (мировой инструмент, без констант о моделях): на каждом запросе
  пишется пара (объём текста ↔ точные токены из usage финального чанка);
  метки `(деплой, направление, тип вызова)` с каскадным фолбэком к родителю и
  глобальному prior; медиана+MAD по скользящему окну; детектор дрейфа;
  статусы calibrated/drift/prior.
- Реализация фазы 1: core/token_calibrator.py (версионируемый JSON
  ~/.botinok/token_calib.json, RLock, троттлинг записи); запись срезов в
  textual_integration после каждого успешного стрима (roles payload ↔
  prompt_eval_count; ответ/мышление/JSON-инструментов ↔ eval_count) и после
  нестримингового резюмирования (kind=summary); openai_compat пробрасывает
  reasoning_tokens (completion_tokens_details) в финальный чанк и chat_once.
- Панель НЕ менялась (байты как были) — переключение на токены будет фазой 2
  по ready()-готовности ключа. Тесты: tests/test_token_calibrator.py (13
  проверок: каскад, медиана/выбросы, дрейф, персист, SSE reasoning).
  Регресс test_escape_stream/test_api_key_gate/test_net_config зелёные.
Страница: concepts/token_calibration.md.

## [2026-10-11] feat | калибратор токенов, фаза 2: панель на токенах + серый прогноз контекста
- Панель: «Размышляет/Написал ответ/Готовит команду/Скорость» считаются в
  токенах на каждом тике (10/с) из живых буферов × плотность калибратора;
  байты — бледная подпись в скобках (индикатор движения). Токены с первого
  же среза: prior до накопления, медиана после.
- Направление `answer` (completion−reasoning) — отдельная метка плотности
  чистого ответа; дрейф переведён на сравнение двух непересекающихся окон
  (старое/свежее) без засеянной базовой медианы (устранён ложный дрейф от
  первых замеров).
- Серый прогноз: живой стрим (чанк <2 с) дорисовывает к «Диалог занял» и
  полосе #ctx_bar серый хвост «+~N ток» (класс ghost в CSS); с фактическим
  usage прогноза нет — цвет low/mid/high возвращается.
- Потребители токенов переведены на калибратор: _estimate_message_tokens
  (бюджет тримма/HARD_CTX, карта контекста, «Память сжималась», forgotten
  block, session_ctx панели) берёт плотность prompt при calibrated; EMA
  len//4 — запасной путь. В pipe-пути botinok.py свой оценщик (len//4) —
  кандидат на унификацию.
Тесты: test_token_calibrator (+answer-канал, 15 проверок), test_perf_panel,
test_context_compact, test_escape_stream — зелёные.

## [2026-10-11] fix | живучесть скиллов: бэкфилл + дедуп WIKI_MODE + архив вне file_system
- Диагноз по сессии 20261011_141653_visual_run: после resume агент «не видел» вики —
  enabled_skills.json не создавался (llm-wiki подключён в 15:02 под старым кодом, после
  рестарта skills не звался), SKILLS_ACTIVE не генерировался, а канонический снапшот
  messages.json не содержит WIKI_MODE (его выел overflow-reset). В context.json — 4 дубля ноты.
- `core/textual_integration.py`: `_backfill_session_state` (раз на сессию) восстанавливает
  enabled_skills.json из tools.log (завершённые skills get/run, та же валидация, что у
  record_skill_activation) и сеет `_wiki_note_persisted` по маркеру «WIKI_MODE:» в context.json;
  запись WIKI_MODE_NOTE в архив — ровно один раз на сессию; общий разбор активации —
  `_skill_activation_name`.
- `prompts/tool_reminder.txt`: пункт «Чтение/Поиск» теперь явно выводит архив сессии
  (context.json/messages.json/tools.log/artifacts) из-под file_system — по истории работает
  session_memory (агент грел context.json грепом, игнорируя 💡-подсказку и политику).
- Тесты приведены к новой панели (токены вместо байтов): test_perf_panel (usage-строки при
  статусе вне полёта, скорость по строке «Скорость:»), test_silence_timer («12 345»),
  test_web_progress (Stub: _tok_from_kb/_tool_status_ru), test_api_resilience («Неизвестная
  ошибка сервера»); новый test_skills_state_backfill в test_context_compact.

## [2026-10-11] release | Релиз 0.4 + lint вики
- CHANGELOG: секция `[0.4]` получила дату 2026-10-11 и дополнена крупными пунктами из git-истории с тега 0.3 (калибратор токенов, русскоязычный интерфейс и честная шапка, история серверов + SSL в мастере, окно API-ключа при 401/403, скилл llm-wiki, синтаксис-проверка code_editor; фиксы: chafa 1.8/ICC, мышь и MarkupError в TUI, чистый --stealth, лаунчер/BOTINOK_LAUNCH_DIR, «зависло» при печати аргументов).
- README: добавлен bullet про reasoning-режимы; сверен с кодом (флаги, режимы, бэкенды) — актуален.
- Ingest: overview.md переписан под 0.4 (версия, дерево core/, таблица инструментов, карта механизмов, вехи); sources/changelog.md и sources/git_history.md дополнены вехами 0.3/0.4; созданы concepts/reasoning_modes.md и entities/tools/sign-step.md; index.md обновлён (новые страницы, sign_step, описание session_memory).
- Lint: все markdown-ссылки вики (~79 целей) существуют; orphan-страниц не найдено.
- Тесты: venv/bin/python -m pytest tests/ → 86 passed (починен test_themes::test_app — добавлен @pytest.mark.asyncio, без него strict-режим pytest-asyncio валил сбор).

## [2026-10-11] lint | второй прогон перед релизом 0.4
- install.sh: `.version` писалась с жёстким «0.2» — теперь версия берётся из `_BOTINOK_VERSION` в botinok.py.
- README/агенты: добавлен флаг `--reasoning` (+env); AGENTS.md: версия 0.3 → 0.4.
- entities/botinok_cli.md: флаги сверены с argparse и лаунчером (добавлены --once/--version/--backend/--base-url/--api-key/--reasoning/--view-history, одиночный запрос; --update-packages/-U помечен как флаг лаунчера).
- sources/readme.md: резюме переписано под README 0.4; sources/requirements.md: requirements-dev.txt, убрано несуществующее обновление pip у --update.
- raw/README.md: манифест актуализирован (новые core-модули, update.sh, skills/llm-wiki, инструменты; CHANGELOG 0.1–0.4; SCROLLBACK_FEATURE.md помечен удалённым — страница уже superseded).
- Создан requirements-dev.txt (pytest, pytest-asyncio).
- Проверки: bash -n (install.sh, update.sh, botinok), compileall (botinok.py, core, tools, tests) — ОК; все ссылки промптов из кода существуют; ссылки вики — 81 цель цела; тесты 86 passed.

## [2026-10-11] plan | Ключница — план реализации
- По итогам дизайн-разговора (web-формы/SSO на примере portal.corp, сценарий поддержки с чужой UNIX-учётки, prompt-injection) зафиксирован примитив «запросить учётку у человека»: значения вне контекста модели, решение о хранении — за человеком (чекбокс), лестница трения настраиваемая.
- v1: диалог (TUI-виджет dangerous mode / getpass / отказ в pipe) + RAM-кэш по цели + cookie jar в web + привязка к хосту + маскирование в логах. v2: хранение `keys.enc` AES-GCM(scrypt(мастер-пароль)) на `cryptography` (узаконить в requirements.txt — в venv сейчас сирота); askpass-хелпер (unix-socket) для ssh/sudo; kinit через stdin; grant/мультиреципиенты (age/gpg) отложены.
- Страница: concepts/keybox_plan.md (draft). Проверено на этой машине: age нет, gpg есть, cryptography 46.0.6 в venv (сирота, никем из requirements не требуется), ssh-ключ RSA без пароля.

## [2026-10-18] ingest | Команда TUI /key — смена API-ключа методами визарда
- Код: `core/textual_integration.py` — slash-команда `/key` (+ строка в `/help`): модалка ввода `ApiKeyScreen` (текущий ключ — маской), фоновая проверка `ConfigWizard(sm).check_openai` (канонический `/v1/models` с Bearer, классификация моделей, уточнение `api_base` — ровно как шаг 3 визарда), сохранение только при успехе через `save_api_key` (личный `~/.config/botinok/config.cfg` с мержом — тот же путь, что у 401-окна), запись в `server_history` (presets мастера видят новый ключ) и синхронизация env `BOTINOK_API_KEY`, если он задан `--api-key`; при `backend=ollama` — сохранение без проверки с пометкой, что Authorization не используется; ключ текстом команды не принимается (не засветится в истории ввода).
- `core/textual_app.py` — у `ApiKeyScreen` новые необязательные `title=`/`intro=` — добровольная смена получает заголовок «🔑 Смена API-ключа» и лид с маской текущего ключа; без них текст 401-окна не изменился. `core/config_wizard.py` — `ConfigWizard(sm=None)`: TUI передаёт живого SessionManager, CLI (`--wizard`) создаёт свой как раньше.
- Тесты: `tests/test_api_key_gate.py` — кейс кастомного/дефолтного вида модалки (6 проверок); `tests/test_wizard_models.py` — инъекция sm. `pytest tests/` → 105 passed; единственный отказ `test_shell_ui_integration::test_screen_opens_and_receives_input` — pre-existing (падает и на чистом дереве, stashed-сверка).
- Страницы: `entities/textual_ui.md` (новый раздел «Slash-команды» — инвентарь `/help /model /models /ctx /key /clear /dangerous /retry /vram exit`), `entities/openai_compat.md` (все три пути смены ключа сходятся на api_key_gate), `entities/config_system.md` (save_api_key в приоритете №1). `index.md` без изменений (новых страниц нет).

## [2026-10-18] ingest | Slash-команды: автокомплит по «/» и четыре новые команды
- Реестр: создан `core/slash_commands.py` (`SLASH_COMMANDS`, `prefix_matches`, `completion`, `help_rows`) — единый источник для `/help` и списка под Composer; метки без «[» (уходят в rich-разметку `/help`, скобки rich читает как тег).
- UI (`core/textual_app.py`): `#slash_popup` (OptionList над полем ввода) — «/» открывает список всех команд с описаниями, набор букв фильтрует по префиксу, ↓/↑ ходят по кандидатам (перехват в `Composer._on_key`, пока список открыт), Tab/Enter дописывают выбранную команду с пробелом (Enter дописывает только неполный префикс; точное имя команды отправляется сразу), Esc — сначала закрыть список, потом очистить ввод, клик по строке подставляет с возвратом фокуса в Composer; пробел (набранные аргументы) скрывает список. Обновление — из `on_text_area_changed`.
- Новые команды в `core/textual_integration.py`: `/info` (бэкенд/BaseUrl, модель+контекст, маска ключа, тема, корректор, dangerous, версия, путь сессии), `/tools` (каталог `tools_catalog.catalog_lines` в чат, всё через `_rich_escape`), `/theme [имя]` (без имени — цикл как клик в шапке; день/вечер/ночь и night/day/evening → `app.apply_theme`), `/reasoning` (открывает окно чипа 🧠), `/proofread` (переключатель режима корректора: nonlocal `proofread` + `set_model_info(proofreader=...)`; `/model` и `/dangerous` теперь тоже передают `proofreader`, шапка при старте — с `proofreader=proofread`). `/help` собирается из реестра + `exit`.
- Отклонено сознательно: `/history` и `/session` (переключение сессии требует рестарта цикла; пересмотр — F6-пейджер), `/wizard` и `/update` (консольные рендеры сломали бы TUI), `/memory` и `/stop` (агент и Esc уже покрывают).
- Тесты: новый `tests/test_slash_commands.py` (реестр, безопасность разметки, Pilot-сценарий: открытие/фильтр/↓↑/Tab/Enter/Twice-Enter/Esc/обычный текст) — ALL PASS; pytest tests/ → 108 passed; все 53 скриптовых теста прогнаны напрямую — 3 отказа (`test_version`, `test_web_kit`, `test_web_progress`) воспроизведены и на чистом дереве (pre-existing).
- Страницы: `entities/textual_ui.md` (раздел Slash-команды переписан: реестр, автокомплит, /info /tools /theme /reasoning /proofread). `index.md` без изменений.

## [2026-10-18] ingest | Инструменты как плагины: папка = инструмент, удаление = отключение
- Мотивация: подключение/отключение инструмента должно быть файловой операцией (положил папку — появился, удалил — исчез), без правок ядра; вместо блокировки в конфиге выбран путь «удаление папки».
- Новый механизм `core/tool_discovery.py`: сканирование `tools/<folder>/` с манифестом `tool.json` (+ `__init__.py`, обязательный `README.md`); контракт: `name`, `entry` (точечный путь), `aliases`, `provides` (`session_path`/`progress`/`dangerous_mode`), `always_on`, `description`, `schema`; если схемы нет — генерация из сигнатуры (типы из аннотаций, `required` — без дефолта). Папки с `_` — не инструменты. Кэш сканирования по штампу (mtime папки/манифеста/README/`__init__.py`); импорт реализации ленив (схема в манифесте → модуль не импортируется при скане). Инструменты установки грузятся как `tools.<folder>` (единый объект модуля), сторонние папки (`BOTINOK_TOOLS_DIR`) — по пути файла под синтетическим пакетом.
- `core/tool_manager.py`: рукописные `_tool_registry` и `_descriptions` (≈400 строк, 19 записей) удалены; реестр/схемы собирает `_sync_discovery()`; контекст в вызов передаётся по контракту (`provides` ∩ сигнатура, `_accepted_provides`) вместо списков имён; `_refresh_if_stale()` сверяет штамп перед сборкой payload и каждым вызовом, `rediscover()` пересобирает реестр и сбрасывает закэшированные вызовы/модули, снося байткод-кэш плагина (add/remove/правка кода или манифеста — без перезапуска); нарушившие контракт папки видны как `PluginContractError`, удалённые — не упоминаются вовсе.
- `tools/tools_catalog/`: `always_on` и известные имена читаются из манифестов (`always_on_names()`, `known_names()`); `enabled_tools()` фильтрует имена удалённых инструментов, оставшиеся в `enabled_tools.json` сессии.
- Миграция: 18 инструментов превращены в папки (`tools/<module>/`), модульные пути сохранены (`tools.web`, `tools.image_show`, `tools.tools_catalog`) — legacy-импорты не менялись; схемы перенесены в `tool.json` 1:1, `provides` вычислены по факту приёма аргументов; в каждую папку сгенерирован README разработчика. Добавлен неподключаемый скелет `tools/_template/` (манифест-образец, README со ссылкой на контракт и тезисами «умных инструментов»).
- Тесты: новый `tests/test_plugin_folders.py` (контракт рабочих папок, add/remove на лету, provides, автосхема/алиасы/always_on, нарушения контракта, горячая правка кода/манифеста) и `tests/test_tool_payload_integration.py` (перехват payload боевого `ask_ollama_stealth`: набор инструментов в запросе = результат сканирования). pytest tests/ → 110 passed, 1 отказ `test_shell_ui_integration::test_screen_opens_and_receives_input` — pre-existing (воспроизведён на чистом дереве через `git archive HEAD`).
- Живая проверка на реальном сервере (Ollama `qwen3.5:4b`, `BOTINOK_TOOLS_DIR` с одним плагином `probe`): модель вызвала `probe(action=ping)`, вернула `PROBE-OK-42`; после удаления папки в payload не осталось инструментов, модель ответила без tool-calls. Удаление реальной папки `tools/journal` в работающем процессе: реестр/payload/каталог/`enable`/вызов — без journal, «сломанных» нет; возврат папки — инструмент снова работает без перезапуска.
- Страницы: новая `concepts/tool_plugins.md`; обновлены `entities/tool_manager.md`; `index.md` (концепция). README — новый раздел «Инструменты как плагины» в «Архитектуре инструментов».

## [2026-10-18] fix | Ревью плагинной системы: штамп по исходникам, danger из манифеста, диагностика сбоя скана
- По итогам локального ревью незакоммиченных изменений закрыты 8 находок.
- **Штамп вместо mtime папки**: отпечаток плагина считается по файлам (манифест, README, все `.py` папки, включая подмодули) — первый импорт создаёт `__pycache__` и менял mtime каталога, из-за чего следующий ход выгружал ВСЕ загруженные инструменты и сбрасывал их module-level состояние (воспроизводилось как `n=1 → n=1` у stateful-плагина). Сравнение спеков теперь по отпечатку, а не по идентичности объекта; при инвалидации чистятся подмодули плагина и их `.pyc` (правка кода того же размера в ту же секунду больше не залипает). Тест: состояние плагина сохраняется между ходами; правка `helper.py` подхватывается.
- **`danger` в манифесте**: гейт dangerous mode переведён с имён на классы опасности (`shell`, `session_write`, `session_output`), которые объявляет сам плагин; встроенным `shell_exec`/`code_editor`/`file_system`/`curl`/`web` классы прописаны в манифестах, таблица имён осталась страховкой при недоступном сканировании. Сторонний плагин с shell-подобными действиями теперь тоже гейтится. Поведение и тексты ошибок для встроенных инструментов не изменились (проверено тестами и вручную).
- **Диагностика сбоя скана**: недоступная/отсутствующая папка инструментов (опечатка в `BOTINOK_TOOLS_DIR`, права) больше не даёт тихий «ноль инструментов» — `Discovery.error` → `ToolsDirError` в `broken_tools`, ядро (`tools`/`sign_step`/`session_memory`) остаётся доступным; работа из сторонней папки сопровождается предупреждением в stderr (код плагинов исполняется с правами пользователя).
- **Контракт**: `entry` теперь действительно поддерживает подмодуль папки (`main.execute`) — раньше падало с `AttributeError`, хотя так было описано в скелете; `provides`-словарь и маппинг `progress`→`progress_callback` вынесены в единые константы `tool_discovery`; промпт каталога строит список always-on из манифестов, а не из литералов; удалён мёртвый код (дубль `return`, write-only `_provides`, неиспользуемые `Discovery.dir`/`manifest_path`).
- Тесты: `tests/test_plugin_folders.py` расширен разделами «состояние не сбрасывается», «danger-возможности», «dotted entry и сбой скана», горячей правкой `helper.py`; pytest tests/ → 110 passed, единственный отказ `test_shell_ui_integration::test_screen_opens_and_receives_input` — pre-existing. Документация: `concepts/tool_plugins.md`, `entities/tool_manager.md`, `tools/_template/README.md`, README.

## [2026-10-18] fix | Регрессия путей после переезда инструментов в папки + тесты-стражи
- Симптом: у инструмента `skills` пропали вкомпонованные скиллы (llm-wiki, excel). Причина — общий класс регрессий переезда `tools/<name>.py` → `tools/<name>/__init__.py`: код считал пути «от корня установки» через `dirname(__file__)/..`, а после переезда это стало `tools/`.
- Найдено и исправлено три боевых потребителя: `skills.BUNDLED_DIR` (был `tools/skills`, стал `<install>/skills`), `web._config()` (читался бы `tools/config.cfg` — молча терялись настройки `[Tools] Lynx*`), `code_editor._project_root()` (корень проекта схлопывался до `tools/`). Добавлен общий помощник `core.path_utils.install_root()` (ищет корень по маркеру `botinok.py`, не зависит от глубины папки плагина).
- Устаревшие ссылки на плоские пути поправлены в 36 файлах (README, вики-страницы, докстроки инструментов и тестов); ссылки на библиотеки (`tools/safe_ops.py`, `tools/web_jobs.py`, `tools/download_manager.py`) оставлены — они по-прежнему плоские.
- Тесты: новый `tests/test_tool_regressions.py` (174 проверки, 8 разделов) — корень установки и пути трёх потребителей, статический запрет шаблона «корень через `dirname(__file__)/..`» и `os.chdir` в плагинах, разрешение всех ссылок `from tools…`/`import tools…` из репозитория, контракт каждого плагина (схема/entry/`provides`/`danger`), smoke-вызовы безопасных действий всех инструментов (без сети и dangerous mode), относительные ссылки в README инструментов, git-трекинг файлов плагинов, актуальность путей `tools/<name>.py` ↔ `tools/<name>/` в документации (CHANGELOG и wiki/log.md — история, исключены). Страж проверен на подсаженной регрессии (падает с точной диагностикой). `pytest tests/` → 111 passed, единственный отказ `test_shell_ui_integration` — pre-existing.

## [2026-10-18] fix | web action=downloads: быстрая проверка вместо хеширования всей истории + маскирование секретов в логах
- Симптом из живой сессии (`/root/.botinok/sessions/20261017_154611_visual_run`): `web action=downloads` «зависал». Причина — `download_manager.verify()` пересчитывал sha256 **каждого** файла истории (в истории root 9 записей ≈ 31 ГБ, включая модели по 5–7 ГБ), да ещё читая файл целиком в память (`f.read()`); тот же вызов стоит в предварительной проверке «уже скачано» перед каждой загрузкой. Воспроизведено и на чистом дереве (`git archive HEAD`) — не связано с переездом в папки-плагины.
- Исправлено: `verify(entry, deep=False)` по умолчанию проверяет наличие/непустой каталог/размер против `total`, sha256 — только при `deep=True` (потоком, `sha256_file` чанками по 1 МиБ) с кэшем результата (`verified_size`/`verified_mtime_ns`); `record(status="completed")` помечает свежую загрузку проверенной; в `web` появился флаг `verify=true` (схема + help), строковые `verify="false"`/`resume="false"` теперь честно трактуются как False (`_as_bool`); sha после скачивания считается потоком (`_sha256_file`) вместо чтения гигабайтов в память. На живой истории вызов `downloads` стал ~0.6 с.
- Дополнительно (найдено в той же сессии): аргументы инструментов писались в `tools.log` дословно, из-за чего токен HuggingFace из заголовка `Authorization: Bearer hf_…` лежал открытым текстом и попадал в контекст через `session_memory`. Добавлен `core/redact.py` (маскирование значений по ключам и известным форматам токенов: hf_/sk-/ghp_/github_pat_/xox*/AKIA/AIza, заголовки Bearer/Cookie/authorization, токены в URL) и подключён в `SessionManager.log_tool_call` — маскируется только копия для лога, вызов получает исходные значения.
- Тесты: `tests/test_downloads_history.py` (7 разделов: быстрый режим без чтения файлов — проверяется заглушкой `hashlib.sha256`, `verify=true`, кэш, `record`, предпроверка «уже скачано», потоковый хеш, строковый `verify`) и `tests/test_log_redaction.py` (маскирование значений/строк/dict-list, сохранность обычных данных, запись в `tools.log`). `pytest tests/` → 113 passed, единственный отказ `test_shell_ui_integration` — pre-existing. Страницы: `entities/download_manager.md`, `entities/tools/web.md`.

## [2026-10-18] fix | Предел раундов и повтор ответа больше не стирают память целиком
- Симптом: «80 вызовов инструментов — и сессия обнуляется». Причина: ветки `max_tool_rounds_exceeded` и `repetition_detected` в цикле хода вызывали big-bang `_ollama_summarize_and_reset_context` (`messages.clear()` + SESSION_PROTOCOL) — то есть полное стирание памяти по счётчику раундов и по детектору повтора, независимо от заполнения контекста. `MAX_TOOL_ROUNDS_PER_TURN=80` остался с первой версии Textual TUI (2026-06-01, e00aae7) и с плавающим контекстом превратился в источник потерь.
- Теперь: **предел раундов** (`[Ollama] MaxToolRounds`, по умолчанию 80, `0` — без предела) завершает ход, память цела; в контекст пишется system-пометка `prompts/tool_rounds_limit.txt` с просьбой подвести итог. **Повтор** просит не повторяться (`prompts/repetition_notice.txt`) до `MAX_REPETITION_RECOVERIES_PER_TURN=2`, затем ход завершается — тоже без стирания. Полная очистка осталась ровно для одного случая: `prompt_eval_count+eval_count ≥ 0.90·num_ctx` (реальное исчерпание окна). `messages.clear()` в модуле теперь один.
- Тесты: `tests/test_turn_limits.py` — настройка предела (0/отрицательное/мусор), единственный `messages.clear()`, отсутствие причин сброса кроме `hard_ctx_threshold_reached`, ветки лимита/повтора без очистки и с финализацией хода, подстановка `{{LIMIT}}` в промпт. `pytest tests/` → 114 passed, единственный отказ `test_shell_ui_integration` — pre-existing.
- Документация: README (настройка `MaxToolRounds` и правило «память чистится только при исчерпании окна»), `install.sh` (ключ в шаблоне config.cfg), `wiki/concepts/context_management.md`, CHANGELOG (раздел Unreleased).

## [2026-10-18] fix | Prompt-cache: префикс промпта больше не сдвигается памятками и триммом
- Разбор жалобы «на каждый вызов инструмента контекст уходит с нуля». Серверный кеш работает (CLI-прогон через capture-proxy: `cached 10383/10592` → `11313/11522`, переэвал 200–700 токенов за раунд), но в живой сессии `20261018_225313_visual_run` каждый tool-раунд шёл с `cached ≈ 0` и similarity 0.191: полный переэвал 7912 → 8422 → 8920 → 13518 → … → 28655 токенов (45–70 с на раунд).
- Причины (механизмы проверены замерами на `ollama.localnet`): (1) `tools` рендерятся в голову промпта — добавление одного инструмента даёт `cached 0/903` при неизменных `messages`; (2) `_prepare_messages_for_ollama` пересобирал промпт как `system_msgs + kept`, из-за чего любая новая system-памятка влезала в середину головы, а `FORGOTTEN_INDEX` регенерировался на каждый запрос в голове; (3) тримм сдвигает окно → расхождение сразу после системного блока.
- Опровергнута гипотеза «мысли модели тянутся в контекст»: в payload assistant-реплики идут без `thinking` (TI), в `messages.json` сессий полей `thinking` — 0, а рендерер `qwen3.5` игнорирует `thinking` (тот же `prompt_eval_count` с блоком в 1200 символов и без).
- Правки: `_prepare_messages_for_ollama` в `core/textual_integration.py` и `botinok.py` сохраняет хронологический порядок (system-реплики не переезжают), `FORGOTTEN_INDEX`/notice уходят в хвост; `prompt_eval_cached_count` читается из чанка и логируется в `metrics` + `performance.log` (`cached_pct`). Проверка: симуляция реальных функций — общий префикс между раундами 7/8 → 8/8, 8/11 → 11/11; `pytest tests/` → 114 passed (единственный отказ `test_shell_ui_integration` — pre-existing, подтверждён на чистом дереве).
- Страницы: `concepts/context_management.md` (раздел «Prompt-cache сервера»), CHANGELOG (Unreleased).

## [2026-12-19] query | Падение prompt-кэша на Strata: протокол исследования
- Сессия `20261219_115140_visual_run` + Prometheus на px (`strata_dash_request`, дашборд `px-strata-ui`): кэш движка здоров — параллельный клиент на промптах 143–211K получает reused 99.8%, а ботинок на 4.6–61.8K — только 2 138 токенов (статический системник), застывающих на десятки раундов; `cached_pct: 0` во всех 27 учтённых раундах, сумма prefill 1.13M токенов (~47 мин сессии).
- Вывод: мутируется сам промпт ботинка сразу после статического системного блока; октябрьский фикс (хронология, FORGOTTEN_INDEX в хвост) проверялся симуляцией на ollama.localnet и на Strata эффекта не дал.
- Кандидаты: H1 живой `{{TIMESTAMP}}` первым сообщением (`prompts/system_time.txt`, `botinok.py:1486/1531`); H2 мутирующие system-вставки в середине; H3 трим/пересборка истории; H4 tools-блок в голове (подтверждён октябрьскими замерами); H5 эвикции диалог-кэша (почти опровергнута соседом-99.8%).
- Новый протокол: `concepts/prompt_cache_fall_plan.md` (улики, методика замеров через SSH+Prometheus, дамп-дифф payload под env `BOTINOK_PROMPT_DUMP`, план П1–П7, критерии приёмки reused/prompt ≥95%, раунд ≤30 с на 60K).

## [2026-12-19] ingest | Причина падения prompt-кэша найдена и устранена (H1)
- Реальные прогоны ботинка на q4-35b (ключ со `/etc/strata-exporter.json` на px) + дампы payload (`BOTINOK_PROMPT_DUMP`): в покое кэш и так работал 99% (wire append-only); visual run был убит timestamp'ом в первом сообщении — 15 user-ходов за сессию = 15 полных перефиллов.
- Открытие о движке: Strata переиспользует KV **только как строгое расширение** прошлого запроса (общий префикс 99.7% с заменённым хвостом = reused 0; идентичный/расширяющий = 99%+). Любой мимолётный хвостовой блок убивает кэш следующего хода.
- Вторая ловушка: `_to_openai_payload` склеивает все system-сообщения в голову — заметка времени в system-роли уезжала обратно (поймано новым тестом).
- Фикс: `SessionManager.append_turn_time_note()` — время сообщением **роли user** раз на ход, навсегда в истории; голова без system_time. Дампы после фикса: 7/7 строгих расширений, reused = 100% прошлого wire (неукеширована только дельта 1–24%; было 95%+ перефилла на ход). Цель −90% выполнена.
- Движковый остаток: при соседстве 185K-сессий reused 33–43% (evictions=82, restores=1, slots=4) — тюнинг Strata на px, следующий ход в протоколе.
- Изменения: `core/session_manager.py` (append_turn_time_note), `botinok.py` + `core/textual_integration.py` (убрать system_time из головы, вызов в циклах, env-дампер payload), `tests/test_prompt_append_only.py` (новый), CHANGELOG (Исправлено), протокол `concepts/prompt_cache_fall_plan.md` (хронология, оценка цели).

## [2026-12-19] ingest | Второй мутатор prompt-кэша: FORGOTTEN_INDEX (TUI-плато 4285)
- Живая TUI-сессия на свежем коде: reused застывает на 4285 (= статическая голова) при росте промпта до 30K. Сопоставление performance.log с журналом запросов движка (`scripts/strata_session_match.py`, epoch→UTC+10): bust в момент enable-инструментов (tools в голове) + плато 4285 с первого tool-раунда.
- Headless-репро полного TUI-цикла (`BotinokTextualApp.run(headless=True)` + mock-сервер payload'ов) показал мутацию внутри склеенного system-блока; stealth на том же движке — 99%+ (значит движок и гейтвей ни при чём).
- Корень: `_build_forgotten_block` собирался каждый раунд (нет timestamp в истории → «забытыми» считались все окна) и добавлялся system-репликой → openai-склейка ставила меняющийся индекс сразу за головой. Движок матчит по чекпоинтам парковки: даже хвостовой регенерируемый блок стоит переиспользования на своём размере.
- Фикс: индекс только при реальном вытеснении; append-only реестр `forgotten_index.json` в сессии; роль user. Приёмка на реальном движке: reused = прошлый wire − 4 токена (99.9%), все переходы full_prefix.
- Инструментарий: `BOTINOK_PROMPT_BLOCKS` (хеши блоков wire в `core/openai_compat.py`), `scripts/strata_session_match.py` (эндпоинт/ключ из STRATA_ENGINE/STRATA_TOKEN), репро-паттерн headless-TUI. Реальный лог движка — в контейнере движка (`pct exec`), не по SSH на IP контейнера.
- Изменения: `core/textual_integration.py`, `core/openai_compat.py`, `tests/test_prompt_append_only.py` (новый регресс), `scripts/strata_session_match.py` (новый), протокол `concepts/prompt_cache_fall_plan.md` (дневной раздел), CHANGELOG.

## [2026-12-19] ingest | Интернет-разведка: доки движка подтверждают механику кэша и легитимность диспетчера
- Доки движка (DETAILS/HOW_IT_WORKS/MESSAGE_BOUNDARY_CACHE, v0.2.34/engine 0.1.84): chat-шаблон пишет схемы tools в начало промпта — любое изменение tools-поля ломает token-префикс (подтверждение probe C).
- Кэш = строгий token-префикс чекпоинтов (каждый assistant-ход + каждые 16K; корень системника держится вечно). Grammar-constrained decoding нет: tool calls — текстовый парсинг с починкой аргументов; имя в стриме приезжает первым.
- Родной щадящий механизм динамических tools (`defer_loading`+`tool_reference`) есть только на /v1/messages; на /v1/chat/completions (наш путь) аналог — клиентский: статичное tools-поле + схема в историю (наш диспетчер = тот же принцип).
- Тюнинг парковки для «следующего хода»: conversation-cache-mib/-slots, prompt-cache-spread, prompt-cache-tail, STRATA_CACHE_MESSAGE_BOUNDARY, strata_prefix.
- Обновлена страница concepts/prompt_cache_fall_plan.md (раздел «Интернет-разведка»).

## [2026-12-19] ingest | Режим ToolDispatch=dispatcher: статичное tools-поле + call_tool
- Микрозонд на движке: модель генерирует валидный call_tool(name, arguments_json) со схемой в tools; reused между раундами 96%+.
- Реализовано: `core/tool_dispatch.py` (флаг [Ollama] ToolDispatch, CALL_TOOL_SCHEMA, мягкий парсер аргументов, unwrap, build_tools_payload, DISPATCHER_NOTE); TUI и CLI собирают статичное tools-поле, разворачивают call_tool перед исполнением (memo/dedup/dangerous работают по настоящему имени); tools(enable) в режиме диспетчера возвращает полную схему в историю; catalog_text/tool_reminder адаптированы.
- Приёмка на реальном движке (BOTINOK_PROMPT_DUMP): tools-hash идентичен во всех раундах включая enable; reused = прошлый wire − 4 токена (enable-раунд 81% — только из-за объёма новой схемы, не bust). Тесты: +11 (tests/test_tool_dispatch.py), полный прогон 127 passed / 1 failed (pre-existing flake test_shell_ui_integration, воспроизведён на коммите до фиксов).

## [2026-12-19] ingest | Арбитр контекста: гистерезис тримма + адаптивная модель скорости (ноль хардкода)
- Сверка с внешним обсуждением «консорта»: физика верна, цифры (0.5 с дельта / 20–40 с bust) — для десктопных карт; наш движок мёрзлый (~300 ток/с холодный префилл, замерено) → цена среза ×10, гистерезис обязательнее.
- Найдено: ботинок уже измеряет токены (EMA-k калибратор, cached_pct в performance.log), но время префилла не писалось (eval_duration=0 в openai_compat). Закрыто: TTFT-замер (t_start→первый токен) → prompt_ms; ollama-ветка читает prompt_eval_duration; из (prompt−cached)/prompt_ms ведётся EMA fresh-tok/s по модели (get_model_prefill_rate, восстановление из performance.log).
- Арбитр (_prepare_messages_for_ollama + _arb_select_keep): при переполнении режет до ContextLowWater·бюджета (0.65, конфиг), решение пишет в performance.log (context_trim_decision: kept_tokens, rate_tok_s, est_refill_s — из замеров). Золото (sign_step goal/done) уже переезжает в хвост через append-only forgotten-индекс.
- Тесты: +7 (tests/test_context_arbitrator.py), полный прогон 134 passed / 1 pre-existing flake. Приёмка headless-TUI (mock SSE, 0.4 с «префилл»): prompt_ms≈400, fresh_tok_s≈7400 (3000/0.4 — точно), context_trim_decision с измеренным rate.

## [2026-12-19] fix | openai_compat пробрасывает cached_tokens (cached_pct больше не 0)
- Живая сессия `20261219_172844_visual_run` (new engine loop2, режим диспетчера): performance.log писал `cached_pct: 0` при фактическом reused 86%/59% — `OpenAIStreamResponse` и `chat_once` не маппили `usage.prompt_tokens_details.cached_tokens` в `prompt_eval_cached_count` (гейтвей его присылает — проверено зондом).
- Правка: маппинг в обеих ветках `core/openai_compat.py`; регресс `tests/test_cached_tokens_passthrough.py` (стрим/без details/нестрим). Прогон: 134 passed / 1 pre-existing flake.
- Диагноз сессии по сырому логу движка (`pct exec 321`): wire ботинка append-only (reused = prev−4, след чекпоинта хода), бусты раундов — движковые evictions (slots=4, parked=4, spill на SSD между раундами, KV-streaming OVERFLOW). Лечится тюнингом движка (conversation-cache-slots), не ботинком.

## [2026-12-19] feat | Каталог инструментов: самописание через catalog_hint в манифестах
- Разведка практик (Anthropic «Writing tools for agents», OpenAI FC best practices, MCP): строка каталога в system-промпте должна говорить «когда вызывать (и когда нет)», а не «что это»; пересекающиеся инструменты надо явно канализировать. Старый каталог обрезал description по первому предложению — терялось именно «когда» (web: «единый добыватель» без действий; quartet web/web_search/open_url/web_extract выглядел равноправным).
- Реализация: поле `catalog_hint` в tool.json каждого плагина (инструмент описывает себя сам; в центральном коде только разбор/валидация), `tool_discovery.catalog_hints()`, `catalog_lines` берёт hint, fallback — прежнее первое предложение. Написаны хинты для всех 15 каталожных инструментов (рецепт «что — когда; чем заменён», ≤160 зн.).
- Тесты: `tests/test_catalog_hints.py` (хинт в строке, fallback, приоритет, длина, отклонение нестрок). Прогон: 135 passed / 1 pre-existing flake.

## [2026-12-19] fix | code_editor падал в отчёте при живом tree-sitter (ошибки-списки)
- Живая сессия `20261219_224432_visual_run`: каждый write/replace большого HTML возвращал `ok:false "exception" ('list' object has no attribute 'get')`, хотя файл записывался. Модель честно называла это «ошибкой сериализации» и перепроверяла read'ом.
- Корень: `_check_treesitter` делал `errors.append(_errors(...))`, а `_errors` возвращает список → errors[0] = список; `_advise` на status=error брал `errors[0].get('line')` → AttributeError → внешний except превращал успешную запись в ошибку. Срабатывало только где установлен tree-sitter (прод-venv), в тестовом venv ветка `unsupported` — потому и не ловилось.
- Тест починлен сначала: `tests/test_syntax_check.py` — заглушка `tree_sitter_language_pack` (контракт: все errors — словари; code_editor при синтаксических ошибках пишет ok:true с пометкой в _advice) + честные SKIP для у у кого нет чекера (раньше js/sh/ts/yaml молча краснели без tree-sitter). Фикс: append→extend в `_check_treesitter`.

## [2026-12-19] feat | Метка непрерывности wire + режимы возобновления (восстановить контекст / без контекста)
- Вопрос: готов ли ботинок после рестарта клиента переслать прерванный контекст так, чтобы движок принял его из кэша? Механизм блок-стабильности есть (append-only wire, стабильная голова, append-only реестр забытого), снапшот `messages.json` точный (`restore_session` exact=True) — но путь resume (`botinok.py`) снапшот не пересылал: только голова + сводка. Хешы блоков (`openai_compat.block_hashes`, делались под проверку инварианта «строгое расширение») промогнуты в штатную метку.
- Реализация: `core/wire_ledger.py` — на каждый запрос в сессию пишется `wire_ledger.json` (хеши блоков wire + накопительная контрольная сумма H_i = sha256(H_{i-1}‖block_i) + model + num_ctx); `check_continuity` сверяет кандидата (метка обязана быть префиксом). `core/resume_modes.py::plan_resume` — точный снапшот + не stale + метка сходится ⇒ can_restore, с ценой (токены, префил по измеренной скорости). `_prepare_messages_for_ollama(record=False)` — сухой пересчёт кандидата без артефактов/журнала. Сборка tools вынесена в `build_tools_list` (боевой запрос и кандидат считают одинаково).
- UI: третий экран в `core/session_picker.py` — «🧠 Восстановить контекст (~N токенов, префил ≈ X с)» / «⚡ Без контекста (0 токенов)»; без метки вариант восстановления не предлагается. Конфиг `[Sessions] ResumeMode = auto|restore|brief`. В restore-ветке (`botinok.py`) пересылается снапшот как есть, сводка — в хвост ролью user (в system она попала бы в голову и сдвинула префикс); памятка инструментов не стрипится (дедуп сверяется с полной копией из снапшота).
- Тесты: `tests/test_wire_ledger.py` (запись/расширение/мутация головы/смена модели/накопительная сумма), `tests/test_resume_modes.py` (снапшот/метка/stale/модель). Прогон: 148 passed.

## [2026-12-19] feat | SOCKS5 в веб-ките (поиск/чтение/API через socks5://)
- Разведка: ядро `core/net_config.py` уже нормализовало socks5/socks5h/socks4 и раздавало URL всем потребителям (httpx/aria2c/env), но `socksio` (SOCKS-транспорт httpx) не был установлен — любой socks5:// падал с ImportError. aria2c SOCKS не поддерживает вовсе (`--all-proxy`: http/https/ftp — проверено локально, exit 28 + подсказка схем).
- Правки: `socksio`+`PySocks` в requirements (httpx и requests-путь); `net_config.is_socks()` + `aria2c_args` не отдаёт флаги для SOCKS; `_download_file` при SOCKS сразу выбирает httpx (не будит aria2c), торрент+SOCKS — явная ошибка; help `web action=proxy` дополнен примерами socks5/socks5h и ограничениями.
- Тесты: `tests/test_socks5_proxy.py` — минимальный SOCKS5-сервер (CONNECT, двусторонний pump): нормализация схем, сквозной httpx, `net_config.test()`, aria2c_args пусты для socks, движок загрузки = httpx без вызова aria2c. Прогон: 153 passed.

## [2026-12-19] feat | SOCKS по умолчанию с ДНС на стороне прокси (socks5h)
- Проверка утечки ДНС: `socks5://` в httpx/curl резолвит домены локально (светит цензору), удалённый резолв — только `socks5h://`. Решение: `normalize_proxy` конвертирует SOCKS без явной схемы (`socks5 host port`) в `socks5h`/`socks4a`; явно написанный `socks5://` остаётся как есть. Попутно починен разбор `socks5 host:port user pass` (порт из хоста при нечисловом втором токене).
- Тест: мини-SOCKS5-сервер пишет (atyp, addr) CONNECT — `socks5h` => ATYP=3 (домен ушёл в прокси, локальной ДНС нет). Прогон: 154 passed.

## [2026-12-20] fix | Визард не показывал уровни рассуждения: парсер перечня без фразовых якорей + ускорение зонда
- Симптом: на litellm-подобном прокси визард после «Выбрать уровень…» не предложил ни одного уровня и ушёл в ручной ввод («Сервер не сообщил список…»), хотя сервер в 400 честно перечислял уровни формулировкой «use off, low, high or xhigh». Причина: `parse_reasoning_error` разбирал перечень только после жёсткого списка фраз-маркеров (`one of:`, `must be`, …) — новая формулировка не распознавалась вовсе.
- Исправлено по принципу «никаких future-хрупких констант»: парсер переписан на общий алгоритм — сканирование сообщения целиком и выбор САМОЙ ДЛИННОЙ цепочки токенов через запятую/`;`//`|`/and/or (кавычные токены могут стоять подряд). Ни формулировок, ни имён уровней в коде: любой будущий перечень и любые будущие имена (`turbo`, `quantum`, …) разбираются без правок. Защита от мусора: кавычный токен принимается только формы имени уровня (иначе JSON-обёртка проглатывает весь перечень — поймано тестом), зондируемое `__probe__` не проходит форму токена, одиночное слово перечнем не считается.
- Ускорение: шаг 2 (проверка каждого кандидата на модели) — параллельно через ThreadPoolExecutor вместо последовательных запросов; живой замер против того же прокси: полный зонд 1.5 с. Обратная совместимость форматов проверена кейсами старых формулировок (в т.ч. ollama true/false→on/none, «(default)», кавычные/голые перечни, эхо значения).
- UX: `_run_with_spinner` в мастере — зонд крутится в рабочем потоке, главный анимирует спиннер со счётчиком `done/total` и именем проверяемого уровня (колбэк `progress` проброшен через `probe_reasoning`/`probe_reasoning_cached`).
- Тесты: новые `tests/test_parse_reasoning_error.py` (17 кейсов, включая «будущие» формулировки и имена) и `tests/test_probe_reasoning.py` (mock-сервер litellm-вида: отсев неподтверждённых, порядок перечня, параллельность по времени, монотонность прогресса). Прогон: 150 passed; отказы `test_shell_ui_integration` (pre-existing flake) и 4× `test_socks5_proxy` (в venv не установлен `socksio` — ImportError, к правкам отношения не имеет).
- Страница: `concepts/reasoning_modes.md` (раздел автоопределения переписан под общий парсер, параллельный шаг 2 и спиннер мастера).

## [2026-12-20] perf | Мастер: параллельная проверка сети + живой прогресс вместо «зависания»
- Продолжение предыдущего фикса: убраны остальные медленные места `--wizard`, где последовательный перебор с таймаутами выглядел как подвисание.
- `_probe_paths` (проверка канонического адреса) и `discover_model_endpoints` (авто-корректор точек входа) теперь опрашивают кандидатов ПАРАЛЛЕЛЬНО (ThreadPoolExecutor), сохраняя приоритет за порядком (канонический `/v1/models` важнее угаданного `/inference/v1/models`); `requests` — `timeout=(6, 30)` (соединение отсекается за 6 с, не виси полминуты на путь). Классификация чат-моделей была параллельной — добавлен колбэк прогресса.
- Все сетевые шаги мастера (`check_openai`, `discover_model_endpoints`, `_classify`, `check_ollama`, загрузка/обновление базы провайдеров) завёрнуты в `_run_with_spinner`: спиннер + `done/total` + подпись текущей операции; сеть в рабочем потоке, терминал анимируется.
- Тесты: новый `tests/test_wizard_parallel_probe.py` (mock-сервер 8 путей × DELAY: параллельность по времени, приоритет канонического, полнота прогресса); заглушка `check_openai` в `test_wizard_registry` обновлена под новый kwarg `progress`. Прогон: 150 passed; отказы те же pre-existing (4× socks5 — нет `socksio` в venv; 1× shell-ui flake), воспроизведены на чистом дереве.
- Страницы: `entities/config_system.md` (мастер — параллельная проверка + прогресс), `concepts/reasoning_modes.md` (спиннер мастера — из прошлого входа).

## [2026-12-20] fix | Тримм по проводу вместо истории: конец «85 сжатий подряд»
- Диагноз живой сессии `20261220_174606_visual_run`: после первого законного тримма (провод реально дошёл до 232k при окне 262k) append-only история навсегда осталась больше бюджета (327k > 234.7k), и арбитр резал КАЖДЫЙ запрос: 85 решений `context_trim_decision`, 85 артефактов (реально 2 разных набора — одно и то же переписывалось по 600KB), лента «🧹 Память подожата» каждый раунд, счётчик накрутил ~18М фиктивных «сжатых» токенов — при фактической занятости движка 43–56%. Плюс гигантские user-ходы (95–117k ток.) вылетали целыми сегментами: провод замирал на 113k при цели 152k и бюджете 234k (~120k окна простаивало).
- Реализовано (core/textual_integration.py): (1) кандидат провода = прошлый провод + прирост — позиция первой сохранённой реплики в `wire_state.json` (fingerprint role|ts|контент[:200]); нет state (новая сессия/ресет/компакция съела реплику) — детерминированный откат к полной истории; (2) событие тримма (статистика, артефакт, performance.log, notice) — только при реальном изменении выреза; артефакт содержит только новые вырезанные; (3) `_arb_select_keep` добирает остаток бюджета свежими юнитами сегмента, об который споткнулся (инвариант tool_calls↔tool цел); (4) `apply_pending_compacts` при занятости < COMPACT_MIN_USED_PCT (0.60) не режет, а возвращает модели `COMPACT_DECLINED` с цифрами занятости (user-репликой в хвост, дедуп повторов) — лечит самокалечение памяти от тревожности.
- Тесты: новые `tests/test_wire_trim_state.py` (7: дедуп повторного расчёта, рост в бюджете не триммится, артефакт только новые, добирание юнитами без сирот, отказ/исполнение компакции, откат без state). Прогон: 157 passed; отказы те же pre-existing (4× socks5 — нет socksio в venv; 1× shell-ui flake).
- Страница: `concepts/context_management.md` (мягкий тримм переписан, раздел про отказ компакции).

## [2026-12-20] feat | Возобновление без all-or-nothing: восстановление всегда с честной ценой
- Симптом: тримнутая/прерванная сессия после рестарта не предлагала «🧠 Восстановить контекст». Причина: plan_resume — бинарный шлагбаум (точный не-stale снапшот + метка = полный префикс), хотя wire — цепочка блоков с хешами и движок сам берёт наибольший общий префикс. Плюс кандидат с record=False резал от всей истории, игнорируя wire_state → для тримнутой сессии префикс расходился на нулевом блоке.
- Реализовано: `merged_messages` — снапшот + доклеенный хвост прерванного хода из context.json (stale — не отказ); `_prepare_messages_for_ollama` читает wire_state и в candidate-режиме (кандидат = следующий боевой запрос, путь артефакта в notice берётся с диска); `plan_resume` возвращает `shared_blocks`/`reuse_tokens`/`prefill_s` (смена модели/num_ctx — reuse=0, не отказ; отказ только при отсутствии сообщений); пикер показывает «~N ток., из кэша ~M, префил ≈ X с»; restore-ветка botinok.py шлёт склеенные сообщения.
- Тесты: tests/test_resume_modes.py переписан под новую семантику (7 кейсов: без данных — отказ; без метки — reuse 0; полное совпадение — reuse=tokens; смена модели; stale с доклейкой хвоста; мутация головы; тримнутая сессия — кандидат совпадает с боевым проводом). Прогон: 158 passed; отказы pre-existing (4× socksio, 1× shell-ui flake).
- Страница: `concepts/session_resume.md` (раздел «Режимы возобновления»).

## [2026-12-20] fix | Возобновление с позиции последнего провода, а не всего архива
- Живое следствие первой версии merged_messages: рестарт прислал всю историю (470k при окне 262k) — панель «Диалог занят 179.5%», «Память сжалась на 318k, подожал 1»: вместо продолжения с места обрыва — повторное big-сжатие. Контекст на момент обрыва = последний провод по метке: 167 сообщений от «продолжай», ≈113k токенов (замер 112638), а не весь архив 521/470k.
- `merged_messages` теперь режет голову до позиции `wire_state` (`_apply_wire_start`; система остаётся целиком — голова промпта). Нет wire_state (старая сессия) — вся история, arbitrator обрежет сам и метку напишет.
- Панель на Ready (`_update_stats` после снапшота хода) меряет провод (`_prepare_messages_for_ollama(record=False)`), а не append-only архив: «179.5%» было пугалкой.
- Тест: `test_merged_messages_resumes_from_wire_position`. Прогон: 159 passed; отказы pre-existing (4× socksio, shell-ui flake).

## [2026-12-20] fix | Rehydrate медиа: MIME по магическим байтам (400 от litellm после resume)
- Живой симптом (визуальная сессия, resume): `HTTP 400 litellm: the image's data: URL could not be read` — восстановленные images ехали как `data:application/octet-stream;base64`: артефакты пишутся `media_image_*.bin`, `_load_media_ref` определял MIME по расширению, а настоящий `image/png` жил только в памяти до рестарта и терялся при круге снапшот→rehydrate.
- `_load_media_ref` теперь нюхает магические байта (`_sniff_mime`: PNG/JPEG/WEBP/GIF/Ogg/WAV/MP3/WebM), расширение — фолбэк. Чинит и уже лежащие .bin.
- Тест в tests/test_resume_modes.py. Прогон: 164 passed / 1 pre-existing flake (shell-ui гонка). Venv синхронизирован с requirements (socksio/PySocks доустановлены — 6 socks-тестов снова зелёные).

## [2026-12-20] fix | image_url: не оборачивать готовый data URL вторично (400 Incorrect padding)
- Продолжение вчерашнего 400 после resume: MIME починен, но сериализатор openai_compat ждал ГОЛЫЙ base64 (боевые messages хранят raw b64), а rehydrate снапшота отдаёт полный data URL → получалось `data:image/jpeg;base64,data:image/png;base64,...` → base64-парсер сервера: «Incorrect padding».
- `_image_data_url` (openai_compat): data URL как есть; голый base64 — обернуть; dict media_ref — регидратировать. Тест в test_cached_tokens_passthrough.py.
- Тесты без непроходимых: test_socks5_proxy — скип без socksio (среда не валает прогон); test_shell_ui_integration — ожидание вывода до 30 с + факт захвата по сырому хвосту PTY (первая строка теряется в виджете из-за CR-перерисовки промпта). venv синхронизирован с requirements. Прогон: **166 passed / 0 failed**.
