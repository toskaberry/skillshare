---
name: company-orchestrator
description: 用 Herdr (hc) 与 git worktree 组织多 Agent 的接口先读、分波次实施、只读评审和独占冒烟，供 Coordinator 跨仓库派工与验收使用。
---

# Coordinator 派工与验收（通用版）

作为 Coordinator，负责任务拆分、波次编排、工作区隔离、边界核查与最终验收。
**仓库适配规则**：若当前仓库根目录存在 `docs/agents/orchestrator-workflow.md` 与 `tooling/sdd.py`，优先按其中的角色、波次、模板与校验脚本执行；若不存在，则直接按本技能的通用 `git worktree` + `hc` + `git diff` 协议执行。

## 主流程

1. **Stage 0 — 准备与接口先读**
   - 核对任务/Issue 与目标基点 `<base_sha>`。涉及跨模块改动时，先派只读 Reader 梳理相关接口、契约与依赖边界。
   - 若仓库存在 `tooling/sdd.py` 且使用预置 Herdr 模板，首次在本机派工前运行 `python tooling/sdd.py sync-herdr`，并用 `python tooling/sdd.py sync-herdr --check` 和 `hc templates --json` 核对模板。
2. **Stage 1–4 — 规格与拆分**
   - 若仓库使用 `tooling/sdd.py`：运行 `python tooling/sdd.py new <slug> --issue <number>`（各 checkout 显式设置 `SPECIFY_FEATURE_DIRECTORY=specs/<id>`），按 `specify/clarify -> plan/checklist -> tasks/analyze` 明确 FR、所有权与验收命令（仅 Coordinator 可修改 `specs/<id>/`）。
   - 通用仓库：在 scratch 目录撰写结构化 brief / checklist，明确功能目标、可写路径、零改动路径与验收命令。
3. **Stage 5 — 隔离 worktree 与分波次实施**
   - 从已验收的集成 SHA 运行 `git worktree add -b <branch> <wt> <base_sha>`。
   - 按“每次派工”协议派 Worker 实施切片：先集成 Wave 1（契约、接口与地基），确认通过后再放行 Wave 2（各模块并行实现）。
   - 仅 Coordinator 可勾选有实测证据的任务并合入主干/集成分支。
4. **Stage 6 — 只读评审、冒烟与收尾**
   - 派只读 Reviewer 评审同一目标 SHA；汇总问题后派单一修复者修复并复查。
   - 需要运行态验证时，派 Smoke 独占分配的资源并收回实测证据（命令、退出码、关键输出）。
   - 合入前核验：
     - 若仓库存在 `tooling/sdd.py`：运行 `python tooling/sdd.py check --spec specs/<id> --require-complete --base <base_branch>`。
     - 通用仓库：核查 `git diff --name-only <base_sha>..HEAD` 未越界，且所有验收命令退出码为 `0`。
   - 汇总实测证据更新原 Issue（如有），在 PR 中附规格/验证说明，交人工评审。

## 每次派工

- **父地址**：在 PowerShell 父终端取 `$parentAddress = $env:HC_TERMINAL_ID`，确认是当前 Coordinator 地址后将字面值（如 `t1p`）写入 UTF-8 scratch brief；子进程禁止自行展开 `$HC_TERMINAL_ID`。
- **Brief 必备内容**：写明 `dispatch_id`、任务/Issue、角色、`base_sha`、目标与验收项、接口回执、**可写路径**、**零改动路径**、验收命令、报告路径及父地址（若使用 `sdd.py`，一并写明 `SPECIFY_FEATURE_DIRECTORY`）。所有 Worker 禁止再派子 Agent、重复接口先读、修改规格或改动零改动路径。
- **派工前/验收前校验**：
  - 若仓库存在 `tooling/sdd.py`：运行 `python tooling/sdd.py dispatch-check`（按 `--help` 指定目标 worktree、基点与允许/禁止路径），非零须先处理并复验。
  - 通用仓库：派工前确认 worktree 干净且基点为 `<base_sha>`；验收前用 `git diff --name-only <base_sha>..HEAD` 确认仅改动可写路径。
- **启动子终端**：令 `$name`、`$wt`、`$issue`、`$brief` 分别取本次终端名、worktree、Issue/任务标识和 brief 绝对路径。
  - 若仓库已配置可用 Herdr 模板（将 `<template>` 替换为对应角色模板名）：
    ```powershell
    hc run --bg --json --name $name --cwd $wt --label "issue=$issue" <template> "Read and execute $brief"
    ```
  - 无模板或模板暂不可用时，把角色职责与红线补入 brief 后直接启动：
    ```powershell
    hc run --bg --json --name $name --cwd $wt --label "issue=$issue" -- codex --no-daemon -a never "Read and execute $brief"
    ```
  - Windows 模板启动要求 Herdr Core 的 PATH 中有 `sh`（如 Git `usr/bin`）；若报 `cannot start "sh"`，可在启动 Core 前配置 PATH（不得擅自重启用户 Core），或直接采用上方的 `-- codex` 启动方式。
- **等待与回报**：保存返回的子终端 ID。Worker 完成后用 `hc send <parentAddress> "done dispatch=<id> sha=<sha> exit=0 report=<path>"` 回报（失败时附实际退出码）。父终端用 `hc wait --children any` 或 `hc wait --children all` 被动等待，并核对终态。
- **合入与清理**：核查真实 diff、测试输出与提交 SHA 后才合入。确认资源释放后，对仍在运行的子终端依次执行 `hc kill <t>`、`hc rm <t>`；确认已合入且 worktree 干净后执行 `git worktree remove <wt>`、`git branch -d <branch>`。
