---
name: company-orchestrator
description: 用 Herdr 组织 XDance 的接口先读、分波次实施、只读评审和独占冒烟，供 Gemini Coordinator 派工与验收使用。
---

# Coordinator 派工与验收

按仓库根目录的 `docs/agents/orchestrator-workflow.md` 选择角色、波次与模块验收命令。只有 Coordinator 可以修改 `specs/<id>/` 四件套。

## 选工作模式

- **主干直改快验**由用户显式调用且主工作区无并发写冲突时启用。在 `main` 定位、修改、局部测试、完整游戏实测录屏并提交，省去新 worktree 和完整四件套。共享契约、模块新增和板端 NPU 准入变更回到 SDD。精准暂存并保留钩子，在提交说明、回复及关联 Issue 留测试和视频证据。走 PR 时补极简四件套。
- **轻量稀疏隔离**是独立文件或单模块小改的默认模式。精简四件套，一波实施用文件级稀疏工作树，评审用 L0。
- **标准多波次并行**用于大特性、跨模块或契约变更。完整四件套，按依赖分波，实施优先模块级稀疏工作树，完整环境留给联调或冒烟。

## SDD 派工

1. Stage 0 核对账号并登记 Issue，派 `xdance-interface-reader` 仅读相关接口，收回模块、契约及依赖边界。首次在本机派工前运行 `python tooling/sdd.py sync-herdr`，用 `python tooling/sdd.py sync-herdr --check` 和 `hc templates --json` 核对四个模板。
2. Stage 1 运行 `python tooling/sdd.py new <slug> --issue <number>`，各 checkout 显式设置 `SPECIFY_FEATURE_DIRECTORY=specs/<id>`。Stage 2 用 specify/clarify 写 FR 与验收。Stage 3 用 plan/checklist 划定所有权，Stage 4 用 tasks/analyze 核对依赖与 FR。一个 feature 只用一个 Issue，禁止 `speckit-taskstoissues`。
3. Stage 5 从已验收的集成 SHA 运行 `python tooling/sdd.py worktree create --path <wt> --branch <branch> --base <base_sha> --mode sparse --preset <preset> --include <path>`。按下节协议派 `xdance-worker` 执行 implement 切片。先集成 Wave 1 契约与地基，再放行 Wave 2 模块实现。仅 Coordinator 可勾选有证据的任务，用 converge 补登缺口并复验。
4. Stage 6 默认 L0，在已有仓库派 `xdance-reviewer` 只读 `git diff <base_sha>..<review_sha>`，汇总问题后派单一修复者并复查。按需派 `xdance-smoke` 独占分配的资源，收回实测证据。合入涉及舞蹈与游戏大素材时，按[本地资产规则](../../../docs/local-assets.md)同步落位主工作区并归档团队 NAS。将 FR、命令、退出码与 skip 写入 `verification.md`，运行 `python tooling/sdd.py check --spec specs/<id> --require-complete --base company/main`，更新原 Issue 并回读，在 PR 的独立行注明 `Spec: specs/<id>`，交人工评审。

## 分级验证

Worker 按包执行 Tier 1 局部验证，只跑直接相关的独立单测和目标检查，避免重型依赖。Coordinator 合入后统一执行一次 Tier 2 受影响模块回归及适用治理。无关产品测试标 `not-applicable`。Tier 3 按运行时、画面、判定或设备影响安排实机、录屏或独占冒烟。任务分别列出 Tier 1 和 Tier 2 命令，派工按功能族授权测试路径，例如 `tooling/tests/test_sdd*.py`。

## 每次派工

- 在 PowerShell 父终端取 `$parentAddress = $env:HC_TERMINAL_ID`。确认它是当前 Coordinator 地址，把实值（如 `t1`）写入 UTF-8 scratch brief。子进程禁止自行展开 `$HC_TERMINAL_ID`。
- 在 brief 写明 dispatch_id、Issue、角色、SPECIFY_FEATURE_DIRECTORY、base_sha、评审时的 review_sha、T/FR、接口回执、可写路径、零改动路径、验收命令、报告路径及父地址。所有 Worker 禁止再派子 Agent、重复接口先读、写规格或改动零改动路径。
- 对实现 Worker，在派工前和验收提交前均运行 `python tooling/sdd.py dispatch-check`，按其 `--help` 指定目标 worktree、同一基点及包内允许和禁止路径。任何一次非零均须先处理并复验。
- 让 `$name`、`$wt`、`$issue`、`$brief` 分别取本次终端名、工作目录（L0 指向已有仓库）、Issue 编号和 brief 绝对路径。用短提示派工，按角色替换下例的模板。若模板暂不可用，把对应模板正文的职责与红线补入 brief，再用第二条命令启动。

```powershell
hc run --bg --json --name $name --cwd $wt --label "issue=$issue" xdance-worker "Read and execute $brief"
```

Windows 模板启动要求 Herdr Core 的 PATH 中有 `sh`（如 Git `usr/bin`）；若报 `cannot start "sh"`，在启动 Core 前配置 PATH（不得擅自重启用户 Core），或将模板红线补入 brief 后用以下直接启动方式。按 `docs/agents/orchestrator-workflow.md` 显式路由 Codex 模型与推理档位时，也采用该直接启动方式（前端 UI/热点页、复杂契约、Wave 3 只读评审与 UI/疑难冒烟用 `$model="gpt-6.2-astra"`、`$effort="high"`；接口先读、常规模块实现/修复与常规冒烟用 `$model="gpt-6.2-sol"`、`$effort="medium"|"high"|"max"`）。

```powershell
hc run --bg --json --name $name --cwd $wt --label "issue=$issue" -- codex --no-daemon -a never -m $model -c "model_reasoning_effort=$effort" "Read and execute $brief"
```

- 保存返回的子终端 ID。Worker 用 `hc send t1 "done dispatch=<id> sha=<sha> exit=0 report=<path>"` 回报，将示例地址替换为 brief 内字面值，失败时附实际退出码。父终端用 `hc wait --children any` 或 `hc wait --children all` 被动等待，并核对各派工的终态。
- 核查真实 diff、测试输出与提交 SHA 后才合入。保存证据，确认资源释放，对仍在运行的子终端执行 `hc kill <t>`，再执行 `hc rm <t>`；仅对独立工作树，在确认已合入且工作树干净后依次运行 `git worktree remove <wt>`、`git branch -d <branch>`。
