from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

HTTP_METHODS = {"GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"}

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"

STATUS_BADGE = {"PASS": "✅ PASS", "FAIL": "❌ FAIL", "SKIP": "⏭ SKIP"}


def _normalize(method, name):
    """Гарантируем правильный порядок (method, name)."""
    if method not in HTTP_METHODS and name in HTTP_METHODS:
        return name, method
    return method, name


def group_snapshot_by_userclass(snapshot):
    """Группирует снимок по классу пользователя."""
    grouped = defaultdict(list)
    for (method, name), entry in snapshot.entries.items():
        method, name = _normalize(method, name)
        if not isinstance(name, str) or ":" not in name:
            continue
        user_class, _ = name.split(":", 1)
        grouped[user_class].append(((method, name), entry))
    return grouped


def filter_errors_by_userclass(error_details, user_class):
    return [
        err for err in error_details
        if err.get("endpoint_alias", "").startswith(f"{user_class}:")
    ]


def _build_scenario_report(user_class, entries, error_details, scenario_result, timestamp):
    from performance.config import SCENARIO_RULES

    report_file = REPORTS_DIR / f"{user_class}_{timestamp}_report.md"
    lines = []

    def log(text=""):
        lines.append(text)

    status = scenario_result["status"]
    badge = STATUS_BADGE.get(status, status)

    log(f"# {badge} Сценарий: {user_class}\n")
    log(f"Дата: `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`\n")

    if status != "SKIP":
        rules = SCENARIO_RULES.get(user_class, {})
        log("## SLA сценария\n")
        log("| Метрика | Значение | Порог | |")
        log("|---------|----------|-------|-|")

        p95_val = scenario_result["p95_ms"]
        p95_thr = rules.get("p95_ms", float("inf"))
        log(f"| P95 | {p95_val:.0f} мс | {p95_thr} мс | {'✅' if p95_val <= p95_thr else '❌'} |")

        avg_val = scenario_result["avg_ms"]
        avg_thr = rules.get("avg_ms", float("inf"))
        log(f"| AVG | {avg_val:.0f} мс | {avg_thr} мс | {'✅' if avg_val <= avg_thr else '❌'} |")

        fr_val = scenario_result["fail_ratio"]
        fr_thr = rules.get("fail_ratio", float("inf"))
        log(f"| Fail ratio | {fr_val:.2%} | {fr_thr:.0%} | {'✅' if fr_val <= fr_thr else '❌'} |")
        log("")

    log("## Метрики\n")
    log(f"- Запросов: {scenario_result['total_requests']}")
    log(f"- Ошибок: {scenario_result['total_failures']}")
    log(f"- Fail ratio: {scenario_result['fail_ratio']:.2%}")
    log(f"- AVG: {scenario_result['avg_ms']:.0f} мс")
    log(f"- P95: {scenario_result['p95_ms']:.0f} мс\n")

    log("## Шаги сценария\n")
    log("| Метод | Шаг | Запросы | Ошибки | Avg (мс) | P95 (мс) |")
    log("|-------|-----|---------|--------|----------|----------|")
    for (method, name), entry in sorted(entries, key=lambda x: x[0][1]):
        step = name.split(":", 1)[1] if ":" in name else name
        log(
            f"| {method} | {step} | {entry.num_requests} | "
            f"{entry.num_failures} ({entry.fail_ratio:.2%}) | "
            f"{entry.avg_response_time:.0f} | "
            f"{entry.p95:.0f} |"
        )
    log("")

    if error_details:
        log("## Ошибки\n")
        counter = Counter(e.get("status") for e in error_details if e.get("status"))
        log("**По статус-кодам:**")
        for status_code, count in counter.items():
            log(f"- {status_code}: {count}")
        log("")
        log("**Примеры (до 10):**\n")
        for i, err in enumerate(error_details[:10], 1):
            step = err.get("endpoint_alias", "").split(":", 1)[-1]
            log(f"**#{i}** `{err.get('method')} {step}`")
            log(f"- Статус: {err.get('status')}")
            log(f"- Время: {err.get('response_time', 0):.0f} мс")
            payload = err.get("payload")
            if payload:
                safe = {k: v for k, v in payload.items()
                        if k.lower() not in ("password", "token", "secret")}
                log(f"- Payload: `{safe}`")
            log(f"- Ответ: `{err.get('response_body')}`\n")

    if scenario_result["violations"]:
        log("## Нарушения SLA\n")
        for v in scenario_result["violations"]:
            log(f"- {v}")
        log("")

    log(f"\n# Итог: {badge}\n")

    with open(report_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Отчёт: {report_file}")


def _build_summary_report(scenario_results, violations, timestamp):
    report_file = REPORTS_DIR / f"SUMMARY_{timestamp}_report.md"
    lines = []

    def log(text=""):
        lines.append(text)

    global_violations = [v for v in violations if v.startswith("[global]")]
    any_fail = any(r["status"] == "FAIL" for r in scenario_results.values())
    final_status = "FAIL" if (any_fail or global_violations) else "PASS"
    badge = STATUS_BADGE.get(final_status, final_status)

    log(f"# {badge} Сводный отчёт\n")
    log(f"Дата: `{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`\n")

    log("## Результаты по сценариям\n")
    log("| Сценарий | Запросы | Ошибки | AVG (мс) | P95 (мс) | Fail ratio | Статус |")
    log("|----------|---------|--------|----------|----------|------------|--------|")
    for name, result in scenario_results.items():
        log(
            f"| {name} "
            f"| {result['total_requests']} "
            f"| {result['total_failures']} "
            f"| {result['avg_ms']:.0f} "
            f"| {result['p95_ms']:.0f} "
            f"| {result['fail_ratio']:.2%} "
            f"| {STATUS_BADGE.get(result['status'], result['status'])} |"
        )
    log("")

    scenario_violations = [v for v in violations if not v.startswith("[global]")]
    if scenario_violations:
        log("## Нарушения SLA по сценариям\n")
        for v in scenario_violations:
            log(f"- {v}")
        log("")

    if global_violations:
        log("## Глобальные нарушения\n")
        for v in global_violations:
            log(f"- {v}")
        log("")

    if not violations:
        log("## Все SLA выполнены ✅\n")

    log(f"\n# Итог: {badge}\n")

    with open(report_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Сводный отчёт: {report_file}")
    return final_status


def build_markdown_report(snapshot, error_details, violations, scenario_results):
    """
    Принимает snapshot (не environment) — данные уже сохранены заранее.
    """
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    grouped = group_snapshot_by_userclass(snapshot)

    for user_class, entries in grouped.items():
        result = scenario_results.get(user_class)
        if result is None:
            continue
        class_errors = filter_errors_by_userclass(error_details, user_class)
        _build_scenario_report(user_class, entries, class_errors, result, timestamp)

    return _build_summary_report(scenario_results, violations, timestamp)