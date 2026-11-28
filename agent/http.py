"""HTTP helper: JSON over curl.

urllib is unreliable through this VM's rotating-token egress proxy
(connections get closed mid-read); curl works reliably, so all JSON
HTTP in this project goes through curl as a subprocess. It inherits
the proxy settings from the environment.
"""
import json
import subprocess


class HttpError(Exception):
    def __init__(self, status, body):
        self.status = status
        self.body = body
        super().__init__(f"HTTP {status}: {body!r}")


def request_json(url, method="GET", payload=None, headers=None, timeout=75):
    """Return (status, parsed_json_body). Raises HttpError on HTTP >= 400
    (with the parsed body when possible) or RuntimeError on transport
    failure."""
    cmd = [
        "curl", "-s", "-m", str(timeout),
        "-w", "\n%{http_code}",
        "-X", method, url,
    ]
    for key, value in (headers or {}).items():
        cmd += ["-H", f"{key}: {value}"]
    if payload is not None:
        cmd += [
            "-H", "Content-Type: application/json",
            "-d", json.dumps(payload),
        ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout + 15
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"HTTP {method} {url} timed out") from exc
    if proc.returncode != 0:
        raise RuntimeError(
            f"curl failed ({proc.returncode}) for {method} {url}: "
            f"{proc.stderr.strip()[:200]}"
        )
    body_text, _, code = proc.stdout.rpartition("\n")
    try:
        status = int(code.strip())
    except ValueError:
        raise RuntimeError(f"could not parse curl status from {url!r}: {code!r}")
    try:
        body = json.loads(body_text) if body_text.strip() else {}
    except json.JSONDecodeError:
        body = {"raw": body_text[:500]}
    if status >= 400:
        raise HttpError(status, body)
    return status, body
