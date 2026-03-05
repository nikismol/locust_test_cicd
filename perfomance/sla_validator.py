from collections import defaultdict

from perfomance.config import GLOBAL_RULES, SCENARIO_RULES


class StatsSnapshot:
    """
    Снимок статистики, снятый в test_stop пока данные ещё живые.
    Хранит только то что нужно для отчёта — не зависит от locust runtime.
    """

    def __init__(self, stats):
        self.entries = {}
        self.total_requests = 0
        self.total_failures = 0
        self.total_p95 = 0.0
        self.total_fail_ratio = 0.0

        for (method, name), entry in stats.entries.items():
            if entry.num_requests == 0:
                continue
            self.entries[(method, name)] = EntrySnapshot(entry)

        total = stats.total
        self.total_requests = total.num_requests
        self.total_failures = total.num_failures
        self.total_fail_ratio = total.fail_ratio
        self.total_p95 = total.get_response_time_percentile(0.95)


class EntrySnapshot:
    """Снимок одной записи stats."""

    def __init__(self, entry):
        self.num_requests = entry.num_requests
        self.num_failures = entry.num_failures
        self.avg_response_time = entry.avg_response_time
        self.max_response_time = entry.max_response_time
        self.fail_ratio = entry.fail_ratio
        self.p95 = entry.get_response_time_percentile(0.95)

    def get_response_time_percentile(self, pct):
        return self.p95


def take_snapshot(environment) -> StatsSnapshot:
    """Вызывать в events.test_stop — пока stats живые."""
    return StatsSnapshot(environment.stats)


def _collect_scenario_entries(snapshot: StatsSnapshot):
    HTTP_METHODS = {"GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"}
    grouped = defaultdict(list)

    for (method, name), entry in snapshot.entries.items():
        if method not in HTTP_METHODS and name in HTTP_METHODS:
            method, name = name, method

        if not isinstance(name, str) or ":" not in name:
            continue
        try:
            user_class, _ = name.split(":", 1)
        except ValueError:
            continue
        grouped[user_class].append(entry)

    return grouped


def _aggregate_entries(entries):
    total_requests = sum(e.num_requests for e in entries)
    total_failures = sum(e.num_failures for e in entries)

    if total_requests == 0:
        return 0, 0, 0.0, 0.0, 0.0

    weighted_avg = (
        sum(e.avg_response_time * e.num_requests for e in entries) / total_requests
    )
    max_p95 = max(e.p95 for e in entries)
    fail_ratio = total_failures / total_requests

    return total_requests, total_failures, weighted_avg, max_p95, fail_ratio


def validate_sla(snapshot: StatsSnapshot):
    """
    Принимает StatsSnapshot (не environment).
    Возвращает (violations, scenario_results).
    """
    violations = []
    scenario_results = {}

    grouped = _collect_scenario_entries(snapshot)

    for scenario_name, entries in grouped.items():
        total_req, total_fail, avg, p95, fail_ratio = _aggregate_entries(entries)

        result = {
            "total_requests": total_req,
            "total_failures": total_fail,
            "avg_ms": avg,
            "p95_ms": p95,
            "fail_ratio": fail_ratio,
            "status": "PASS",
            "violations": [],
        }

        if scenario_name not in SCENARIO_RULES:
            result["status"] = "SKIP"
            scenario_results[scenario_name] = result
            continue

        rules = SCENARIO_RULES[scenario_name]

        if p95 > rules["p95_ms"]:
            msg = f"[{scenario_name}] P95 {p95:.0f}ms > {rules['p95_ms']}ms"
            violations.append(msg)
            result["violations"].append(msg)

        if avg > rules["avg_ms"]:
            msg = f"[{scenario_name}] AVG {avg:.0f}ms > {rules['avg_ms']}ms"
            violations.append(msg)
            result["violations"].append(msg)

        if fail_ratio > rules["fail_ratio"]:
            msg = f"[{scenario_name}] Fail {fail_ratio:.2%} > {rules['fail_ratio']:.2%}"
            violations.append(msg)
            result["violations"].append(msg)

        result["status"] = "FAIL" if result["violations"] else "PASS"
        scenario_results[scenario_name] = result

    if snapshot.total_fail_ratio > GLOBAL_RULES["max_fail_ratio"]:
        violations.append(
            f"[global] Fail ratio {snapshot.total_fail_ratio:.2%} > {GLOBAL_RULES['max_fail_ratio']:.2%}"
        )

    if snapshot.total_p95 > GLOBAL_RULES["max_p95_ms"]:
        violations.append(
            f"[global] P95 {snapshot.total_p95:.0f}ms > {GLOBAL_RULES['max_p95_ms']}ms"
        )

    return violations, scenario_results