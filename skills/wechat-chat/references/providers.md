# Provider reference

## Capability matrix

| Capability | WeClaw | agent-wechat (`wx`) |
| --- | --- | --- |
| Route incoming messages to Codex or another Agent | Yes | Through its OpenClaw/Wechaty integration |
| Start, stop, and QR login | Yes | Yes |
| Proactive text or media send | Yes | Yes |
| List chats and read message history | Not exposed by this wrapper | Yes |
| Main runtime | Native Go binary or Docker | Docker-hosted WeChat Linux client |

## WeClaw

- Source: <https://github.com/fastclaw-ai/weclaw>
- Best fit: use WeChat as a conversational front end for Codex, Claude Code, Gemini, Kimi, Cursor, OpenCode, or OpenClaw.
- Security: keep its local API on loopback. Do not add permission-bypass flags to hosted Agents.
- Licensing: the repository includes MIT text while its README also says personal learning only. Resolve that discrepancy before commercial use.
- Installation: use `scripts/install_weclaw.py` after explicit approval. It installs a pinned release from this repository, verifies a pinned SHA-256 digest, and does not log in or start the service. Never pipe a remote install script to a shell.

## agent-wechat

- Source: <https://github.com/thisnick/agent-wechat>
- Best fit: deterministic chat discovery, message-history reads, and proactive sends through `wx`.
- Security: use `scripts/agent_wechat_runtime.py` instead of upstream `wx up`. The bundled runtime wrapper pins image `0.11.15` by digest, binds port 6174 only to loopback, grants `SYS_PTRACE` with relaxed seccomp, and omits `NET_ADMIN` when no transparent proxy is requested.
- Login UI: use `scripts/agent_wechat_login.js`. It opens a temporary loopback-only QR page, keeps the provider token server-side, follows QR refresh events, and exits after login or timeout. Do not expose the upstream noVNC page for routine login.
- Licensing: verify the current repository license and intended usage before adoption.
- Installation: install fixed CLI version `@agent-wechat/cli@0.11.15` from the official npm registry with lifecycle scripts disabled. The public repository and npm metadata currently declare no license; obtain explicit acceptance before adoption.

## Tencent OpenClaw channel

- Source: <https://github.com/Tencent/openclaw-weixin>
- Best fit: users already running OpenClaw.
- This is an OpenClaw channel plugin rather than the generic runtime used by the wrapper. Prefer it over an extra bridge when the user's host is exclusively OpenClaw.

## Provider changes

Provider CLIs can change. Before modifying command mappings, check the installed binary version and upstream documentation. Keep subprocess calls argument-based; never interpolate message text or recipient IDs into shell commands.
