#!/usr/bin/env python3
"""Provider-neutral, confirmation-gated wrapper for WeChat Agent bridges."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


PROVIDERS = {
    "weclaw": "weclaw",
    "agent-wechat": "wx",
}

WX_ONLY = {"chats", "find", "read"}
WRITE_COMMANDS = {"start", "stop", "login", "send"}


def installed(provider: str) -> str | None:
    return shutil.which(PROVIDERS[provider])


def choose_provider(requested: str, command: str) -> str:
    if requested != "auto":
        if command in WX_ONLY and requested != "agent-wechat":
            raise RuntimeError(f"{command} is only supported by agent-wechat")
        if not installed(requested):
            raise RuntimeError(
                f"Provider {requested!r} is not installed; expected binary "
                f"{PROVIDERS[requested]!r}"
            )
        return requested

    candidates = ["agent-wechat"] if command in WX_ONLY else ["weclaw", "agent-wechat"]
    for provider in candidates:
        if installed(provider):
            return provider
    expected = ", ".join(PROVIDERS[p] for p in candidates)
    raise RuntimeError(f"No compatible provider installed; expected one of: {expected}")


def run(argv: list[str]) -> int:
    completed = subprocess.run(argv, check=False)
    return completed.returncode


def require_confirmation(args: argparse.Namespace) -> None:
    if args.command in WRITE_COMMANDS and not args.confirm:
        raise RuntimeError(
            f"{args.command} changes external state; preview the exact action, "
            "obtain user confirmation, then pass --confirm"
        )


def doctor() -> int:
    print("WeChat provider diagnostics")
    found = False
    for provider, binary in PROVIDERS.items():
        path = installed(provider)
        state = path or "not installed"
        print(f"- {provider}: {state} (binary: {binary})")
        found = found or bool(path)
    print(f"- WeClaw config: {Path.home() / '.weclaw' / 'config.json'}")
    print(f"- agent-wechat config: {Path.home() / '.config' / 'agent-wechat'}")
    return 0 if found else 2


def provider_command(provider: str, args: argparse.Namespace) -> list[str]:
    binary = PROVIDERS[provider]
    command = args.command

    if provider == "weclaw":
        mapping = {
            "status": [binary, "status"],
            "start": [binary, "start"],
            "stop": [binary, "stop"],
            "login": [binary, "login"],
        }
        if command in mapping:
            return mapping[command]
        if command == "send":
            result = [binary, "send", "--to", args.target]
            if args.text:
                result.extend(["--text", args.text])
            if args.media:
                result.extend(["--media", args.media])
            return result

    if provider == "agent-wechat":
        runtime = str(Path(__file__).with_name("agent_wechat_runtime.py"))
        clean_login = str(Path(__file__).with_name("agent_wechat_login.js"))
        mapping = {
            "status": [binary, "status"],
            "start": [sys.executable, runtime, "up", "--confirm"],
            "stop": [sys.executable, runtime, "down", "--confirm"],
            "login": ["node", clean_login],
            "chats": [binary, "chats", "list"],
        }
        if command in mapping:
            return mapping[command]
        if command == "find":
            return [binary, "contacts", "find", args.query]
        if command == "read":
            return [binary, "messages", "list", args.chat_id]
        if command == "send":
            if args.text and args.media:
                raise RuntimeError(
                    "agent-wechat text and media must be sent as separate confirmed operations"
                )
            result = [binary, "messages", "send", args.target]
            if args.text:
                result.extend(["--text", args.text])
            else:
                result.extend(["--image", args.media])
            return result

    raise RuntimeError(f"Unsupported operation {command!r} for provider {provider!r}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Safely operate a WeClaw or agent-wechat runtime."
    )
    parser.add_argument(
        "--provider",
        choices=["auto", "weclaw", "agent-wechat"],
        default="auto",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("doctor")
    subparsers.add_parser("status")

    for name in ("start", "stop", "login"):
        operation = subparsers.add_parser(name)
        operation.add_argument("--confirm", action="store_true")

    subparsers.add_parser("chats")

    find_parser = subparsers.add_parser("find")
    find_parser.add_argument("query")

    read_parser = subparsers.add_parser("read")
    read_parser.add_argument("chat_id")

    send_parser = subparsers.add_parser("send")
    send_parser.add_argument("--target", required=True)
    payload = send_parser.add_mutually_exclusive_group(required=True)
    payload.add_argument("--text")
    payload.add_argument("--media")
    send_parser.add_argument("--confirm", action="store_true")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "doctor":
        return doctor()

    try:
        require_confirmation(args)
        provider = choose_provider(args.provider, args.command)
        return run(provider_command(provider, args))
    except RuntimeError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
