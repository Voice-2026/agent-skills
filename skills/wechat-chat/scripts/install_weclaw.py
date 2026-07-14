#!/usr/bin/env python3
"""Install a pinned WeClaw release after explicit confirmation."""

from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path


REPOSITORY = "fastclaw-ai/weclaw"
VERSION = "v0.7.1"
BASE_URL = f"https://github.com/{REPOSITORY}/releases/download/{VERSION}"
SHA256 = {
    "weclaw_darwin_amd64": "25e0708f8dabaa9d8bf7c9f09e9ee7dbb1115d2b928c967b7ca12c192db6ae17",
    "weclaw_darwin_arm64": "c431cfb9fe964270442f535cd22417ac76dda9c97fb75f46d48ebc2f8e9dcb9a",
    "weclaw_linux_amd64": "dc1fa59bf4238eb89532f556b0896dc96f5493e039709d2c4b48b4b8b9b6c76a",
    "weclaw_linux_arm64": "6efdd2e58c05def52f2af679828d20131ba8f108ccba82d3cecf047aa86fd170",
}


def target_asset() -> str:
    systems = {"darwin": "darwin", "linux": "linux"}
    machines = {
        "arm64": "arm64",
        "aarch64": "arm64",
        "x86_64": "amd64",
        "amd64": "amd64",
    }
    system = systems.get(platform.system().lower())
    machine = machines.get(platform.machine().lower())
    if not system or not machine:
        raise RuntimeError(
            f"Unsupported platform: {platform.system()} {platform.machine()}; "
            "supported: macOS/Linux on arm64/amd64"
        )
    return f"weclaw_{system}_{machine}"


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def version_of(binary: Path) -> str:
    completed = subprocess.run(
        [str(binary), "version"],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    output = (completed.stdout or completed.stderr).strip()
    return output or f"version command exited {completed.returncode}"


def existing_binary(destination: Path) -> Path | None:
    discovered = shutil.which("weclaw")
    if discovered:
        return Path(discovered).resolve()
    if destination.is_file():
        return destination.resolve()
    return None


def show_plan(asset: str, destination: Path) -> None:
    print(f"version: {VERSION}")
    print(f"source: {BASE_URL}/{asset}")
    print(f"destination: {destination}")
    print(f"sha256: {SHA256[asset]}")
    print("post-install actions: none (no login, start, update, or message send)")


def download(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "wechat-chat-skill"})
    with urllib.request.urlopen(request, timeout=60) as response:
        with destination.open("wb") as output:
            shutil.copyfileobj(response, output)


def install(asset: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=".weclaw-install-", dir=destination.parent
    ) as temp_dir:
        downloaded = Path(temp_dir) / asset
        print(f"Downloading {BASE_URL}/{asset}")
        download(f"{BASE_URL}/{asset}", downloaded)
        actual = digest(downloaded)
        expected = SHA256[asset]
        if actual != expected:
            raise RuntimeError(
                f"SHA-256 mismatch for {asset}: expected {expected}, got {actual}"
            )
        downloaded.chmod(0o755)
        os.replace(downloaded, destination)

    installed_digest = digest(destination)
    if installed_digest != SHA256[asset]:
        raise RuntimeError("Installed binary failed post-install SHA-256 verification")
    print(f"Installed: {destination}")
    print(f"Verified: {installed_digest}")
    print(f"Runtime: {version_of(destination)}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Install the pinned, checksum-verified WeClaw runtime."
    )
    parser.add_argument(
        "--destination",
        type=Path,
        default=Path.home() / ".local" / "bin" / "weclaw",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="check current installation")
    mode.add_argument("--dry-run", action="store_true", help="show install plan only")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace the destination binary after separate approval",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    destination = args.destination.expanduser().resolve()

    try:
        asset = target_asset()
        current = existing_binary(destination)

        if args.check:
            if not current:
                print("WeClaw is not installed")
                return 2
            print(f"binary: {current}")
            print(f"runtime: {version_of(current)}")
            return 0

        show_plan(asset, destination)
        if args.dry_run:
            return 0

        if current and not args.force:
            print(f"Existing WeClaw preserved: {current}")
            print(f"Runtime: {version_of(current)}")
            return 0

        if not args.confirm:
            raise RuntimeError(
                "installation changes local files; obtain user confirmation, then pass --confirm"
            )
        if args.force and current and current != destination:
            print(f"Existing PATH binary will not be replaced: {current}")
        install(asset, destination)
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
