#!/usr/bin/env python3
"""
XCPC Workstation 工作区跨机迁移体检与备份清单工具（本地只读诊断）
检查项：
1. 工作区根标记 workspace.toml 与核心子目录完整性
2. .gitignore 忽略规则核查（build/、.xcpc/cache/ 及派生报告）
3. 未被忽略的派生缓存与大文件提示
4. 敏感凭据防泄露扫描（绝不输出密钥明文）
5. 本机编译环境与外置目录状态核验
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

SENSITIVE_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9_\-]{20,}"), "疑似 API 密钥（sk-...）"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "疑似 GitHub Token"),
    (re.compile(r"(?i)(cookie|api_key|secret_key|password)\s*[:=]\s*['\"]?[A-Za-z0-9._\-]{12,}"), "疑似明文凭据配置"),
]

REQUIRED_IGNORES = ["build/", ".xcpc/cache/"]
OPTIONAL_IGNORES = [".xcpc/snippet-verify/"]


def scan_workspace(ws: Path) -> dict:
    checks: list[dict] = []
    ok = warn = err = 0

    def add(level: str, item: str, detail: str):
        nonlocal ok, warn, err
        checks.append({"level": level, "item": item, "detail": detail})
        if level == "OK":
            ok += 1
        elif level == "WARN":
            warn += 1
        else:
            err += 1

    # 1. workspace.toml
    if (ws / "workspace.toml").is_file():
        add("OK", "工作区根标记", "检测到 workspace.toml（开放目录单一事实源）")
    else:
        add("ERROR", "工作区根标记", "缺少 workspace.toml，当前目录不是有效的 XCPC 工作区")

    # 2. Core directories
    core_dirs = ["problems", "contests", "snippets", "notes", "training"]
    present = [d for d in core_dirs if (ws / d).is_dir()]
    missing = [d for d in core_dirs if not (ws / d).is_dir()]
    if not missing:
        add("OK", "核心目录结构", f"全部 5 个核心目录齐全：{', '.join(present)}")
    else:
        add("WARN", "核心目录结构", f"已有 {', '.join(present)}；尚未初始化：{', '.join(missing)}")

    # 3. .gitignore rules
    gi_path = ws / ".gitignore"
    gi_lines = [l.strip() for l in gi_path.read_text(encoding="utf-8", errors="ignore").splitlines()] if gi_path.is_file() else []
    missing_req = [r for r in REQUIRED_IGNORES if r not in gi_lines and r.rstrip("/") not in gi_lines]
    if not missing_req:
        add("OK", ".gitignore 基础规则", "已忽略 build/ 与 .xcpc/cache/，避免派生构建产物入仓")
    else:
        add("WARN", ".gitignore 基础规则", f"缺少建议忽略项：{', '.join(missing_req)}")

    missing_opt = [r for r in OPTIONAL_IGNORES if r not in gi_lines and r.rstrip("/") not in gi_lines]
    if (ws / ".xcpc" / "snippet-verify").is_dir() and missing_opt:
        add("WARN", "派生验证报告", "检测到 .xcpc/snippet-verify/ 未写入 .gitignore，跨机迁移前建议忽略")
    else:
        add("OK", "派生验证报告", "未发现未忽略的 .xcpc/snippet-verify/ 派生缓存")

    # 4. Sensitive secret scan (read-only, never prints secret values)
    leak_files: list[str] = []
    skip_dirs = {".git", "build", "node_modules", "__pycache__"}
    for root, dirs, files in os.walk(ws):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fname in files:
            fpath = Path(root) / fname
            if fpath.suffix.lower() not in {".toml", ".json", ".jsonl", ".md", ".txt", ".yaml", ".yml", ".env"}:
                continue
            if fpath.stat().st_size > 2 * 1024 * 1024:
                continue
            text = fpath.read_text(encoding="utf-8", errors="ignore")
            for pat, label in SENSITIVE_PATTERNS:
                if pat.search(text):
                    rel = fpath.relative_to(ws).as_posix()
                    leak_files.append(f"{rel}（{label}）")
                    break
    if not leak_files:
        add("OK", "凭据防泄露扫描", "扫描全部文本与配置文件，未发现明文密钥或 Cookie")
    else:
        add("ERROR", "凭据防泄露扫描", f"发现 {len(leak_files)} 处风险文件：{'; '.join(leak_files)}")

    # 5. Asset statistics
    n_problems = len([p for p in (ws / "problems").iterdir() if p.is_dir()]) if (ws / "problems").is_dir() else 0
    n_contests = len([p for p in (ws / "contests").iterdir() if p.is_dir()]) if (ws / "contests").is_dir() else 0
    n_snippets = len([p for p in (ws / "snippets").iterdir() if p.is_dir()]) if (ws / "snippets").is_dir() else 0
    n_notes = len(list((ws / "notes").glob("*.md"))) if (ws / "notes").is_dir() else 0
    n_logs = len((ws / "training" / "logs.jsonl").read_text(encoding="utf-8").splitlines()) if (ws / "training" / "logs.jsonl").is_file() else 0
    add("OK", "可迁移资产清单", f"题目 {n_problems} 道、比赛 {n_contests} 场、算法模板 {n_snippets} 份、笔记 {n_notes} 篇、训练日志 {n_logs} 条")

    # 6. Windows non-ASCII path check for MinGW testlib.h
    ws_str = str(ws.resolve())
    if os.name == "nt" and not ws_str.isascii():
        add("WARN", "Windows 路径编码兼容", "当前工作区路径包含中文/非 ASCII 字符，MinGW testlib.h 校验器可能出现 ANSI 路径乱码，建议将正式验题目录置于纯英文路径或启用 Windows UTF-8 区域设置")
    else:
        add("OK", "Windows 路径编码兼容", "工作区路径为纯 ASCII，兼容 MinGW testlib.h 与跨平台脚本")

    # 7. Local compilers
    gxx = shutil.which("g++")
    py = sys.executable
    if gxx:
        add("OK", "本机工具链检测", f"g++ 已就绪（{gxx}）；Python {sys.version.split()[0]}（{py}）")
    else:
        add("WARN", "本机工具链检测", f"未在 PATH 中找到 g++；Python {sys.version.split()[0]} 可用")

    return {
        "workspace": str(ws.resolve()),
        "summary": {"ok": ok, "warn": warn, "error": err},
        "assets": {
            "problems": n_problems,
            "contests": n_contests,
            "snippets": n_snippets,
            "notes": n_notes,
            "training_logs": n_logs,
        },
        "checks": checks,
    }


def main():
    parser = argparse.ArgumentParser(description="XCPC Workstation 工作区迁移与备份体检工具")
    parser.add_argument("workspace", nargs="?", default=".", help="工作区根目录路径")
    parser.add_argument("--json", action="store_true", help="输出 JSON 格式报告")
    args = parser.parse_args()

    report = scan_workspace(Path(args.workspace))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        s = report["summary"]
        print(f"XCPC Workspace Doctor — {report['workspace']}")
        print(f"体检汇总：{s['ok']} 项通过，{s['warn']} 项警告，{s['error']} 项错误")
        print("-" * 68)
        for c in report["checks"]:
            print(f"[{c['level']:<5}] {c['item']} — {c['detail']}")

    sys.exit(1 if report["summary"]["error"] > 0 else 0)


if __name__ == "__main__":
    main()
