---
name: wechat-chat
description: Safely connect AI agents to personal WeChat through a provider-neutral workflow. Use when the user asks to install a verified WeClaw runtime; connect Codex, Claude Code, OpenClaw, or another agent to WeChat; check a WeChat bridge; log in; list chats; read requested messages; or send text, images, and files through WeClaw or agent-wechat.
---

# WeChat Chat

Use the bundled wrapper to keep the Agent workflow independent of a particular host. Treat WeClaw and agent-wechat as external runtimes; never copy account credentials into this Skill.

## Safety contract

- Run `doctor` and `status` without confirmation because they are read-only.
- Before installing or replacing a provider binary, show the version, source, destination, checksum policy, and affected files. Obtain explicit confirmation.
- Read only the chat or message range the user requested. Do not enumerate unrelated conversations.
- Before `start`, `stop`, or `login`, explain the local/runtime state change and obtain explicit confirmation.
- Before `send`, show the exact recipient ID, text, and media path or URL. Obtain explicit confirmation for that exact payload.
- Never bypass Agent permission prompts, install a provider, scan a QR code, or expose a local API beyond loopback without explicit approval.
- Never print or persist tokens, QR payloads, session files, chat content, or contact identifiers beyond what the task requires.

## Choose a provider

Run:

```bash
python3 scripts/wechat_chat.py doctor
```

Selection rules:

1. Prefer `weclaw` for routing incoming WeChat messages to Codex, Claude Code, or another supported Agent.
2. Prefer `agent-wechat` (`wx`) when the user needs ordinary contacts, personal chats, groups, or message-history access.
3. With `--provider auto`, the wrapper chooses a provider that supports the requested operation.
4. If no provider is installed, read [references/providers.md](references/providers.md), report the options and risks, and wait for confirmation before installation.

## Install WeClaw when missing

Check without changing the machine:

```bash
python3 scripts/install_weclaw.py --check
python3 scripts/install_weclaw.py --dry-run
```

After the user confirms the displayed version, official source, SHA-256 policy, and `~/.local/bin/weclaw` destination, run:

```bash
python3 scripts/install_weclaw.py --confirm
```

The installer supports macOS and Linux on arm64 or amd64, downloads a pinned official release, verifies a pinned SHA-256 digest, and installs atomically. It never logs in, starts WeClaw, or replaces an existing binary. Use `--force --confirm` only after separate approval to replace the destination binary.

## Read-only operations

```bash
python3 scripts/wechat_chat.py status
python3 scripts/wechat_chat.py --provider agent-wechat chats
python3 scripts/wechat_chat.py --provider agent-wechat find "contact or group"
python3 scripts/wechat_chat.py --provider agent-wechat read CHAT_ID
```

`find` searches ordinary contacts by nickname or remark. Use `chats` to locate existing group or direct-message conversations. `weclaw` routes incoming messages to the configured Agent but cannot access the personal address book or ordinary chats.

## State-changing operations

Only add `--confirm` after the user confirms the exact action:

```bash
python3 scripts/wechat_chat.py start --confirm
python3 scripts/wechat_chat.py login --confirm
python3 scripts/wechat_chat.py stop --confirm
```

For `agent-wechat`, `login` opens a temporary loopback-only page that displays only a clean QR code and the current login state. The page refreshes when the provider emits a new QR code and closes its local server after success or timeout. The provider token stays server-side and is never embedded in the page. Let the user scan the QR code personally; do not capture or relay its payload.

For `agent-wechat`, `start` uses `scripts/agent_wechat_runtime.py`: pin the container image digest, bind API/VNC to `127.0.0.1:6174`, grant `SYS_PTRACE` with unconfined seccomp, and omit `NET_ADMIN`. Do not run upstream `wx up`, which exposes port 6174 on all host interfaces.

## Send a message

Resolve and display the provider-specific recipient ID first. Then preview the payload and ask for confirmation.

```bash
python3 scripts/wechat_chat.py send --target RECIPIENT_ID --text "message" --confirm
python3 scripts/wechat_chat.py send --target RECIPIENT_ID --media /absolute/path/image.png --confirm
```

Use a stable ID, not an ambiguous display name. For `agent-wechat`, send text and media as separate confirmed operations.

## Failure handling

- If provider detection fails, run `doctor`; do not silently install anything.
- If the installer does not support the current platform or checksum verification fails, stop. Do not fall back to an unverified binary or `curl | sh`.
- If authentication expires, stop and request confirmation before `login`.
- If a recipient cannot be resolved uniquely, ask the user to choose; do not guess.
- If sending fails, report the command exit status and do not retry a write automatically.
- If provider behavior differs from this Skill, inspect the installed provider version and its official documentation before adapting commands.
