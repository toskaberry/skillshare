#!/usr/bin/env python3
"""Generate compact preflight Markdown evidence tables for dossiers and L0 reviews.

Stdlib-only helper designed to keep mechanical scanning (byte counts, 20KB limit
headroom, repo-wide git grep reference summaries, test dependency inventories,
and diff stats) out of expensive high-tier reasoning models (max / xhigh).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path, PurePosixPath
import subprocess
import sys


DEFAULT_LIMIT = 20 * 1024  # 20,480 bytes


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def _run_git(repo: Path, args: list[str], *, input_bytes: bytes | None = None, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        input=input_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=check,
    )


def _normalize_git_path(raw: str) -> str:
    text = raw.strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    return text


def _load_items(inline: list[str], file_path: str | None) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    sources = list(inline)
    if file_path:
        for line in Path(file_path).read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                sources.append(stripped)
    for item in sources:
        cleaned = item.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)
    return ordered


def _resolve_sha(repo: Path, ref: str) -> str:
    return _run_git(repo, ["rev-parse", "--verify", f"{ref}^{{commit}}"]).stdout.decode("utf-8").strip()


def _blob_sizes(repo: Path, ref: str, paths: list[str]) -> list[tuple[str, int | None]]:
    if not paths:
        return []
    normalized = [_normalize_git_path(p) for p in paths]
    payload = ("\n".join(f"{ref}:{p}" for p in normalized) + "\n").encode("utf-8")
    out = _run_git(repo, ["cat-file", "--batch-check=%(objecttype) %(objectsize)"], input_bytes=payload).stdout.decode("utf-8", errors="replace")
    lines = out.splitlines()
    results: list[tuple[str, int | None]] = []
    for path, line in zip(normalized, lines):
        parts = line.split()
        if len(parts) >= 2 and parts[0] == "blob":
            results.append((path, int(parts[1])))
        else:
            results.append((path, None))
    return results


def _render_size_table(ref_label: str, rows: list[tuple[str, int | None]], limit: int, near_ratio: float) -> list[str]:
    near_threshold = int(limit * near_ratio)
    out = [
        f"### 文件字节数与体积红线裕量（`{ref_label}`, 上限 `{limit:,}` B）",
        "",
        "| 文件路径 | 当前字节 | 剩余裕量 | 状态 |",
        "| --- | ---: | ---: | --- |",
    ]
    over_count = 0
    near_count = 0
    for path, size in rows:
        if size is None:
            out.append(f"| `{path}` | - | - | `MISSING/NEW` |")
            continue
        headroom = limit - size
        if size > limit:
            status = "OVER"
            over_count += 1
        elif size >= near_threshold:
            status = "NEAR"
            near_count += 1
        else:
            status = "OK"
        out.append(f"| `{path}` | {size:,} | {headroom:+,} | `{status}` |")
    out.append("")
    out.append(f"> 汇总：共 `{len(rows)}` 个文件，`OVER={over_count}`，`NEAR(>={near_threshold:,} B)={near_count}`。")
    out.append("")
    return out


def _grep_pattern(repo: Path, ref: str, pattern: str, *, regex: bool, pathspecs: list[str] | None = None) -> dict[str, list[int]]:
    cmd = ["grep", "-n", "-I"]
    if not regex:
        cmd.append("-F")
    cmd.extend(["-e", pattern, ref])
    if pathspecs:
        cmd.append("--")
        cmd.extend(pathspecs)
    proc = _run_git(repo, cmd, check=False)
    if proc.returncode not in (0, 1):
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git grep failed for {pattern!r}: {err}")
    hits: dict[str, list[int]] = defaultdict(list)
    prefix = f"{ref}:"
    for raw_line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        body = raw_line[len(prefix):] if raw_line.startswith(prefix) else raw_line
        parts = body.split(":", 2)
        if len(parts) < 2:
            continue
        path, lineno = parts[0], parts[1]
        if lineno.isdigit():
            hits[path].append(int(lineno))
    return dict(hits)


def _render_grep_table(
    repo: Path,
    ref: str,
    patterns: list[str],
    *,
    regex: bool,
    max_samples: int,
    excludes: list[str],
) -> list[str]:
    pathspecs = [f":(exclude){ex}" for ex in excludes] if excludes else None
    excl_note = f", 排除 `{', '.join(excludes)}`" if excludes else ""
    out = [
        f"### 全仓引用汇总（`git grep {'regex' if regex else 'fixed'}` @ `{ref[:12]}`{excl_note}）",
        "",
        "| 检索词 | 命中次数 | 涉及文件数 | 代表文件与行号（按命中降序） |",
        "| --- | ---: | ---: | --- |",
    ]
    for pat in patterns:
        hits = _grep_pattern(repo, ref, pat, regex=regex, pathspecs=pathspecs)
        total = sum(len(lines) for lines in hits.values())
        ranked = sorted(hits.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        samples = []
        for path, lines in ranked[:max_samples]:
            line_preview = ",".join(str(n) for n in lines[:4])
            if len(lines) > 4:
                line_preview += ",…"
            samples.append(f"`{path}:{line_preview}` ({len(lines)})")
        if len(ranked) > max_samples:
            samples.append(f"…另 {len(ranked) - max_samples} 个文件")
        sample_cell = "; ".join(samples) if samples else "无命中"
        safe_pat = pat.replace("|", "\\|")
        out.append(f"| `{safe_pat}` | {total} | {len(hits)} | {sample_cell} |")
    out.append("")
    return out


def _is_test_path(path: str) -> bool:
    p = PurePosixPath(path.lower())
    if any(part in {"tests", "test", "__tests__"} for part in p.parts[:-1]):
        return True
    name = p.name
    return (
        name.startswith("test_")
        or name.endswith("_test.py")
        or ".test." in name
        or ".spec." in name
        or name.endswith("tests.cs")
        or name.endswith("test.cs")
    )


def _render_test_deps_table(repo: Path, ref: str, tokens: list[str], *, max_samples: int) -> list[str]:
    out = [
        f"### 关联测试依赖清单（仅测试路径 @ `{ref[:12]}`）",
        "",
        "| 目标文件 / 标识 | 命中测试文件数 | 总命中数 | 依赖测试文件（样本） |",
        "| --- | ---: | ---: | --- |",
    ]
    zero_tokens: list[str] = []
    for token in tokens:
        hits = _grep_pattern(repo, ref, token, regex=False)
        test_hits = {p: lines for p, lines in hits.items() if _is_test_path(p)}
        if not test_hits:
            zero_tokens.append(token)
            continue
        total = sum(len(lines) for lines in test_hits.values())
        ranked = sorted(test_hits.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        samples = [f"`{p}` ({len(lines)})" for p, lines in ranked[:max_samples]]
        if len(ranked) > max_samples:
            samples.append(f"…另 {len(ranked) - max_samples} 个测试文件")
        safe_tok = token.replace("|", "\\|")
        out.append(f"| `{safe_tok}` | {len(test_hits)} | {total} | {'; '.join(samples)} |")
    if zero_tokens:
        preview = ", ".join(f"`{t}`" for t in zero_tokens[:12])
        if len(zero_tokens) > 12:
            preview += f" 等共 {len(zero_tokens)} 项"
        out.append(f"| *无测试引用项* | 0 | 0 | {preview} |")
    out.append("")
    return out


def _parse_diff_range(repo: Path, diff_range: str) -> tuple[str, str, str, list[str]]:
    if ".." not in diff_range:
        raise ValueError("--diff-stat expects '<base>..<head>' (or '<base>...<head>')")
    sep = "..." if "..." in diff_range else ".."
    left, right = diff_range.split(sep, 1)
    left_sha = _resolve_sha(repo, left or "HEAD")
    right_sha = _resolve_sha(repo, right or "HEAD")
    stat_out = _run_git(repo, ["diff", "--stat", diff_range]).stdout.decode("utf-8", errors="replace").strip("\r\n")
    name_status = _run_git(repo, ["diff", "--name-status", diff_range]).stdout.decode("utf-8", errors="replace").splitlines()
    changed_paths: list[str] = []
    for line in name_status:
        parts = line.split("\t")
        if not parts:
            continue
        status = parts[0]
        if status.startswith("D"):
            continue
        target = parts[-1]
        if target:
            changed_paths.append(target)
    return left_sha, right_sha, stat_out, changed_paths


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preflight mechanical evidence generator for orchestrator dossiers and L0 reviews.")
    parser.add_argument("--repo", default=".", help="Target git repository path (default: .)")
    parser.add_argument("--base", default="HEAD", help="Git ref/SHA for --files, --grep, --test-deps (default: HEAD)")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help=f"Byte size redline per file (default: {DEFAULT_LIMIT})")
    parser.add_argument("--near-ratio", type=float, default=0.85, help="Threshold ratio for NEAR status (default: 0.85)")
    parser.add_argument("--files", nargs="*", default=[], help="Paths to inspect byte sizes and headroom at --base")
    parser.add_argument("--files-from", help="Newline-separated file containing paths for byte size check")
    parser.add_argument("--grep", nargs="*", default=[], help="Patterns to summarize via repo-wide git grep at --base")
    parser.add_argument("--grep-from", help="Newline-separated file containing grep patterns")
    parser.add_argument("--regex", action="store_true", help="Treat --grep patterns as regex instead of fixed strings")
    parser.add_argument("--exclude", nargs="*", default=["specs/"], help="Path prefixes/globs excluded from --grep (default: specs/)")
    parser.add_argument("--include-specs", action="store_true", help="Include specs/ in --grep results")
    parser.add_argument("--test-deps", nargs="*", default=[], help="File stems/symbols to trace reverse dependencies in test files")
    parser.add_argument("--test-deps-from", help="Newline-separated file containing tokens for test dependency scan")
    parser.add_argument("--diff-stat", help="Git range '<base>..<head>' for L0 review diff --stat + changed file sizes")
    parser.add_argument("--max-samples", type=int, default=5, help="Max sample files listed per row (default: 5)")
    parser.add_argument("--out", help="Optional UTF-8 output Markdown path (prints to stdout if omitted)")
    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_utf8_stdio()
    args = build_parser().parse_args(argv)
    repo = Path(args.repo).resolve()
    files = _load_items(args.files, args.files_from)
    greps = _load_items(args.grep, args.grep_from)
    test_deps = _load_items(args.test_deps, args.test_deps_from)

    if not any([files, greps, test_deps, args.diff_stat]):
        print("Error: specify at least one of --files, --grep, --test-deps, or --diff-stat.", file=sys.stderr)
        return 2

    sections: list[str] = []
    if args.diff_stat:
        left_sha, right_sha, stat_out, changed = _parse_diff_range(repo, args.diff_stat)
        sections.extend([
            f"## 预统计证据（L0 Diff `{left_sha[:12]}..{right_sha[:12]}`）",
            "",
            "```text",
            stat_out or "(no diff)",
            "```",
            "",
        ])
        rows = _blob_sizes(repo, right_sha, changed)
        sections.extend(_render_size_table(right_sha[:12], rows, args.limit, args.near_ratio))
    else:
        base_sha = _resolve_sha(repo, args.base)
        sections.extend([
            f"## 预统计证据（`{args.base}` = `{base_sha[:12]}`）",
            "",
        ])

    if files or greps or test_deps:
        base_sha = _resolve_sha(repo, args.base)
        if files:
            rows = _blob_sizes(repo, base_sha, files)
            sections.extend(_render_size_table(base_sha[:12], rows, args.limit, args.near_ratio))
        if greps:
            excludes = [] if args.include_specs else list(args.exclude)
            sections.extend(_render_grep_table(repo, base_sha, greps, regex=args.regex, max_samples=args.max_samples, excludes=excludes))
        if test_deps:
            sections.extend(_render_test_deps_table(repo, base_sha, test_deps, max_samples=args.max_samples))

    output = "\n".join(sections).rstrip() + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"Wrote preflight evidence to {out_path}")
    else:
        sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
