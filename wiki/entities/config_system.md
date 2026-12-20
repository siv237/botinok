---
type: entity
tags: [config]
updated: 2026-12-20
sources: 3
status: stable
---

# Система конфигов (config_system)

Конфигурация хранится в INI-файле (configparser). Путь и источник выбираются по приоритету, обрабатываются и редактируются через `SessionManager`. → `entities/session_manager.md`

## Приоритет конфигов
1. **Личный** — `~/.config/botinok/config.cfg`.
2. **Локальный** — `config.cfg` в текущей директории.
3. **Системный** — `BOTINOK_CONFIG` env или `/opt/botinok/config.cfg`.

Выбранный путь сохраняется в `config_path`, источник — в `config_source` («personal» / «local» / «system»).

## Секции (см. `sources/config_cfg.md`)
- `[Ollama]` — бэкенд (`Backend`: `ollama`/`openai`), baseurl, model, context, таймауты, сэмплинг, `ApiKey` (Bearer-токен для OpenAI-совместимых API), `VerifySSL` (проверка TLS-сертификата; мастер задаёт её по согласию пользователя).
- `[Storage]` — `SessionsDir`, `StepsSubDir`.
- `[Tools]` — lynx (useragent, лимиты, таймауты).
- `[UI]` — showvram, showtps.

## Работа
- `--wizard` (`core/config_wizard.py`, класс `ConfigWizard`) — интерактивный мастер: выбор бэкенда (Ollama / OpenAI-совместимый), проверка подключения, список моделей, контекст по умолчанию, `ApiKey`. Для `https` проверяется TLS-сертификат; при ошибке — предупреждение и запрос согласия игнорировать сертификат (тогда `VerifySSL=false` и работа продолжается). Все сетевые шаги мастера идут параллельно (точки входа в `_probe_paths`/`discover_model_endpoints`, чат-классификация моделей) и показывают живой прогресс через `_run_with_spinner` (спиннер + `done/total` + подпись) — мастер не «висит молча» на таймаутах. → `concepts/config_priority.md`, `entities/openai_compat.md`
- `save_config()` — запись выбранного пути; обработка ошибок сохранения.
- `api_key_gate.save_api_key(sm, key)` — **ключ** пишется не в `config_path`, а всегда в личный `~/.config/botinok/config.cfg` (приоритет №1, переживает обновление пакета) с мержом эффективного конфига; триггеры — 401/403 в ходе, первый запуск без ключа и команда TUI `/key` (проверка методом визарда, запись в `server_history`). → `entities/openai_compat.md`, `entities/textual_ui.md`
- Fallback-дефолты, если файл не найден.

## Связи
- Приоритет конфигов и wizard подробнее — `concepts/config_priority.md`.
- Резюме содержимого файла — `sources/config_cfg.md`.
