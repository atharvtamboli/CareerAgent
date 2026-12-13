"""Opt-in phone companion. Schedule this command as an ordinary user every 30 minutes."""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import httpx

REVISION = "fdca373e57baea80aebeb22ed9ecb1439efde46e"
SHA256 = "ae2f6a8e015772f6e5626675e5117200b51d63a330fd9cb0860c70b5e6099a54"
URL = (
    f"https://raw.githubusercontent.com/perryvegehan/job-alert/{REVISION}/job_alert.py"
)
BRIDGE = """
import runpy,sys,json
notify=runpy.run_path("companion.py")["notify_ntfy"]
topic,count=json.load(sys.stdin)
notify(topic,"CareerAgent",str(count)+" new matching opening(s)","https://github.com/atharvtamboli/CareerAgent")
"""


def verify(data):
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected companion checksum")
    return data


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
        data = verify(client.get(URL).raise_for_status().content)
        response = client.post(
            "http://127.0.0.1:8000/api/v1/me/watch/claim",
            headers={"X-Career-Request": "1", "Cookie": "career=" + session},
        )
        if response.status_code == 401:
            raise SystemExit("Session expired. Sign in again.")
        count = response.raise_for_status().json()["count"]
    if count:
        with TemporaryDirectory() as folder:
            Path(folder, "companion.py").write_bytes(data)
            env = {
                k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ
            }
            env.update(HOME=folder, USERPROFILE=folder, JOB_ALERT_HOME=folder)
            subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-c", BRIDGE],
                input=json.dumps([topic, count]).encode(),
                cwd=folder,
                env=env,
                timeout=40,
                check=True,
                capture_output=True,
            )


if __name__ == "__main__":
    try:
        main()
    except (httpx.HTTPError, subprocess.SubprocessError, ValueError, OSError):
        raise SystemExit("Phone check failed. Review in-app alerts.") from None
