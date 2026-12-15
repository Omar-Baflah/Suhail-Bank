"""Prepare a fresh Dify 1.21.0 Compose checkout and verify host bindings."""

import json
import secrets
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STACK = ROOT / ".local/dify/docker"


def prepare():
    settings = {
        "COMPOSE_PROFILES": "weaviate,postgresql,collaboration",
        "EXPOSE_NGINX_PORT": "127.0.0.1:8080",
        "EXPOSE_NGINX_SSL_PORT": "127.0.0.1:8443",
        "EXPOSE_PLUGIN_DEBUGGING_PORT": "5003",
        "WEAVIATE_DISABLE_TELEMETRY": "true",
        "NEXT_TELEMETRY_DISABLED": "1",
        "CHECK_UPDATE_URL": "",
        "FORCE_VERIFYING_SIGNATURE": "true",
        "PLUGIN_PYTHON_ENV_INIT_TIMEOUT": "900",
    }
    for key in [
        "DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN",
        "SECRET_KEY",
        "DB_PASSWORD",
        "REDIS_PASSWORD",
        "PLUGIN_DAEMON_KEY",
        "PLUGIN_DIFY_INNER_API_KEY",
        "CODE_EXECUTION_API_KEY",
    ]:
        settings[key] = secrets.token_hex(32)
    settings["SANDBOX_API_KEY"] = settings["CODE_EXECUTION_API_KEY"]
    override = "docker-compose.override.yaml"
    if (STACK / override).exists():
        raise FileExistsError(override)
    with (STACK / ".env").open("x", encoding="utf8") as stream:
        for key, value in settings.items():
            stream.write(f"{key}={value}\n")
    with (STACK / override).open("xb") as stream:
        stream.write((ROOT / "app" / override).read_bytes())


def check():
    raw = subprocess.check_output(
        ["docker", "compose", "-p", "suhail", "config", "--format", "json"], cwd=STACK
    )
    bindings = [
        (name, port.get("host_ip"), str(port["published"]))
        for name, service in json.loads(raw)["services"].items()
        for port in service.get("ports", [])
    ]
    if sorted(bindings) != [
        ("nginx", "127.0.0.1", "8080"),
        ("nginx", "127.0.0.1", "8443"),
        ("plugin_daemon", "127.0.0.1", "5003"),
    ]:
        raise RuntimeError("Unexpected port bindings. Review Compose privately.")


if __name__ == "__main__":
    if not (STACK / ".env").exists():
        prepare()
    check()
