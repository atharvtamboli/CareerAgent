"""Opt-in phone companion. Schedule as an ordinary user every 30 minutes."""

import os
import re

import httpx


def main():
    topic = os.getenv("CAREER_NTFY_TOPIC", "")
    session = os.getenv("CAREER_ALERT_SESSION", "")
    if not re.fullmatch("[A-Za-z0-9_-]{24,64}", topic) or not session:
        raise SystemExit(
            "Phone disabled. Set a private topic and a current local session."
        )
    if getattr(os, "geteuid", lambda: 1)() == 0:
        raise SystemExit("Use a non-root account.")

    with httpx.Client(timeout=15, trust_env=False, follow_redirects=False) as client:
        response = client.post(
            "http://127.0.0.1:8000/api/v1/me/watch/claim",
            headers={"X-Career-Request": "1", "Cookie": "career=" + session},
        )
        if response.status_code == 401:
            raise SystemExit("Session expired. Sign in again.")
        count = response.raise_for_status().json()["count"]
        if count:
            client.post(
                f"https://ntfy.sh/{topic}",
                content=f"{count} new matching opening(s)",
                headers={
                    "Title": "CareerAgent",
                    "Click": "https://github.com/atharvtamboli/CareerAgent",
                    "Tags": "briefcase",
                },
            ).raise_for_status()


if __name__ == "__main__":
    try:
        main()
    except (httpx.HTTPError, ValueError, OSError):
        raise SystemExit("Phone check failed. Review in-app alerts.") from None
