# 本地运维与辅助优化工具集（`tools/`）

本目录包含面向 Windows 本地优先工作区的实用辅助工具，全部基于 Python 3 标准库实现（零外部依赖）：

## 1. 工作区跨机迁移体检工具（`workspace_doctor.py`）

用于跨设备 Git 同步前的只读诊断，自动检测：
- `workspace.toml` 与核心目录（`problems/`、`contests/`、`snippets/`、`notes/`、`training/`）完整性；
- `.gitignore` 规则覆盖情况（`build/`、`.xcpc/cache/`、`.xcpc/snippet-verify/`）；
- 敏感凭据防泄露扫描（绝不打印密钥明文）；
- Windows 中文/非 ASCII 路径对 MinGW `testlib.h` 校验器的编码兼容预警；
- 本机 `g++` 与 Python 解释器状态与可迁移资产盘点。

```powershell
python tools/workspace_doctor.py ./local_workspace
python tools/workspace_doctor.py ./local_workspace --json
```

## 2. 本地 Python 样例跑样与差异比对工具（`py_practice_runner.py`）

面向本地可信刷题代码，自动遍历 `samples/*.in` 与 `*.ans`，执行 CRLF→LF 归一化、超时强杀与逐行 unified diff 差异诊断：

```powershell
python tools/py_practice_runner.py ./solution.py --samples ./samples --timeout 2.0
```
