# harness-starter

开箱即用的 **AI 原生研发底座与验收 Harness 模板仓库**（Python + TypeScript 双栈，原生兼容 **Claude Code / Antigravity / Cursor / Codex**）。

把本仓库设为新项目模板（**Use this template**），或通过一键脚本注入已有仓库后，AI 将自动按**土豆姐（`@poteto`）信任倒金字塔 + OpenAI Harness Engineering + 大厂 AICR 评分体系**进行开发、自检、进化规则与提交验收。

---

## 四段式端到端验收流程

```mermaid
flowchart LR
    S1["1. Harness 工作空间<br/>.harness/ 自进化规则库<br/>/reframe-spec 短规格"] --> S2["2. 本地开发 + AICR 自愈<br/>/aicr 大厂评分体系<br/>本地 local-gate 硬门禁"]
    S2 -->|"Score < 85 或有 L0/L1"| S2
    S2 -->|"APPROVE & Gate 全绿"| S3["3. Push 进入 CI/CD<br/>AST 结构门禁 + 单测/对抗测<br/>PR 证据模板校验"]
    S3 -->|"CI 失败"| S2
    S3 -->|"CI 全绿"| S4["4. 模块 Owner 验收<br/>CODEOWNERS 路由终审<br/>/evolve-rule 反哺规则库"]
    S4 -.->|"新坑毕业为 Lint/单测"| S1
```

---

## 核心设计原则

1. **倒置信任金字塔（`@poteto` 土豆姐原则）**：
   **干净架构与唯一安全入口 > 机械门禁（AST Lint / 类型 / 合约测试 / CI）> 实证输出（Empirical Proof）> 自然语言文档**。
   绝不在 `CLAUDE.md` / `AGENTS.md` 堆几十页软警告——文档严格限长（`AGENTS.md <= 80 行`），凡是能被机器拦住的坑，必须毕业成代码检查。
2. **Guides + Sensors 闭环（OpenAI Harness Engineering）**：
   每条自定义结构检查（`harness/checks/`）的报错信息都自带**可执行修复指引（Actionable Remediation）**，报错即教 AI 如何按项目规范自愈。
3. **大厂级 `aicr` 本地代码评审评分体系**：
   融合 **Anthropic Code Review**（多视角发现 + 对抗式核验 + **置信度 ≥ 80%** 降噪门禁）、**Google Critique**（4 维 100 分标尺 + `L0/L1/L2` 分级）、**ByteDance 左移自愈**（本地先处理干净再 push）与 **Alibaba Kitta**（项目踩坑知识库检索 + 全库同类横向清扫）。
4. **自进化规则目录（`.harness/`）**：
   开箱预置来自真实多轮生产审计提炼的 **7 大高发缺陷类踩坑库**（用户文件覆盖、连接池死锁/锁序、Opt-out 隐私隔离、`\x00`/Zip-Bomb/XSS、Undo/工作流确定性、前端异步作用域、LLM/多模态预算与评测），并配有 `/evolve-rule` 技能持续沉淀新坑。

---

## 30 秒快速开始

### 方式 A：创建全新项目（推荐）

1. 在 GitHub 点击本仓库右上角 **Use this template → Create a new repository**；
2. 克隆到本地后，按项目目录修改 `harness/config.json` 与 `.github/CODEOWNERS`；
3. 运行一次本地门禁确认环境就绪：
   ```powershell
   # Windows (PowerShell)
   .\scripts\local-gate.ps1
   ```
   ```bash
   # macOS / Linux
   ./scripts/local-gate.sh
   ```

### 方式 B：一键注入已有项目

```powershell
# Windows (PowerShell) — 在目标项目根目录执行
git clone --depth 1 https://github.com/jiaruihu984/harness-starter.git .tmp-harness
.\.tmp-harness\scripts\bootstrap.ps1 -Target .
Remove-Item -Recurse -Force .tmp-harness
```

```bash
# macOS / Linux — 在目标项目根目录执行
git clone --depth 1 https://github.com/jiaruihu984/harness-starter.git .tmp-harness
./.tmp-harness/scripts/bootstrap.sh .
rm -rf .tmp-harness
```

---

## 仓库目录结构

```text
.
├── AGENTS.md                        # 全 Agent 统一极简地图（<= 80 行，OpenAI/AAIF 标准）
├── CLAUDE.md                        # Claude Code 精简入口（<= 40 行）
├── .cursor/rules/harness.mdc        # Cursor 自动加载指针
├── .agents/skills/                  # Antigravity / Codex / Open Agent 技能集（与 .claude/skills 同步）
├── .claude/skills/                  # Claude Code 技能集
│   ├── aicr/SKILL.md                # 大厂级 AI Code Review 评分 + 本地自愈闭环
│   ├── reframe-spec/SKILL.md        # 反向采访 -> 短规格文档（/reframe + /to-spec）
│   ├── evolve-rule/SKILL.md         # 踩坑毕业：横向清扫 -> 踩坑卡 -> 机械 Lint/测试
│   ├── horizontal-sweep/SKILL.md    # 按缺陷类别全库横向穷举清扫 + 覆盖矩阵
│   └── no-prose/SKILL.md            # 上下文去噪：清过期 Spec、坏注释与死代码
├── .harness/
│   ├── invariants.md                # 7 条宪法级不变量（每条绑定机械检查 ID）
│   ├── boundaries.md                # 分层依赖 DAG + 禁用裸 API -> 安全原语对照表
│   ├── evolution-log.md             # 规则自进化生命周期台账
│   ├── pitfalls/                    # 按 7 大缺陷类归档的自进化踩坑知识库
│   └── templates/                   # feature-spec / mr-evidence / pitfall-entry 模板
├── harness/
│   ├── config.json                  # 项目目录、层级 DAG、安全原语白名单配置
│   └── checks/
│       ├── check_harness_integrity.py  # 检查文档限长、不变量绑定、skills 双目录一致
│       ├── check_python_invariants.py  # Python AST 结构门禁（自带修复指令）
│       ├── check_ts_invariants.mjs     # TypeScript/JS 零依赖结构门禁（自带修复指令）
│       ├── selftest.py                 # 门禁自身正/反用例回归自测
│       └── test_templates/             # 开箱即用的 5 个高价值对抗测试模板
├── scripts/
│   ├── local-gate.ps1 / .sh         # Push 前一键本地硬门禁
│   └── bootstrap.ps1 / .sh          # 将本底座无损注入已有项目
└── .github/
    ├── CODEOWNERS                   # 模块 Owner 验收路由模板
    ├── PULL_REQUEST_TEMPLATE.md     # 强制附带 AICR 分数与实证输出的 MR 模板
    └── workflows/ci-gate.yml        # GitHub Actions CI/CD 门禁流水线
```

---

## 日常开发口令速查

| 阶段 | 对 AI 说 / 调用的 Skill | 产出 |
|---|---|---|
| 需求开工 | `/reframe-spec` | 反向采访边界与失败矩阵 → `.harness/tasks/<slug>.md` |
| 编码与测试 | 遵循 `AGENTS.md` | 先写红灯复现/对抗测试 → 走安全原语实现 → 跑通 `local-gate` |
| Push 前本地 CR | `/aicr` | 100 分大厂标尺打分 + 置信度 ≥ 80% 核验 + 本地修清 L0/L1 |
| 踩坑后进化 | `/evolve-rule` | 全库同类清扫 + 新增踩坑卡 + 落地 AST/单测门禁 |
| 里程碑体检 | `/horizontal-sweep` + `/no-prose` | 全库按类扫描覆盖矩阵 + 清理过时文档与坏味道注释 |
