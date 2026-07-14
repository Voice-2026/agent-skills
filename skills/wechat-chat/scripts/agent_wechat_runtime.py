#!/usr/bin/env python3
"""Run agent-wechat with a pinned image and loopback-only API binding."""

from __future__ import annotations

import argparse
import json
import secrets
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


CONTAINER = "agent-wechat"
IMAGE = "ghcr.io/thisnick/agent-wechat@sha256:31a4e351c191bcbfc75e5c10be51e207d22a3eedd97f3ff56ad579fcce717b24"
PORT = 6174
TOKEN_PATH = Path.home() / ".config" / "agent-wechat" / "token"


def run(argv: list[str], *, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        check=False,
        text=True,
        capture_output=capture,
    )


def require_docker() -> None:
    if not shutil.which("docker"):
        raise RuntimeError("Docker is not installed")
    result = run(["docker", "info"], capture=True)
    if result.returncode:
        raise RuntimeError("Docker daemon is not available")


def ensure_token() -> None:
    if TOKEN_PATH.is_file() and TOKEN_PATH.read_text().strip():
        return
    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_PATH.write_text(secrets.token_hex(32) + "\n")
    TOKEN_PATH.chmod(0o600)


def container_id() -> str | None:
    result = run(
        ["docker", "ps", "-aq", "--filter", f"name=^{CONTAINER}$"],
        capture=True,
    )
    value = result.stdout.strip()
    return value or None


def inspect_container() -> dict | None:
    if not container_id():
        return None
    result = run(["docker", "inspect", CONTAINER], capture=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Cannot inspect container")
    return json.loads(result.stdout)[0]


def loopback_binding(info: dict) -> bool:
    bindings = info.get("NetworkSettings", {}).get("Ports", {}).get(f"{PORT}/tcp")
    if not bindings:
        return False
    return all(item.get("HostIp") in {"127.0.0.1", "::1"} for item in bindings)


def show_plan() -> None:
    print(f"image: {IMAGE}")
    print(f"container: {CONTAINER}")
    print(f"API/VNC binding: 127.0.0.1:{PORT}")
    print("security: seccomp=unconfined, cap-add=SYS_PTRACE")
    print("volumes: agent-wechat-data, agent-wechat-wechat-home")
    print(f"token: {TOKEN_PATH} (mode 0600, mounted read-only)")
    print("NET_ADMIN: not granted")


def wait_for_health(timeout: int = 60) -> None:
    deadline = time.monotonic() + timeout
    url = f"http://127.0.0.1:{PORT}/health"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    print("agent-wechat health: ok")
                    return
        except OSError:
            time.sleep(1)
    raise RuntimeError("agent-wechat did not become healthy within 60 seconds")


def up(confirm: bool) -> int:
    if not confirm:
        raise RuntimeError("starting the privileged container requires --confirm")
    require_docker()
    info = inspect_container()
    if info:
        if not loopback_binding(info):
            raise RuntimeError(
                "Existing agent-wechat container is not loopback-only; remove it after approval"
            )
        if info.get("State", {}).get("Running"):
            print("agent-wechat is already running with loopback-only binding")
            wait_for_health()
            return 0
        result = run(["docker", "start", CONTAINER])
        if result.returncode:
            raise RuntimeError("Failed to start existing agent-wechat container")
        wait_for_health()
        return 0

    ensure_token()
    pull = run(["docker", "pull", IMAGE])
    if pull.returncode:
        raise RuntimeError("Failed to pull pinned agent-wechat image")
    command = [
        "docker",
        "run",
        "-d",
        "--name",
        CONTAINER,
        "--security-opt",
        "seccomp=unconfined",
        "--cap-add=SYS_PTRACE",
        "-p",
        f"127.0.0.1:{PORT}:{PORT}",
        "-v",
        f"{CONTAINER}-data:/data",
        "-v",
        f"{CONTAINER}-wechat-home:/home/wechat",
        "-v",
        f"{TOKEN_PATH}:/data/auth-token:ro",
        IMAGE,
    ]
    started = run(command)
    if started.returncode:
        raise RuntimeError("Failed to create agent-wechat container")
    wait_for_health()
    return 0


def down(confirm: bool) -> int:
    if not confirm:
        raise RuntimeError("stopping and removing the container requires --confirm")
    require_docker()
    if not container_id():
        print("agent-wechat container is absent")
        return 0
    stopped = run(["docker", "stop", CONTAINER])
    removed = run(["docker", "rm", CONTAINER])
    if stopped.returncode or removed.returncode:
        raise RuntimeError("Failed to stop and remove agent-wechat container")
    print("agent-wechat container stopped and removed; persistent volumes preserved")
    return 0


def status() -> int:
    require_docker()
    info = inspect_container()
    if not info:
        print("agent-wechat container: absent")
        return 2
    running = bool(info.get("State", {}).get("Running"))
    safe = loopback_binding(info)
    print(f"agent-wechat container: {'running' if running else 'stopped'}")
    print(f"loopback-only binding: {'yes' if safe else 'no'}")
    return 0 if running and safe else 2


def main() -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("plan")
    for name in ("up", "down"):
        operation = subparsers.add_parser(name)
        operation.add_argument("--confirm", action="store_true")
    subparsers.add_parser("status")
    args = parser.parse_args()
    try:
        if args.command == "plan":
            show_plan()
            return 0
        if args.command == "up":
            return up(args.confirm)
        if args.command == "down":
            return down(args.confirm)
        return status()
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
