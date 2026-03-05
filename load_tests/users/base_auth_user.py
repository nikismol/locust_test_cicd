import os
from locust import HttpUser
from perfomance.config import BASE_DIR

from dotenv import load_dotenv

load_dotenv(BASE_DIR / ".env")


class BaseAuthUser(HttpUser):

    abstract = True
    access_token = None
    subrole = None

    def build_request_name(self, name: str):
        return f"{self.__class__.__name__}:{name}"

    def on_start(self):
        self.login()

    def login(self):

        payload = {
            "username": os.getenv("AUTH_USERNAME"),
            "password": os.getenv("AUTH_PASSWORD"),
            "provider": "local",
            "serviceName": "radar"
        }
        with self.client.post(
                "/auth-gate/login",
                json=payload,
                name=self.build_request_name("01_LOGIN_INPUT_CREDENTIALS"),
                catch_response=True,
        ) as res:
            if res.status_code != 201:
                res.failure(f"Ошибка авторизации {res.status_code}")
                return False

            token = res.json().get("accessToken")

            if not token:
                res.failure("Нет токена")
                return False

            self.access_token = token
            res.success()
            return True

    def _logout_silent(self):
        if not self.access_token:
            return
        try:
            self.client.post(
                "/auth-gate/logout",
                headers = self.get_auth_headers(),
                name = self.build_request_name("LOGOUT_ON_STOP"),
                catch_response = True,
            )
        except Exception:
            pass
        finally:
            self.access_token = None

    def get_auth_headers(self):
        if not self.access_token:
            self.login()

        return {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }
