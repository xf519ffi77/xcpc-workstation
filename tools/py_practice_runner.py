#!/usr/bin/env python3
"""
XCPC Workstation 本地 Python 样例跑样与差异比对工具
面向对象：可信本地刷题代码，自动发现 samples/*.in 与 *.ans，
执行 CRLF->LF 归一化、超时强杀与逐行差异诊断。
"""
from __future__ import annotations

import argparse
import difflib
import subprocess
import sys
import time
from pathlib import Path


def normalize(text: str) -> str:
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def run_samples(script: Path, samples_dir: Path, timeout_sec: float) -> int:
    ins = sorted(samples_dir.glob("*.in"))
    if not ins:
        print(f"[ERROR] 未在 {samples_dir} 中找到 *.in 样例文件")
        return 2

    print(f"Python 本地跑样器 | 解释器: Python {sys.version.split()[0]} | 脚本: {script.name} | 时限: {timeout_sec:.1f}s")
    print("-" * 68)
    passed = 0
    for in_file in ins:
        ans_file = in_file.with_suffix(".ans")
        if not ans_file.is_file():
            ans_file = in_file.with_suffix(".out")
        inp = in_file.read_text(encoding="utf-8", errors="replace")
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                [sys.executable, str(script)],
                input=inp,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=timeout_sec,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
        except subprocess.TimeoutExpired:
            print(f"[TLE ] {in_file.name:<12} > {timeout_sec * 1000:.0f} ms")
            continue

        if proc.returncode != 0:
            err_line = (proc.stderr.strip().splitlines() or ["Runtime Error"])[-1]
            print(f"[RE  ] {in_file.name:<12} {elapsed_ms:6.1f} ms | exit={proc.returncode} | {err_line}")
            continue

        if not ans_file.is_file():
            print(f"[RUN ] {in_file.name:<12} {elapsed_ms:6.1f} ms | 无标准输出文件，跳过比对")
            passed += 1
            continue

        got = normalize(proc.stdout)
        exp = normalize(ans_file.read_text(encoding="utf-8", errors="replace"))
        if got == exp:
            print(f"[AC  ] {in_file.name:<12} {elapsed_ms:6.1f} ms")
            passed += 1
        else:
            print(f"[WA  ] {in_file.name:<12} {elapsed_ms:6.1f} ms")
            diff = list(difflib.unified_diff(
                exp.splitlines(), got.splitlines(),
                fromfile=ans_file.name, tofile="stdout", lineterm=""
            ))
            for line in diff[:10]:
                print("       " + line)

    print("-" * 68)
    print(f"结果汇总：{passed}/{len(ins)} 组样例通过")
    return 0 if passed == len(ins) else 1


def main():
    parser = argparse.ArgumentParser(description="XCPC 本地 Python 样例跑样工具")
    parser.add_argument("script", help="待测 Python 解法脚本路径")
    parser.add_argument("--samples", default="samples", help="样例目录（默认 samples）")
    parser.add_argument("--timeout", type=float, default=2.0, help="单组样例超时秒数（默认 2.0s）")
    args = parser.parse_args()
    sys.exit(run_samples(Path(args.script), Path(args.samples), args.timeout))


if __name__ == "__main__":
    main()
