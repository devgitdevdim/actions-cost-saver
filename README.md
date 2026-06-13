# actions-cost-saver
📊 CLI tool to audit GitHub Actions costs – find missing cache, expensive runners, and potential savings
# 💰 actions-cost-saver

[![PyPI version](https://badge.fury.io/py/actions-cost-saver.svg)](https://badge.fury.io/py/actions-cost-saver)
[![GitHub stars](https://img.shields.io/github/stars/devgitdevdim/actions-cost-saver)](https://github.com/devgitdevdim/actions-cost-saver/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Сэкономишь на GitHub Actions до 70% — получи точный отчёт с цифрами и пошаговым планом.**

## Проблема

GitHub Actions — удобно, но дорого. Компании тратят сотни долларов в месяц из‑за:
- Отсутствия кэширования зависимостей
- Неправильного выбора типа раннера (`macos-latest` вместо `ubuntu-latest`)
- Излишней параллелизации коротких джоб
- Зависших пайплайнов без таймаутов

**GitHub не даёт встроенных инструментов для анализа затрат.**

## Решение

`actions-cost-saver` анализирует **реальную историю запусков** через GitHub API и выдаёт:
- Точную стоимость всех пайплайнов за период
- Список проблем с кэшем, раннерами, параллелизмом
- Конкретные шаги для экономии с расчётом в долларах
- **Интерактивный чек-лист** для отслеживания прогресса
- SARIF-отчёт для GitHub Code Scanning

## Быстрый старт

```bash
# Установка
pip install actions-cost-saver

# Токен GitHub (права repo и actions:read)
export GITHUB_TOKEN=ghp_твой_токен

# Запуск
cost-saver владелец/репозиторий

# Интерактивный режим (чек-лист)
cost-saver владелец/репозиторий --interactive
