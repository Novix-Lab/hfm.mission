<p align="center">
  <a href="https://hf-mission.com">
    <img src="assets/hfm-banner.svg?v=2" alt="Human Frontier Mission — hfm.mission" width="100%" />
  </a>
</p>

<p align="center">
  <a href="spec/mission-spec-v0.1.md"><img src="https://img.shields.io/badge/spec-v0.1-9AC554?style=flat-square&labelColor=111314" alt="Spec v0.1" /></a>
  <a href="spec/mission-spec-v0.1.md"><img src="https://img.shields.io/badge/harbor-compatible-F2F3EB?style=flat-square&labelColor=111314" alt="Harbor-compatible" /></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-F2F3EB?style=flat-square&labelColor=111314" alt="Python 3.11+" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-F2F3EB?style=flat-square&labelColor=111314" alt="MIT License" /></a>
</p>

<p align="center">
  <a href="https://hf-mission.com"><strong>官网平台</strong></a> ·
  <a href="spec/mission-spec-v0.1.md">格式规范</a> ·
  <a href="skills/hfm-mission/SKILL.md">Agent Skill</a> ·
  <a href="spec/schemas/">JSON Schema</a> ·
  <a href="examples/">示例题包</a>
</p>

<p align="center">
  <a href="README.md">English</a> · <strong>简体中文</strong>
</p>

---

## 简介

**`.mission`** 是面向 **[Human Frontier Mission（HFM）](https://hf-mission.com)** 设计的确定性、Harbor 兼容前沿科研挑战包格式，用于将可验证的科学、数学或工程研究问题打包为自包含容器题包（包含 `mission.toml` 与自动同步的 `task.toml`、运行环境、确定性校验器及可选参考解法）。

- **确定性打包 & 兼容 Harbor** — 生成字节级可复现的 `tar.gz` 归档（`mtime=0`、字典序、`mission.manifest.json` 置于首项并记录全文件 SHA-256），可直接用于上游 `harbor run`。
- **离线 4 项 Docker 验收** — 在断网、非 root 容器内自动校验装置故障（双出口契约）、空提交/起步基线、参考解法增益以及防伪造 `reward.json` 作弊检测。
- **双范式支持** — 同时支持标量指标优化（`opt`，含噪声敏感问题）与面向开放前沿问题的里程碑拆解 / 进度地图校验器（`milestone`，Progress Map Schema v0.2）。
- **统一本地 HTML 可视化预览（`hfm preview`）** — 出完题后一键在 `http://127.0.0.1:8787` 启动离线单文件可视化报告（也支持 `--no-serve --out` 导出便携 HTML），统一展示标量基准阶梯 / 交互式进度地图泳道、4 项 Docker 验收矩阵、静态检查门禁、隔离边界与源码浏览器。
- **原生 Agent Skill & 统一 CLI** — 通过 `npx skills` 一键接入 Claude Code、Codex、Cursor、Antigravity 等编码智能体，也可通过 `uv` / `pip` 独立安装命令行工具。

---

## 安装

### 方式一：安装 Agent Skill（推荐给编码智能体）

```bash
npx skills add Novix-Lab/hfm.mission
```

一次安装即可获得两个开箱即用的斜杠命令 Skill（内置自包含 `hfm` CLI，无需额外配置）：
- [`/hfm-mission`](skills/hfm-mission/SKILL.md) — 完整选题、出题、离线验收、打包与提交工作流
- [`/hfm-preview`](skills/hfm-preview/SKILL.md) — 一键在 `localhost` 可视化题目（或导出离线单文件 HTML）

### 方式二：独立安装 `hfm` CLI

```bash
uv tool install git+https://github.com/Novix-Lab/hfm.mission.git
# 或从本地克隆安装：
uv tool install .
```

运行环境需要 **Python 3.11+** 以及 **Docker**（用于离线执行 `hfm mission test`）。

---

## 快速上手

```bash
# 1. 配置个人 HFM API Key（在 https://hf-mission.com/live/api-keys 创建）
hfm auth set-key hfm_your_key_here --default
hfm auth whoami

# 2. 初始化新挑战工作区（范式支持 opt | milestone）
hfm mission init my-problem --paradigm opt --tag optimization

# 3. （可选）将大型数据集或预训练权重（>200 MB）上传至 HFM 资产暂存区
hfm asset push ./data/dev --id dev-data --kind dataset --visibility public --mission-dir ./my-problem

# 4. 运行离线断网、非 root Docker 4 项验收并实测基线分数
hfm mission test ./my-problem --update-baseline

# 5. 本地可视化预览（localhost HTML 报告）、严格静态检查、确定性打包并查验 Mission Card
hfm preview ./my-problem
hfm mission lint ./my-problem
hfm mission pack ./my-problem --view authoring --out my-problem.mission
hfm mission inspect my-problem.mission

# 6. 提交至 HFM 审核并查看状态
hfm mission submit my-problem.mission
hfm mission status <submission_id>
```

> 任意子命令均支持 `--json` 机器可读输出；可通过 `--profile <name>` 与 `hfm auth profiles` 管理多个 HFM 服务端点。

---

## 题包结构

```text
<slug>.mission
└── <slug>/
    ├── mission.manifest.json    # 首项文件：格式版本、视图、全文件 SHA-256 清单与本地验收证据
    ├── mission.toml             # 权威元数据（范式、评估指标、资源、展示卡片与 [[assets]]）
    ├── task.toml                # 自动同步的上游 Harbor 任务配置（`hfm mission sync`）
    ├── instruction.md           # 面向研究者的题面说明（严禁泄露隐藏测试数据）
    ├── environment/
    │   └── Dockerfile           # glibc >= 2.28 运行时（禁用 alpine/distroless/busybox，避免 USER）
    ├── tests/
    │   ├── test.sh              # 实现双出口契约（Dual-Exit Contract）的确定性校验器
    │   └── hidden/              # [仅 authoring 视图] 留出隐藏真值（平台侧自动剥离并密封）
    ├── solution/
    │   ├── solve.sh             # [仅 authoring 视图] 参考解法（Oracle）
    │   └── starter.sh           # [可选，仅 authoring 视图] 基线起步脚本
    └── milestone/
        └── seed/                # [仅 milestone 范式] 初始进度地图 JSONL 快照
```

### 题包视图（Views）

| 视图 | 用途 | 组织方私有文件（`solution/`、`tests/hidden/`） |
| --- | --- | --- |
| `authoring` | 本地验收与受信任提交至 HFM | 本地保留；平台运行参赛沙箱前在服务端自动剥离并密封 |
| `sealed` | 平台安全执行视图 | 已移除明文私有文件；需要隐藏评测时携带加密 `tests/hidden.enc` + `tests/heldout.json` |
| `public` | 公开 Mission Card 下载与复现 | 完全移除私有与隐藏文件，仅含公开可见内容 |

---

## 支持的研究范式

| 范式 | 适用场景 | 校验器产物 |
| --- | --- | --- |
| `opt` | 具有明确数值目标的算法、机器学习、科学与系统优化挑战 | `reward.json`（`{"reward": <有限数值>}`），对照实测 `baseline` 与目标 `threshold` |
| `milestone` | 可拆解为可验证子目标的前沿开放难题（如 Lean 4 形式化证明） | `milestone_entries.json`，对照只读挂载的 `MILESTONE_SNAPSHOT_DIR`（进度地图 v0.2） |

完整的容器规范、双出口校验契约、Dockerfile 红线与 `[[assets]]` 大资产声明见 [spec/mission-spec-v0.1.md](spec/mission-spec-v0.1.md)。

---

## CLI 命令一览

| 命令组 | 功能说明 |
| --- | --- |
| `hfm auth` | `set-key`、`login`、`whoami`、`create-key`、`list-keys`、`revoke-key`、`profiles` |
| `hfm mission` | `init`、`sync`、`lint`、`test`、`pack`、`inspect`、`preview`、`submit`、`status`、`list` |
| `hfm preview <target>` | 在 `localhost` 启动统一本地 HTML 可视化预览（支持 `--no-serve --out` 导出单文件 HTML） |
| `hfm asset` | `push`、`list`、`delete` 内容寻址大型数据集与模型权重 |
| `hfm live` | `list`、`overview`、`board`、`tasks`、`experiments`、`trees`、`milestone` |
| `hfm watch <task_id>` | 实时跟踪任务阶段与状态直至结束 |
| `hfm result <task_id>` | 查看最终得分、隔离复验结果与构建镜像摘要 |
| `hfm debug` | `ls`、`read`、`traj`、`artifacts`、`build-logs`、`task` |

完整命令示例见 [`skills/hfm-mission/references/hfm-cli-workflow.md`](skills/hfm-mission/references/hfm-cli-workflow.md)。

---

## 示例题包

仓库内置两个经过完整校验的可运行示例：

| 示例 | 范式 | 校验模式 | 说明 |
| --- | --- | --- | --- |
| [`examples/optimization-cpu`](examples/optimization-cpu/) | `opt` | `same-sandbox` | CPU 加权装箱优化挑战，附带起步脚本与参考解法 |
| [`examples/clean-verify-sealed`](examples/clean-verify-sealed/) | `opt` | `clean-sandbox` | 带隐藏真值（`tests/hidden/`）的隔离复验回归挑战 |

可在本地直接对任意示例运行严格检查与离线 Docker 4 项验收：

```bash
hfm mission lint examples/optimization-cpu
hfm mission test examples/optimization-cpu
hfm preview examples/clean-verify-sealed
```

---

## 仓库目录

```text
.
├── assets/                # 官方品牌标志与 README Banner 矢量图
├── spec/                  # .mission v0.1 格式规范与 JSON Schema（题包、清单、错误码）
├── src/hfm_cli/           # 统一 `hfm` CLI（Python 3.11+）
├── skills/
│   ├── hfm-mission/       # `/hfm-mission` Agent Skill（SKILL.md、参考文档与内置 CLI）
│   └── hfm-preview/       # `/hfm-preview` 斜杠命令 Skill（localhost 本地可视化）
├── examples/              # 通过离线验收的示例挑战包
├── scripts/               # Skill 内置脚本同步与一致性检查工具
└── tests/                 # 端到端单测、Schema、打包、Docker 与 Mock API 测试
```

## 本地开发与测试

```bash
# 修改 src/hfm_cli/ 后同步更新 Skill 内置 CLI
python3 scripts/sync_skill_bundle.py

# 运行完整测试套件（检测到 Docker 时自动执行离线 4 项容器验收）
python3 -m unittest discover -s tests -v
```

## 开源协议

[MIT](LICENSE)

---

<p align="center">
  <a href="https://hf-mission.com">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/hfm-mark-dark.svg" />
      <source media="(prefers-color-scheme: light)" srcset="assets/hfm-mark-light.svg" />
      <img src="assets/hfm-mark-light.svg" alt="Human Frontier Mission" width="28" />
    </picture>
  </a>
</p>
