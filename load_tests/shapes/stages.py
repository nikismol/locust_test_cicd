from load_tests.users.created_wp import CreatedWP
from locust import LoadTestShape

_COOLDOWN = 15


class StagesShape(LoadTestShape):
    """
    Активные сценарии:
        - CreatedWP  — создание Work Package (полный flow из 9 шагов)
    """

    stages = [
        {
            "duration": 30,
            "users": 1,
            "spawn_rate": 1,
            "user_classes": [CreatedWP],
        },
    ]

    def tick(self):
        run_time = self.get_run_time()
        cumulative = 0

        for stage in self.stages:
            cumulative += stage["duration"]

            if run_time < cumulative:
                return (
                    stage["users"],
                    stage["spawn_rate"],
                    stage["user_classes"],
                )

        return None