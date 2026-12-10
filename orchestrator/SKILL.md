---
name: orchestrator
description: 用 Herdr (hc) 与按需稀疏/完整 git worktree 组织多 Agent 的三种工作模式（含主干直改快验、轻量稀疏隔离、标准多波次并行）、测试解耦分级验收、零工作树只读评审和独占冒烟，供 Coordinator 跨仓库派工与验收使用。
---

# Coordinator 派工与验收（通用版）

作为 Coordinator（默认 Gemini / Antigravity），负责工作模式选择、任务拆分、按需计划辩论、波次编排、工作区隔离、边界核查与最终验收。
**仓库适配规则**：若当前仓库根目录存在 `docs/agents/orchestrator-workflow.md` 与 `tooling/sdd.py`，优先按其中的角色、波次、预设、模板与校验脚本执行；若不存在，则直接按本技能的通用 `git worktree` / `sparse-checkout` + `hc` + `git diff` 协议执行。

## 三种工作模式（按场景选择，不生造代号）

1. **模式 1 · 主干直改快验（Hotfix / Direct-on-Main，用户随时可显式调用）**
   - **适用**：改动点小但影响面广，或必须直接在主工作区完整工程（如复用 Unity `Library/` 缓存与本地大素材）跑完整实测并录测试视频（如手感/UI/节奏调参、单点热修）。
   - **触发**：用户显式调用（例如“主干直改快验”“直接在 main 上快改直验”“绕过 SDD 录视频验证”），且主工作区当前无其他并发写任务。收到显式调用后直接进入本模式，不强推完整 SDD 或新建大 worktree。
   - **流程**：不开新 worktree，绕过完整 SDD 四件套与多波次派工，直接「定位 → 修改 → 局部单测 + 完整工程实测/录屏 → 提交」。
   - **4 条安全底线**：
     1. 仅在用户显式调用且无主工作区并发写冲突时启用；
     2. 严禁修改共享契约（如 `contracts/`）、新增模块或触碰硬件/NPU 安全红线（触及即升级为模式 2/3）；
     3. 精准暂存本次修改文件（严禁 `git add -A` 混入无关脏文件），提交钩子（如 20KB 体积检查）照常生效；
     4. 在提交说明、回复或关联 Issue 记录最小实测证据（改动点、局部测试命令与结果、录屏视频路径与核验结论）；若仓库 PR CI 要求 `Spec:`，直推主干或在走 PR 时补极简规格。

2. **模式 2 · 轻量稀疏隔离（小范围 / 独立文件改动默认）**
   - **适用**：只改少数独立文件或单一模块（如文档、Skills、流程工具、局部纯逻辑），无需完整重型工程，但需要干净隔离或发规范 PR（避免污染主工作区或干扰并行对话）。
   - **流程**：使用 **L1 精准稀疏工作树**（仅检出目标文件 + 最小钩子闭包，不复制全仓数千文件）；折叠冗余波次为 1 波（单片或 2 路互斥并行）；跳过四轮跨模型辩论；执行 **Tier 1 局部精确测试** 与 **L0 零工作树只读评审**；SDD 仓库使用精简四件套。

3. **模式 3 · 标准多波次并行（大特性 / 跨模块 / 契约变更）**
   - **适用**：跨多个子系统、修改共享契约，或需要多 Worker 并行写不同模块。
   - **流程**：完整 SDD + 按需四轮跨模型计划辩论 + Wave 1/2/3/4；实现切片默认优先 **L2 模块级稀疏工作树** + **Tier 1 局部精确测试**，合入集成分支后由 Coordinator 统一执行 **1 次 Tier 2 受影响模块回归**；仅在 Wave 4 全流程冒烟或重型跨仓联调时使用完整工作树（L3）或主环境。

## 工作区四级隔离（L0–L3）

| 级别 | 方式 | 命令模板 | 适用场景 |
| --- | --- | --- | --- |
| **L0 · 零工作树只读** | 不新建 worktree，直接对已有仓库只读 `git show <sha>:<path>` / `git diff <base>..<sha>` | `--cwd <repo_root>` | Stage 0 接口先读、Wave 3 只读评审 |
| **L1 · 精准稀疏工作树** | 仅检出目标路径 + 最小钩子闭包 | 有 `sdd.py`：`python tooling/sdd.py worktree create --path <wt> --branch <br> --base <sha> --mode sparse [--preset <p>] --include <path>`<br>通用仓库：`git worktree add --no-checkout -b <br> <wt> <sha>` → `git -C <wt> sparse-checkout init --no-cone` → `git -C <wt> sparse-checkout set --no-cone <hooks_closure> <paths...>` → `git -C <wt> checkout` | 文档、Skills、SDD、单功能小切片 |
| **L2 · 模块级稀疏工作树** | 检出单一模块 + 契约 + 最小钩子闭包 | 同上，传 `--preset <module>` 或对应模块目录 | 标准并行中的各模块实现切片 |
| **L3 · 全量工作树** | 检出全仓文件 | `python tooling/sdd.py worktree create --mode full ...` 或 `git worktree add -b <br> <wt> <sha>` | 仅限 Wave 4 冒烟或跨全仓联调 |

> **稀疏工作树安全闭包**：使用稀疏模式时，必须包含提交钩子及其依赖脚本（如 XDance 的 `.githooks/pre-commit`、`.gitattributes`、`tooling/check_code_size.py`），确保提交门禁与 `dispatch-check` 完整生效；删除前核验工作树登记与检出分支归属，防止误删他人分支。

## 测试解耦与三级分级验收（Tier 1 / 2 / 3）

- **Tier 1 · 局部功能测试（Worker 切片必跑）**：仅运行与本切片直接相关的独立单测或目标检查（秒级）。新增/修改局部逻辑优先抽为无重型外部依赖的纯函数或小模块并配独立单测文件；**严禁**为局部小改盲跑整个模块全量套件或自搭重型离线编译脚手架。
- **Tier 2 · 受影响模块集成回归（合入后统一跑 1 次）**：由 Coordinator 合入集成分支后集中运行受影响模块的完整回归与适用静态治理；纯文档/Skills/流程改动显式跳过无关产品测试并在验证记录标 `not-applicable` 及原因。
- **Tier 3 · 实机/游戏录屏或独占冒烟（按需）**：仅当改动触及运行时、画面、交互或硬件设备时执行；不争抢同一独占资源的冒烟可并行，共享独占端口/摄像头/GPU/NPU 的任务保持互斥串行。
- **测试白名单按功能族通配**：派工包对关联测试目录按功能族授权（如 `tooling/tests/test_sdd*.py`、`game/tests/test_demo_*.py`），避免 Worker 跑出关联旧断言失败却无权顺手修，同时严守其他无关路径与 `specs/` 的零改动红线。

## 主流程（模式 2 / 模式 3）

1. **Stage 0 — 准备与接口先读（L0 零工作树）**
   - 核对任务/Issue 与目标基点 `<base_sha>`。涉及跨模块改动时，先派只读 Reader 梳理相关接口、契约与依赖边界。
   - 若仓库存在 `tooling/sdd.py` 且使用预置 Herdr 模板，首次在本机派工前运行 `python tooling/sdd.py sync-herdr`，并用 `python tooling/sdd.py sync-herdr --check` 和 `hc templates --json` 核对模板。
2. **Stage 1–4 — 规格、按需四轮计划辩论与并行拆工**
   - **四轮跨模型计划辩论（架构改造、跨模块设计、多方案权衡、高风险流程变更或用户要求规划讨论时必走；模式 2 轻量改动与已有明确方案时直接跳过）**：
     - 先将 Stage 0 已核实事实汇总到共享 scratch 底稿（如 `dossier-<slug>.md`）。
     - 执行 **Gemini（主 Agent）× GPT（`gpt-6.2-astra`，`model_reasoning_effort=max`）四轮交替辩论（共 8 个全新只读上下文环节，零修改仓库）**：
       - **Round 1**：`1-A` Gemini 独立产出 v1 方案 → `1-B` GPT 对抗式审核与硬约束。
       - **Round 2**：`2-A` GPT 吸收约束重写 v2 工程方案 → `2-B` Gemini 严格工程审校。
       - **Round 3**：`3-A` Gemini 收敛 v3 方案 → `3-B` GPT 边界压测与 P0/P1 必改清单。
       - **Round 4**：`4-A` GPT 闭环全部 P0/P1 输出 v4 终版候选 → `4-B` Gemini 独立终审签核。
     - Gemini 侧 4 轮每次新开只读 `invoke_subagent`（`Model="inherit"`），GPT 侧 4 轮每次新开独立 Herdr Codex 终端（`-m gpt-6.2-astra -c "model_reasoning_effort=max"`），读完报告即 `hc kill` / `hc rm` 清理。Coordinator 汇总 `4-A` 与 `4-B` 定稿并回填计划文档。
   - 若仓库使用 `tooling/sdd.py`：运行 `python tooling/sdd.py new <slug> --issue <number>`（各 checkout 显式设置 `SPECIFY_FEATURE_DIRECTORY=specs/<id>`），按 `specify/clarify -> plan/checklist -> tasks/analyze` 明确 FR、所有权、依赖 DAG 与 **Tier 1 / Tier 2 分级验收命令**（仅 Coordinator 可修改 `specs/<id>/`）。
   - 通用仓库：在 scratch 目录撰写结构化 brief / checklist，明确功能目标、可写路径、零改动路径与 Tier 1/2 验收命令。
3. **Stage 5 — 工作量评估门禁、按需稀疏工作树与并行实施**
   - **派工前工作量与 AI 舒适上下文门禁（强制）**：单个 Worker 切片聚焦 **1 个主题或 1–2 个强耦合 FR**，原则上改动文件 **≤ 6–8 个**且验证路径单一清晰。
   - **严禁把可拆分任务打包塞给单个 Worker**：凡跨子系统、跨目录或可解耦为无重叠可写路径的工作，必须拆为多个独立稀疏/模块工作树并行派工（每片明确互斥可写路径）；无依赖的只读预检、环境审计、冲突探测须与写任务并行抢跑；共享热点文件单独指派唯一写者或最后集成。
   - 模式 2 轻量任务折叠为 1 波实施；模式 3 先集成 Wave 1（契约与地基）确认通过后再放行 Wave 2 并行实现。仅 Coordinator 可勾选有实测证据的任务并合入集成分支。
4. **Stage 6 — L0 只读评审、并行修复、分级回归与收尾**
   - 对集成 SHA 默认采用 **L0 零工作树**派只读 Reviewer 审阅 `git diff <base_sha>..<review_sha>`。
   - 汇总问题后**严禁把多子系统或多组独立问题全堆给单一修复者**：仅当问题少（≤ 3 项且小型强耦合）或集中于同一热点文件时才交单一修复者；其余情况按无重叠路径拆为多个并行稀疏修复工作树，各片独立修复并复审至 PASS 后合入。
   - 合入后由 Coordinator 统一跑 1 次 **Tier 2 受影响模块回归**；仅在涉及运行时/画面/设备时按资源依赖派 **Tier 3 冒烟**。
   - 合入前核验：
     - 若仓库存在 `tooling/sdd.py`：运行 `python tooling/sdd.py check --spec specs/<id> --require-complete --base <base_branch>`。
     - 通用仓库：核查 `git diff --name-only <base_sha>..HEAD` 未越界，且所有适用验收命令退出码为 `0`。
   - 汇总实测证据更新原 Issue（如有），在 PR 中附规格/验证说明，交人工评审。

## Codex 模型与推理档位路由

Coordinator 固定保持 Gemini（Antigravity），被派工的 Codex Worker 按任务性质显式指定模型与推理档位，兼顾性价比、并发速率与把关质量：

| 阶段 / 角色 | 推荐模型与档位 | 适用场景 |
| --- | --- | --- |
| Stage 2–3 · 四轮计划辩论（GPT 侧 4 轮） | `gpt-6.2-astra` (`max`) | 与全新上下文 Gemini 交替提案、对抗评审与边界压测，锁定高质量架构与拆工方案 |
| Stage 0 · 接口先读 | `gpt-6.2-sol` (`medium`，复杂跨模块用 `high`) | 只读索引与接口文档，追求低成本与快启动 |
| Wave 1 · 契约与地基 | 明确落地 `gpt-6.2-sol` (`high`)；复杂建模 `gpt-6.2-astra` (`high`) 或 `gpt-6.2-sol` (`max`) | 下游强依赖，复杂跨端契约演进宁稳勿返工 |
| Wave 2 · 后端/算法/工具/纯逻辑 | 简单单测/脚手架 `gpt-6.2-sol` (`medium`)；常规模块 `high`；复杂算法/重构 `max` | 非视觉纯逻辑、脚本、工具与单测 |
| Wave 2 · 前端 UI / 热点页集成 | `gpt-6.2-astra` (`high`) | UI、样式、交互与热点页集成 |
| Wave 3 · 只读评审 | `gpt-6.2-astra` (`high`) | 强模型独立把关 FR、契约边界与隐蔽缺陷 |
| Wave 3 · 修复者 | 简单修复 `gpt-6.2-sol` (`medium`/`high`)；疑难缺陷 `gpt-6.2-sol` (`max`) 或 `gpt-6.2-astra` (`high`) | 防止“强模型审出、低档改不动”反复拉扯 |
| Wave 4 · 独占冒烟 | 默认 `gpt-6.2-sol` (`medium`/`high`)；UI 视觉验收/疑难排障 `gpt-6.2-astra` (`high`) | 常规命令与端口/设备核验不浪费高档额度 |

## 每次派工

- **父地址**：在父终端取 `$HC_TERMINAL_ID`（PowerShell 为 `$env:HC_TERMINAL_ID`），确认是当前 Coordinator 地址后将字面值（如 `t1p`、`t3`）写入 UTF-8 scratch brief；子进程禁止自行展开 `$HC_TERMINAL_ID`。
- **Brief 必备内容**：写明 `dispatch_id`、任务/Issue、角色、`base_sha`（评审附加 `review_sha`）、目标与验收项、接口回执、**可写路径**（含功能族测试白名单）、**零改动路径**、**Tier 1 局部验收命令**、报告路径及父地址（若使用 `sdd.py`，一并写明 `SPECIFY_FEATURE_DIRECTORY`）。所有 Worker 禁止再派子 Agent、重复接口先读、修改规格或改动零改动路径。
- **派工前/验收前校验（实现 Worker 必跑）**：
  - 若仓库存在 `tooling/sdd.py`：运行 `python tooling/sdd.py dispatch-check`（按 `--help` 指定目标 worktree、基点与允许/禁止路径），非零须先处理并复验。
  - 通用仓库：派工前确认 worktree 干净且基点为 `<base_sha>`；验收前用 `git diff --name-only <base_sha>..HEAD` 确认仅改动可写路径。
- **启动子终端**：令 `$name`、`$wt`（L0 时指向已有仓库）、`$issue`、`$brief` 分别取本次终端名、工作目录、Issue/任务标识和 brief 绝对路径。
  - 若仓库已配置可用 Herdr 模板（默认继承 `~/.codex/config.toml`，将 `<template>` 替换为对应角色模板名）：
    ```powershell
    hc run --bg --json --name $name --cwd $wt --label "issue=$issue" <template> "Read and execute $brief"
    ```
  - 无模板、模板暂不可用，或需按上表显式路由 Codex 模型与推理档位时，把角色职责与红线补入 brief 后直接启动：
    ```powershell
    hc run --bg --json --name $name --cwd $wt --label "issue=$issue" -- codex --no-daemon -a never -m $model -c "model_reasoning_effort=$effort" "Read and execute $brief"
    ```
  - Windows 模板启动要求 Herdr Core 的 PATH 中有 `sh`（如 Git `usr/bin`）；若报 `cannot start "sh"`，可在启动 Core 前配置 PATH（不得擅自重启用户 Core），或直接采用上方的 `-- codex` 启动方式。
- **等待与回报**：保存返回的子终端 ID。Worker 完成后用 `hc send <parentAddress> "done dispatch=<id> sha=<sha> exit=0 report=<path>"` 回报（失败时附实际退出码）。父终端用 `hc wait --children any` 或 `hc wait --children all` 被动等待，并核对终态。
- **合入与清理**：核查真实 diff、测试输出与提交 SHA 后才合入。确认资源释放后，对仍在运行的子终端依次执行 `hc kill <t>`、`hc rm <t>`；仅对独立工作树，确认已合入且 worktree 干净后执行 `python tooling/sdd.py worktree remove --path <wt> --branch <branch>`（或通用仓库 `git worktree remove <wt>`、`git branch -d <branch>`）。
