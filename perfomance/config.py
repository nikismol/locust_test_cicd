import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

USERS_FILE = (BASE_DIR / "load_tests/data/users.json")

SCENARIO_RULES = {
    "LoginUser": {
        "p95_ms": 1500,
        "avg_ms": 1000,
        "fail_ratio": 0.01,
    },
    "Forecast": {
        "p95_ms": 7000,
        "avg_ms": 5500,
        "fail_ratio": 0.01,
    },
    "CreatedWP": {
        "p95_ms": 4000,
        "avg_ms": 3000,
        "fail_ratio": 0.02,
    },
}

GLOBAL_RULES = {
    "max_fail_ratio": 0.02,
    "max_p95_ms": 7000,
}

BASE_HOST = os.getenv("BASE_HOST")