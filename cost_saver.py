#!/usr/bin/env python3
"""
GitHub Actions Cost Saver
Анализирует историю запусков и даёт советы по экономии денег и времени.
Поддерживает интерактивный режим и симуляцию экономии.
"""

import os
import sys
import json
import argparse
import time
from datetime import datetime, timedelta
from collections import defaultdict
from typing import List, Dict, Tuple

import requests

# ---- Цвета и стили ----
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
BOLD = "\033[1m"
RESET = "\033[0m"

def print_banner():
    print(f"""
{BLUE}╔══════════════════════════════════════════════════╗
║     💰 GitHub Actions Cost Saver v1.0             ║
║     Экономь до 70% на CI/CD                        ║
╚══════════════════════════════════════════════════╝{RESET}
""")

# ---- Работа с API ----
class GitHubAPI:
    def __init__(self, token: str, repo: str):
        self.token = token
        self.repo = repo
        self.base = "https://api.github.com"
        self.headers = {"Authorization": f"token {token}", "Accept": "application/vnd.github.v3+json"}
        self.cache = {}

    def get(self, url: str, params: dict = None):
        key = (url, frozenset(params.items()) if params else None)
        if key in self.cache:
            return self.cache[key]
        resp = requests.get(url, headers=self.headers, params=params)
        if resp.status_code == 403 and "rate limit" in resp.text.lower():
            print(f"{RED}❌ Превышен лимит запросов. Попробуй позже.{RESET}")
            sys.exit(1)
        if resp.status_code != 200:
            print(f"{RED}⚠️ Ошибка {resp.status_code}: {resp.text[:200]}{RESET}")
            return None
        data = resp.json()
        self.cache[key] = data
        return data

    def get_workflow_runs(self, days: int = 30):
        url = f"{self.base}/repos/{self.repo}/actions/runs"
        since = (datetime.now() - timedelta(days=days)).isoformat()
        all_runs = []
        page = 1
        while True:
            params = {"created": f">{since}", "per_page": 100, "page": page}
            data = self.get(url, params)
            if not data or not data.get("workflow_runs"):
                break
            all_runs.extend(data["workflow_runs"])
            if len(data["workflow_runs"]) < 100:
                break
            page += 1
        return all_runs

    def get_jobs_for_run(self, run_id: int):
        url = f"{self.base}/repos/{self.repo}/actions/runs/{run_id}/jobs"
        data = self.get(url)
        if not data:
            return []
        return data.get("jobs", [])

# ---- Анализ ----
PRICES_PER_MINUTE = {
    "ubuntu-latest": 0.008,
    "ubuntu-22.04": 0.008,
    "ubuntu-20.04": 0.008,
    "windows-latest": 0.016,
    "windows-2019": 0.016,
    "macos-latest": 0.08,
    "macos-12": 0.08,
    "self-hosted": 0.0,
}

def get_runner_price(runner_name: str) -> float:
    if not runner_name:
        return PRICES_PER_MINUTE["ubuntu-latest"]
    name_lower = runner_name.lower()
    for key in PRICES_PER_MINUTE:
        if key in name_lower:
            return PRICES_PER_MINUTE[key]
    return PRICES_PER_MINUTE["ubuntu-latest"]

def estimate_run_cost(run: dict) -> float:
    duration_min = run.get("run_duration_ms", 0) / 60000.0
    price = get_runner_price(run.get("runner_name", ""))
    return duration_min * price

def analyze_cache(api: GitHubAPI, runs: List[dict]) -> dict:
    cache_misses = 0
    cache_hits = 0
    total_min_lost = 0.0
    for run in runs[:50]:
        jobs = api.get_jobs_for_run(run["id"])
        for job in jobs:
            if not job.get("steps"):
                continue
            uses_setup = any("actions/setup-" in str(step.get("name", "")) for step in job["steps"])
            uses_cache = any("actions/cache" in str(step.get("name", "")) for step in job["steps"])
            if uses_setup and not uses_cache:
                cache_misses += 1
                total_min_lost += 1.0
            elif uses_setup and uses_cache:
                cache_hits += 1
    return {"misses": cache_misses, "hits": cache_hits, "lost_minutes": total_min_lost}

def analyze_parallelism(api: GitHubAPI, runs: List[dict]) -> dict:
    short_jobs = 0
    total_jobs = 0
    for run in runs[:50]:
        jobs = api.get_jobs_for_run(run["id"])
        for job in jobs:
            total_jobs += 1
            if job.get("duration_ms", 0) < 30_000:
                short_jobs += 1
    if total_jobs == 0:
        return {"short_jobs": 0, "total_jobs": 0, "ratio": 0}
    ratio = short_jobs / total_jobs
    return {"short_jobs": short_jobs, "total_jobs": total_jobs, "ratio": ratio}

def analyze_runner_type(runs: List[dict]) -> dict:
    stats = defaultdict(lambda: {"count": 0, "total_cost": 0.0, "total_min": 0})
    for run in runs:
        runner = run.get("runner_name", "ubuntu-latest")
        price = get_runner_price(runner)
        duration_min = run["run_duration_ms"] / 60000.0
        cost = duration_min * price
        stats[runner]["count"] += 1
        stats[runner]["total_min"] += duration_min
        stats[runner]["total_cost"] += cost
    suggestions = []
    if "macos-latest" in stats:
        mac_min = stats["macos-latest"]["total_min"]
        mac_cost = stats["macos-latest"]["total_cost"]
        ubuntu_cost = mac_min * PRICES_PER_MINUTE["ubuntu-latest"]
        savings = mac_cost - ubuntu_cost
        if savings > 1.0:
            suggestions.append(("macos-latest", ubuntu_cost, savings))
    return {"stats": stats, "suggestions": suggestions}

def simulate_savings(runs: List[dict], cache_data: dict, runner_suggestions: dict, parallelism_ratio: float) -> float:
    saved = 0.0
    # Кэш: 40% от потерянного времени
    saved += cache_data["lost_minutes"] * 0.008 * 0.4
    # Замена раннеров
    for _, _, savings in runner_suggestions["suggestions"]:
        saved += savings
    # Уменьшение параллелизма: 15% от времени коротких джоб
    total_min = sum(r["run_duration_ms"] for r in runs) / 60000.0
    if parallelism_ratio > 0.3:
        saved += total_min * parallelism_ratio * 0.15 * 0.008
    return saved

def generate_sarif_report(issues: list, filename: str = "cost-saver.sarif"):
    sarif = {
        "$schema": "https://schemastore.azurewebsites.net/schemas/json/sarif-2.1.0-rtm.5.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "actions-cost-saver", "informationUri": "https://github.com/your-repo"}},
            "results": [
                {
                    "ruleId": issue["rule"],
                    "level": issue["level"],
                    "message": {"text": issue["text"]},
                    "locations": [{"physicalLocation": {"artifactLocation": {"uri": issue.get("file", ".github/workflows/unknown.yml")}}}]
                } for issue in issues
            ]
        }]
    }
    with open(filename, "w") as f:
        json.dump(sarif, f, indent=2)
    print(f"{GREEN}📄 SARIF отчёт сохранён в {filename}{RESET}")

def interactive_mode(issues: list):
    print(f"\n{BOLD}{BLUE}📋 Интерактивный чек-лист оптимизации{RESET}")
    progress_file = ".cost-saver-progress.json"
    if os.path.exists(progress_file):
        with open(progress_file) as f:
            done = set(json.load(f))
    else:
        done = set()
    for i, issue in enumerate(issues):
        status = "✅" if i in done else "⬜"
        print(f"{status} {i+1}. {issue['text']}")
    print(f"\n{YELLOW}Введи номер выполненного пункта (или 'exit'):{RESET}")
    while True:
        choice = input("> ").strip()
        if choice.lower() == "exit":
            break
        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(issues):
                done.add(idx)
                with open(progress_file, "w") as f:
                    json.dump(list(done), f)
                print(f"{GREEN}✅ Отмечено! Прогресс сохранён.{RESET}")
            else:
                print(f"{RED}Неверный номер{RESET}")
        else:
            print("Введите номер или exit")

# ---- Главная функция ----
def main():
    parser = argparse.ArgumentParser(description="Анализ затрат GitHub Actions")
    parser.add_argument("repo", help="репозиторий в формате владелец/название")
    parser.add_argument("--days", type=int, default=30, help="за сколько дней анализировать (по умолч. 30)")
    parser.add_argument("--sarif", action="store_true", help="сгенерировать SARIF отчёт")
    parser.add_argument("--interactive", action="store_true", help="интерактивный чек-лист")
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print(f"{RED}❌ Ошибка: переменная окружения GITHUB_TOKEN не установлена.{RESET}")
        print("   Получить токен: https://github.com/settings/tokens (нужны права repo и actions:read)")
        sys.exit(1)

    print_banner()
    print(f"{BLUE}📊 Анализируем {args.repo} за последние {args.days} дней...{RESET}")
    api = GitHubAPI(token, args.repo)
    runs = api.get_workflow_runs(args.days)
    if not runs:
        print(f"{YELLOW}⚠️ Не найдено запусков. Возможно, репозиторий приватный или нет активности.{RESET}")
        return

    total_cost = 0.0
    total_min = 0
    runner_breakdown = defaultdict(float)
    for run in runs:
        cost = estimate_run_cost(run)
        total_cost += cost
        dur_min = run["run_duration_ms"] / 60000.0
        total_min += dur_min
        runner = run.get("runner_name", "ubuntu-latest")
        runner_breakdown[runner] += cost

    cache_data = analyze_cache(api, runs)
    parallelism_data = analyze_parallelism(api, runs)
    runner_suggestions = analyze_runner_type(runs)
    potential_savings = simulate_savings(runs, cache_data, runner_suggestions, parallelism_data["ratio"])

    # ---- Вывод отчёта ----
    print(f"\n{BOLD}{BLUE}💰 ОСНОВНЫЕ ПОКАЗАТЕЛИ{RESET}")
    print(f"   Запусков: {len(runs)}")
    print(f"   Общее время: {total_min:.1f} мин")
    print(f"   Ориентировочная стоимость: ${total_cost:.2f}")
    if potential_savings > 0:
        print(f"   {GREEN}💰 ПОТЕНЦИАЛЬНАЯ ЭКОНОМИЯ: ${potential_savings:.2f} в месяц ({potential_savings/total_cost*100:.0f}%){RESET}")
    print(f"\n   Распределение по раннерам:")
    for runner, cost in sorted(runner_breakdown.items(), key=lambda x: x[1], reverse=True):
        print(f"     - {runner}: ${cost:.2f}")

    print(f"\n{BOLD}{BLUE}💡 РЕКОМЕНДАЦИИ ПО ЭКОНОМИИ{RESET}")
    issues_for_sarif = []
    interactive_issues = []
    if cache_data["misses"] > 0:
        saved = cache_data["lost_minutes"] * 0.008 * 0.4
        text = f"Добавьте кэширование зависимостей (выявлено {cache_data['misses']} промахов кэша, экономия ~${saved:.2f}/мес)"
        print(f"   {YELLOW}➜ {text}{RESET}")
        issues_for_sarif.append({"rule": "cache-missing", "level": "warning", "text": text})
        interactive_issues.append({"text": text})
    if parallelism_data["ratio"] > 0.3:
        text = f"Уменьшите параллельность в матрицах: {parallelism_data['short_jobs']} из {parallelism_data['total_jobs']} джоб работали менее 30 сек."
        print(f"   {YELLOW}➜ {text}{RESET}")
        issues_for_sarif.append({"rule": "excessive-parallelism", "level": "note", "text": text})
        interactive_issues.append({"text": text})
    if runner_suggestions["suggestions"]:
        for runner, _, savings in runner_suggestions["suggestions"]:
            text = f"Замените {runner} на ubuntu-latest. Экономия: ${savings:.2f}/мес."
            print(f"   {YELLOW}➜ {text}{RESET}")
            issues_for_sarif.append({"rule": "expensive-runner", "level": "warning", "text": text})
            interactive_issues.append({"text": text})
    if not issues_for_sarif:
        print(f"   {GREEN}✓ Отлично! Ваши workflows уже хорошо оптимизированы.{RESET}")

    if args.sarif:
        generate_sarif_report(issues_for_sarif)
    if args.interactive and interactive_issues:
        interactive_mode(interactive_issues)

    print(f"\n{BOLD}{BLUE}🔧 БЫСТРЫЕ ПОБЕДЫ{RESET}")
    print("   1. Добавьте кэш: https://github.com/actions/cache")
    print("   2. Фиксируйте версии экшенов: actions/checkout@v4 вместо @v3")
    print("   3. Используйте конкретную версию Ubuntu (не -latest) для предсказуемости")
    print(f"\n{GREEN}⭐ Если проект полезен, поставьте звезду на GitHub!{RESET}\n")

if __name__ == "__main__":
    main()
