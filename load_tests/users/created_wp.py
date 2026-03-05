import json
from threading import Lock

from load_tests.users.base_auth_user import BaseAuthUser
from locust import between, task
from perfomance.config import BASE_DIR

OUTPUT_DIR = (BASE_DIR / "load_tests/data/created_wp.json")

wp_log_lock = Lock()


class CreatedWP(BaseAuthUser):
    wait_time = between(1, 3)
    subrole = 'forecast'

    def _reset_state(self):
        self.generated_wpno = None
        self.created_wpno = None
        self.created_wpnoI = None
        self.current_station = None

    @task
    def full_auth_flow(self):
        self._reset_state()

        steps = [
            self.get_wp_status,
            self.get_wpno,
            self.check_wpno,
            self.check_station,
            self.create_wp,
            self.get_wp_card,
            self.get_latest_revision,
            self.get_detected_problems,
            self.search_wp
        ]

        for step in steps:
            if not step():
                return

    def get_wp_status(self):
        payload = {
            "search": {
                "find": [
                    [
                        {
                            "name": "status",
                            "compare": "equal",
                            "value": [0]
                        }
                    ]
                ]
            }
        }
        with self.client.post(
                "/api/work_package/entities/wp_status/find",
                json=payload,
                headers=self.get_auth_headers(),
                name=self.build_request_name("02_WP_STATUS_FIND"),
                catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"Ошибка получения статусов {response.status_code}")
                return False

            data = response.json()

            if data.get("meta", {}).get("total", 0) == 0:
                response.failure("Не получены статусы")
                return False

            response.success()
            return True

    def get_wpno(self):
        payload = {
            "acRegistr": "73130",
            "startDate": "2026-02-25",
            "hidden": "L"
        }
        with self.client.post(
            "/api/work_package/entities/wp_header/get_generated_wpno",
            json=payload,
            headers=self.get_auth_headers(),
            name=self.build_request_name("03_WPNO"),
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"Ошибка получения wpno {response.status_code}")
                return False

            data = response.json()
            wpno = data.get("data", {}).get("wpno")

            if not wpno:
                response.failure("wpno не получен")
                return False

            self.generated_wpno = wpno

            response.success()
            return True

    def check_wpno(self):
        if not self.generated_wpno:
            return False

        payload = {
            "search":
                {
                    "find":
                        [
                            [
                                {
                                    "name": "wpno",
                                    "compare": "equal",
                                    "value": [self.generated_wpno]
                                }
                            ]
                        ]
                },
            "limit": 1,
            "offset": 0
        }
        with self.client.post(
            "/api/work_package/entities/wp_name/find",
            json=payload,
            headers=self.get_auth_headers(),
            name=self.build_request_name("04_CHECK_WPNO"),
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"Ошибка проверки wpno {response.status_code}")
                return False

            data = response.json()
            total = data.get("meta", {}).get("total", 0)

            if total == 0:
                response.success()
                return True

            response.failure("WP уже существует")
            return False

    def check_station(self):
        payload = {
            "search":
                {
                    "find":
                        [
                            [
                                {
                                    "name": "station",
                                    "compare": "ilike",
                                    "value": ["SVO"]
                                }
                            ]
                        ]
                },
            "offset": 0,
            "limit": 1
        }
        with self.client.post(
            "/api/address_administration/entities/station/find",
            json=payload,
            headers=self.get_auth_headers(),
            name=self.build_request_name("05_CHECK_STATION"),
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"Ошибка проверки station {response.status_code}")
                return False

            data = response.json()
            stations = data.get("data", [])

            if not stations:
                response.failure("Станция не найдена")
                return False

            self.current_station = stations[0]["station"]

            response.success()
            return True

    def create_wp(self):
        payload = {
            "description": "LOAD TEST",
            "station": self.current_station,
            "wpStatus": -1,
            "hidden": "L",
            "startDate": "2026-02-25",
            "startTime": "18:23",
            "endDate": "2026-02-25",
            "endTime": "20:23",
            "estGroundtime": 120,
            "acRegistr": "73130",
            "acTyp": "B777",
            "wpno": self.generated_wpno,
            "changeApu": False,
            "changeEng1": False,
            "changeEng2": False,
            "engrun": False,
            "acweigh": False,
            "defReq": False,
            "ratfunc": False,
            "ndtReq": False,
            "jackReq": False,
            "borrApu": False,
            "borrEng1": False,
            "borrEng2": False,
            "handedToProd": False,
            "testFlight": False,
            "paperworkExpected": False
        }

        with self.client.post(
                "/api/work_package/entities/wp_header/create_workpackage",
                json=payload,
                headers=self.get_auth_headers(),
                name=self.build_request_name("06_CREATE_WP"),
                catch_response=True,
        ) as response:

            if response.status_code != 201:
                response.failure(
                    f"Ошибка при создании WP {response.status_code}")
                return False

            data = response.json().get("data", {})

            self.created_wpno = data.get("wpno")
            self.created_wpnoI = data.get("wpnoI")

            if not self.created_wpnoI:
                response.failure("wpnoI не получен")
                return False

            self.save_wp(self.created_wpno, self.created_wpnoI)

            response.success()
            return True

    @staticmethod
    def save_wp(wpno: str, wpno_i: str):
        with wp_log_lock:
            OUTPUT_DIR.parent.mkdir(parents=True, exist_ok=True)

            if OUTPUT_DIR.exists():
                with open(OUTPUT_DIR, "r", encoding="utf-8") as f:
                    wps = json.load(f)
            else:
                wps = []

            wps.append({
                "wpno": wpno,
                "wpnoI": wpno_i,
            })

            with open(OUTPUT_DIR, "w", encoding="utf-8") as f:
                json.dump(wps, f, ensure_ascii=False, indent=2)

            print(f"Saved WP: {wpno} / {wpno_i}")

    def get_wp_card(self):
        if not self.created_wpnoI:
            return False

        payload = {
            "wpnoI": self.created_wpnoI
        }

        with self.client.post(
                "/api/work_package/entities/wp_header/get_card",
                json=payload,
                headers=self.get_auth_headers(),
                name=self.build_request_name("07_GET_CARD"),
                catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure("Ошибка получения карточки WP")
                return False

            response.success()
            return True

    def get_latest_revision(self):
        payload = {
            "acRegistr": "73130"
        }

        with self.client.post(
                "/api/maintenance_program/entities/kpl_msc_mp_revision/get_ac_latest_revision",
                json=payload,
                headers=self.get_auth_headers(),
                name=self.build_request_name("08_GET_LATEST_REVISION"),
                catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure("Ошибка получения revision")
                return False

            response.success()
            return True

    def get_detected_problems(self):
        if not self.created_wpnoI:
            return False

        payload = {
            "wpnoI": self.created_wpnoI,
            "limit": 25,
            "offset": 0,
            "search": {"orderBy": []}
        }

        with self.client.post(
                "/api/work_package/entities/wp_header/get_detected_problems",
                json=payload,
                headers=self.get_auth_headers(),
                name=self.build_request_name("09_GET_PROBLEMS"),
                catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure("Ошибка получения проблем")
                return False

            response.success()
            return True

    def search_wp(self):
        if not self.created_wpno:
            return False

        payload = {
            "wpno": self.created_wpno,
            "searchComparator": "=",
            "limit": 25,
            "offset": 0,
            "search": {"orderBy": []}
        }

        with self.client.post(
                "/api/work_package/entities/wp_header/search",
                json=payload,
                headers=self.get_auth_headers(),
                name=self.build_request_name("10_SEARCH_WP"),
                catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure("Ошибка поиска WP")
                return False

            response.success()
            return True
