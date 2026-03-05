from load_tests.shapes.stages import StagesShape  # noqa
from load_tests.users.created_wp import CreatedWP  # noqa
# from load_tests.users.created_wo import CreatedWO  # noqa
# from load_tests.users.get_forecast_user import Forecast  # noqa
# from load_tests.users.login_user import LoginUser  # noqa
from locust import events
from perfomance.config import BASE_HOST
from perfomance.error_collector import register_error_listener
from perfomance.report_builder import build_markdown_report
from perfomance.sla_validator import take_snapshot, validate_sla


@events.init.add_listener
def on_locust_init(environment, **kwargs):
    if not BASE_HOST:
        raise ValueError("BASE_HOST не задан — проверь .env файл")
    environment.host = BASE_HOST
    environment._stats_snapshot = None


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """
    test_stop срабатывает пока stats ещё живые.
    Делаем снимок здесь — до того как locust их сбросит.
    """
    environment._stats_snapshot = take_snapshot(environment)
    print(f"[snapshot] Сохранено записей: {len(environment._stats_snapshot.entries)}")


@events.quitting.add_listener
def on_quitting(environment, **kwargs):
    """
    quitting срабатывает после сброса stats —
    но у нас уже есть снимок из test_stop.
    """
    snapshot = environment._stats_snapshot
    if snapshot is None or len(snapshot.entries) == 0:
        print("WARNING: снимок статистики пуст, отчёт не будет сгенерирован")
        return

    error_details = getattr(environment, "error_details", [])
    violations, scenario_results = validate_sla(snapshot)
    final_status = build_markdown_report(snapshot, error_details, violations, scenario_results)

    print("\n" + "=" * 50)
    print(f"РЕЗУЛЬТАТ ПРОГОНА: {final_status}")
    print("=" * 50)

    if scenario_results:
        print("\nПо сценариям:")
        for name, result in scenario_results.items():
            icon = "✅" if result["status"] == "PASS" else "❌" if result["status"] == "FAIL" else "⏭"
            print(
                f"  {icon} {name}: "
                f"P95={result['p95_ms']:.0f}ms "
                f"AVG={result['avg_ms']:.0f}ms "
                f"Fail={result['fail_ratio']:.2%}"
            )

    if violations:
        print("\nНарушения:")
        for v in violations:
            print(f"  {v}")

    if violations:
        environment.process_exit_code = 1


register_error_listener(events)