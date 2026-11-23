---
name: local-documents
description: Create or edit local Word (.docx), PDF, PowerPoint (.pptx), or Excel (.xlsx) files in WSL when the corresponding official document skill is unavailable in the catalog. Load the installed official workflow. Feishu cloud documents use the matching lark skill.
---

# Local Documents

Use the corresponding official document skill directly when it is present in the skill catalog. This compatibility entry serves WSL sessions where the installed primary-runtime document plugins do not expose their skills.

## Select the official workflow

Choose the format requested by the user or identified by the existing file. For Feishu-native documents, use the matching `lark-*` skill.

The runtime root is:

- WSL: `/mnt/c/Users/raime/.cache/codex-runtimes/codex-primary-runtime`
- Windows: `C:/Users/raime/.cache/codex-runtimes/codex-primary-runtime`

Under that root, open `plugins/openai-primary-runtime/plugins` and read the appropriate `SKILL.md`:

| Deliverable | Relative skill path |
|---|---|
| Word | `documents/skills/documents/SKILL.md` |
| PDF | `pdf/skills/pdf/SKILL.md` |
| PowerPoint | `presentations/skills/presentations/SKILL.md` |
| Excel | `spreadsheets/skills/spreadsheets/SKILL.md` |

Follow that official skill and its task-specific references. Resolve its relative references against the official file's directory. The App manages these source files and their updates.

## Execute and deliver

Use `load_workspace_dependencies` when available to locate the bundled runtime and libraries. In a CLI without that tool, use `dependencies/python/python.exe` or `dependencies/node/bin/node.exe` under the runtime root above, following the official format skill's library guidance.

When launching a Windows executable from WSL, use the executable's `/mnt/...` launch path and pass Windows paths for files the Windows process reads or writes.

Create or edit the requested deliverable, run the official workflow's relevant validation, and return the actual output file. Keep content, format, and scope aligned with the user's request.
