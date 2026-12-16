# Delta 审计与高档评审预检协议（`max` / `xhigh` 双向熔断）

本参考仅在派发 `gpt-6.3-astra (max)` / `xhigh`（Stage 2–3 跨模型 Delta 审计，或 Stage 6 Wave 3 升级硬审）前加载。目标是让高档推理时间 100% 用在**架构冲突、并发/状态机边界、安全绕过与 DAG 缺口**上，彻底杜绝把顶配模型当人肉 `git grep` / `ls -l` 扫描器。

---

## 1. Coordinator 发包前 4 项硬门禁（缺任一项禁止启动 `max`）

在撰写 `brief-debate-gpt-delta.md` 或高档 Review Brief 前，必须先用秒级脚本 [preflight_dossier.py](../scripts/preflight_dossier.py)（或 `gpt-6.2-sol medium` / `gpt-6.3-astra medium`）跑完机械核验并**直接内联进底稿**：

1. **文件体积与红线裕量表（已内联）**：所有拟改/新增/热点文件的当前字节数、距 `20,480 B`（或目标上限）的剩余裕量与风险等级（`OK` / `NEAR` / `OVER` / `NEW`）。
2. **全仓引用汇总表（已内联）**：所有拟重命名/删改/变更签名的符号或文件名的 `git grep` 命中计数、涉及文件清单与样本行号。
3. **测试依赖清单（已内联）**：所有受改或拟退役文件在测试目录下的反向引用表（哪些测试文件依赖它们，哪些为 0 依赖）。
4. **核心争议代码段（已内联）**：需要压测的关键函数/钩子/权限判断/状态机片段（附 `base_sha` 与精确行号范围）。
5. **Brief 净化自检（强制）**：通读即将发给 `max` 的 brief，**删除所有**“逐个检查文件字节数”“全仓搜索遗漏引用”“盘点 N 个退役文件的测试依赖”“统计目录结构/文件数”等句子；如果某条确实还没核清，先花 1–15 秒补跑脚本或 `6.2-sol medium` 贴进底稿，再发 `max`。

### 1 秒预统计命令速查

```powershell
# 场景 A：Stage 2–3 跨模型 Delta 审计底稿预统计
python "<skill_dir>\scripts\preflight_dossier.py" `
  --repo . --base <base_sha> `
  --files path/a.py path/b.py `
  --grep worktree.py old_symbol `
  --test-deps retired_a retired_b

# 场景 B：Stage 6 Wave 3 L0 评审预统计（自动输出 diff --stat + 变更文件字节裕量表）
python "<skill_dir>\scripts\preflight_dossier.py" `
  --repo . --diff-stat <base_sha>..<review_sha>
```

> 若系统默认 `python` 指向 Microsoft Store 占位符，请使用本机真实 Python 路径（如 `.venv\Scripts\python.exe` 或已安装 Python 3.10+ 路径）。

---

## 2. `max` / `xhigh` Brief 必备双向熔断块（直接粘进 Brief 顶部）

将下方代码块原样贴入发给 `gpt-6.3-astra (max)` / `xhigh` 的 brief 中，让审计端自身具备熔断护栏：

```markdown
## 算力边界与双向熔断硬约束（严格执行）
1. **采信预统计事实**：底稿中已内联的文件字节数/体积裕量表、全仓引用表、测试依赖清单与静态检查输出均由前置脚本于 `<base_sha>` 实跑生成，请直接采信，严禁重新做全仓复扫。
2. **严禁批量机械扫描**：禁止运行全仓大范围 `git grep` 普查、遍历目录统计字节数、逐个翻查数十个退役文件或列举全量测试清单。
3. **精准定点核验预算**：仅允许围绕具体架构冲突、并发/状态机边界、安全/权限绕过或 DAG 缺口执行少量精准定点读取（`git show <base_sha>:<path>` 或窄范围行段查看，原则上总计 **≤ 10 次**）。
4. **`[MISSING_PREFLIGHT]` 快速熔断**：若评估某条高风险问题时，发现底稿确实缺失必须依赖的批量机械事实（例如遗漏了某个关键符号的调用方统计），**严禁自行花数分钟人肉全仓补扫**；请立即在报告中单列一行：
   `[MISSING_PREFLIGHT] <缺失的机械事实> | 建议预检命令: <单行命令>`
   然后立刻跳过该补扫并继续完成其余高密度架构/边界/安全 Delta 审计。
5. **只交高密度 Delta**：禁止全文重写方案；只输出有实证的 `P0/P1` 补丁、精确边界缺陷、并发/安全风险与应剔除的过度设计。
```

---

## 3. 算力分层边界速查

| 任务类型 | 归属层 | 推荐执行方式 |
| --- | --- | --- |
| 文件字节数、20KB 红线裕量、行数统计 | **前置确定性脚本（0.5s）** | `preflight_dossier.py --files` / `--diff-stat` |
| 全仓 `git grep` 引用表、测试依赖清单、目录盘点 | **前置确定性脚本（0.5s）** | `preflight_dossier.py --grep` / `--test-deps` |
| 静态治理、依赖检查、镜像/同步一致性检查 | **前置确定性脚本（1–5s）** | 仓库内置检查脚本（输出摘要内联进 brief） |
| 跨模块接口阅读、多文件逻辑链路归纳、可疑片段摘录 | **轻量只读模型（15–60s）** | `gpt-6.2-sol (medium)` / `gpt-6.3-astra (medium)` |
| 架构骨架冲突、并发/状态机死角、安全与门禁绕过、DAG 写冲突、过度设计裁剪 | **高档硬审模型（2–3min）** | `gpt-6.3-astra (max)`（吃整理好的证据表 + 少量定点核验） |
