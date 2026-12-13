"""Run only against disposable loopback data."""

import secrets
from urllib.parse import urlsplit

from locust import HttpUser, between, task


class Student(HttpUser):
    wait_time = between(0.3, 0.7)

    def on_start(self):
        if urlsplit(self.host).hostname != "127.0.0.1":
            raise RuntimeError("Loopback only")
        self.client.headers.update({"X-Career-Request": "1"})
        self.body = dict(
            email=secrets.token_hex(8) + "@example.test", password=secrets.token_hex(20)
        )
        self.client.post("/api/v1/auth/register", json=self.body).raise_for_status()
        self.client.put(
            "/api/v1/me/profile",
            json=dict(confirm=True, fields=dict(skills="Python", year="2028")),
        ).raise_for_status()

    @task(3)
    def browse(self):
        self.client.get("/api/v1/openings")

    @task(3)
    def matches(self):
        self.client.get("/api/v1/me/matches")

    @task
    def login(self):
        self.client.post("/api/v1/auth/login", json=self.body)
