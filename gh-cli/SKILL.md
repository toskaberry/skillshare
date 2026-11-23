---
name: gh-cli
description: 使用本机 GitHub CLI 管理仓库、Issue、PR 和 Actions 查询，替代 GitHub 连接插件；适用于 GitHub 工作登记、读取、创建或更新 Issue/PR，以及核验账号。
---

# GitHub CLI

本机使用 `gh`，预期账号为 `ACAurafly`。GitHub 插件已按用户要求卸载，不因插件未连接而要求重新安装。此技能不代表新授权。

## 先确定账号与仓库

- 第一次访问运行 `gh api user --jq .login`；写操作前确认仍为 ACAurafly。若不同，使用 `gh auth switch --user ACAurafly` 切换已经登录的账号，再回读；没有该登录时让用户完成 `gh auth login`，不读取或输出 token。
- 仓库取用户指定值或当前 Git remote；显式传 `--repo owner/repo`。用 `gh api repos/owner/repo --jq .full_name` 核实重定向。对 XDance 继续遵循其 AGENTS 登记入口，不擅自把仓库改名或迁移。
- 搜索 API 的 repo: 过滤可能不跟随旧仓库名重定向；有重定向时用已核实的 canonical full_name 搜索，保留用户指定来源。

## Issue 与 PR

- 读取：`gh issue view N --repo R --json number,title,body,state,url`；`gh pr view N --repo R --json number,title,body,state,url,headRefName,baseRefName`；需要代码时再取 `gh pr diff`。
- 新工作先搜索是否已有同一交付的 Issue；补充要求与内部步骤更新原 Issue，独立交付另建。是否登记、编号及 SDD 以当前仓库规则为准。
- 多行正文用 UTF-8 临时文件和 `--body-file`，不要把 Markdown、反引号或美元表达式拼成 shell 命令。
- 创建/更新后回读对象。PR 创建后使用当前应用可用的 PR attachment 工具附到聊天；只有工具不可用时才说明限制。
- 用户已授权的常规创建/更新/修复继续执行；不要为技能文字再次申请同一授权。推送、合并、删除、发布或代表用户发言依本次任务授权判断，不随安装技能而自动授权。

## 组合使用

- PR 评论处理：读取相邻 `../gh-address-comments/SKILL.md`。用户已经指定全部或部分评论时按其范围执行，无需再次问选哪些。
- GitHub Actions 故障：读取相邻 `../gh-fix-ci/SKILL.md`。用户已经要求修复或批准相关范围时继续修复和验证，不重复询问计划许可；跨出授权范围才澄清。
- `gh run view` / `gh pr checks` 查状态。外部 CI 只报告已取得的链接与信息，不把它当作 GitHub Actions。
- 网络和审批参数以当前运行环境为准；不要照抄技能中的升级权限参数，尤其在审批策略为 never 时。

输出实际对象链接、完成动作、验证结果及剩余阻塞。失败时保留原状态；不将本机 CLI 登录当成云插件登录。
