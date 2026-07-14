# agent-skills

个人维护的通用 Agent Skills 集合。仓库采用多 Skill 结构，每个 Skill 都位于 `skills/<skill-name>/`，可以通过 `npx skills` 单独安装。

## 可用 Skills

| Skill | 用途 | 主要环境 |
| --- | --- | --- |
| [`clean-macos-disk`](skills/clean-macos-disk/SKILL.md) | 安全扫描、分析并分级清理 macOS 磁盘空间 | macOS、Python 3；部分功能需要 Docker 或 Homebrew |
| [`wechat-chat`](skills/wechat-chat/SKILL.md) | 通过 WeClaw 或 agent-wechat 安全连接个人微信 | Python 3.10+；部分功能需要 Node.js、Docker 和对应后端 CLI |

## 安装

要求 Node.js 18+ 和 `npx`。

先查看仓库中可安装的 Skills：

```bash
npx skills add Voice-2026/agent-skills --list
```

安装指定 Skill 到 Codex 全局目录：

```bash
npx skills add Voice-2026/agent-skills --skill clean-macos-disk -g -a codex
npx skills add Voice-2026/agent-skills --skill wechat-chat -g -a codex
```

省略 `--skill`、`-g` 或 `-a codex` 时，CLI 会提供交互式选择。若不希望发送匿名使用统计，可在命令前添加 `DISABLE_TELEMETRY=1`。

管理已安装的 Skills：

```bash
npx skills ls -g -a codex
npx skills update clean-macos-disk -g
npx skills update wechat-chat -g
npx skills remove clean-macos-disk -g -a codex
npx skills remove wechat-chat -g -a codex
```

更多参数见 [`npx skills` 文档](https://www.skills.sh/docs/cli)。如果本机已有同名的手动安装目录，请先备份并移走旧目录，避免与 `npx skills` 创建的目录或符号链接冲突。

## 使用

安装后重新打开 Agent 会话，然后直接描述目标。例如：

```text
用 clean-macos-disk 扫描磁盘空间，先不要删除。
```

```text
用 wechat-chat 检查微信连接状态，先不要启动或登录。
```

两个 Skill 都采用确认门禁：只读检查可以直接执行，安装、启停、登录、发送消息或删除文件等状态变更必须先展示影响并获得明确确认。完整规则以各 Skill 的 `SKILL.md` 为准。

## 仓库结构

```text
agent-skills/
├── README.md
└── skills/
    ├── clean-macos-disk/
    │   ├── SKILL.md
    │   ├── agents/
    │   ├── references/
    │   └── scripts/
    └── wechat-chat/
        ├── SKILL.md
        ├── agents/
        ├── references/
        └── scripts/
```

现有独立仓库 `Voice-2026/clean-macos-disk` 暂时保留，方便已有安装继续更新；新安装建议统一使用本仓库。
