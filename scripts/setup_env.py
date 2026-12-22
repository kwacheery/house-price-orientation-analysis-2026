"""成果展示环境一键准备：零第三方依赖，只校验静态前端并可选启动本地静态服务。

答辩现场的「成果展示」只需要浏览器打开静态页面即可，不需要 Python 第三方包：

- 前端文件：`web/frontend/index.html`（JS + 本地 ECharts + 导出 JSON）
- 保底文件：`web/frontend/fallback.html`（纯 HTML + CSS，无 JS、无网络）
- 两者都可用 Python 标准库 `http.server` 直接托管。

因此本脚本**不再安装 numpy / pandas / sklearn / Playwright 等重量级依赖**，
只做三件事：

1. 检查 Python >= 3.11（标准库即可）；
2. 校验 `web/frontend/` 的页面、资源与 9 个静态 JSON 是否齐全且可解析；
3. 用 `--serve` 启动标准库静态服务器，浏览器直接打开展示。

如果需要跑 W1–W7 全链路或本地 FastAPI 动态版，仍按 README 使用 `.venv` 与
`requirements.txt`；本脚本的定位是「打不开也能展示成果」的最低保障。

用法：

    python scripts/setup_env.py                 # 只校验
    python scripts/setup_env.py --serve         # 校验并启动静态服务（0.0.0.0:8000）
    python scripts/setup_env.py --serve --port 8080
    python scripts/setup_env.py --check-only    # 显式只校验，不启动
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = PROJECT_ROOT / "web" / "frontend"

MIN_PYTHON = (3, 11)

REQUIRED_FILES = (
    "index.html",
    "fallback.html",
    "assets/style.css",
    "assets/echarts.min.js",
    "js/config.js",
    "js/app.js",
)

EXPECTED_JSON = (
    "overview.json",
    "preprocessing.json",
    "price_comparison.json",
    "orientation.json",
    "metrics.json",
    "importance.json",
    "static_model.json",
    "predictions.json",
    "fields.json",
)


def configure_encoding() -> None:
    """Windows GBK 控制台下把输出切到 UTF-8。"""
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass


def check_python() -> bool:
    """校验 Python 版本满足最低要求。"""
    version = sys.version_info[:2]
    if version < MIN_PYTHON:
        print(f"[失败] Python {sys.version.split()[0]} 过低，要求 >= {MIN_PYTHON[0]}.{MIN_PYTHON[1]}")
        return False
    print(f"[通过] Python {sys.version.split()[0]}（仅用标准库，无需第三方依赖）")
    return True


def check_files() -> list[str]:
    """检查前端页面与资源是否齐全，返回缺失项。"""
    missing: list[str] = []
    for rel in REQUIRED_FILES:
        path = FRONTEND_DIR / rel
        if path.is_file() and path.stat().st_size > 0:
            print(f"[通过] 资源 {rel}（{path.stat().st_size} 字节）")
        else:
            print(f"[失败] 资源缺失或为空：{rel}")
            missing.append(rel)
    return missing


def check_json() -> list[str]:
    """校验 9 个静态 JSON 可解析且不含非法 NaN。"""
    problems: list[str] = []
    data_dir = FRONTEND_DIR / "data"

    def reject_constant(value: str) -> None:
        raise ValueError(f"非法常量 {value}")

    for name in EXPECTED_JSON:
        path = data_dir / name
        if not path.is_file():
            print(f"[失败] 静态数据缺失：data/{name}")
            problems.append(name)
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)
        except (OSError, ValueError) as exc:
            print(f"[失败] 静态数据无法解析：data/{name}（{exc}）")
            problems.append(name)
        else:
            print(f"[通过] 静态数据 data/{name}（{path.stat().st_size} 字节）")
    return problems


def check() -> bool:
    """完整校验，返回是否全部就绪。"""
    print("=" * 72)
    print("城市房价预测与朝向溢价分析 — 成果展示环境校验")
    print(f"前端目录：{FRONTEND_DIR}")
    print("=" * 72)
    ok = check_python()
    missing = check_files()
    problems = check_json()
    ok = ok and not missing and not problems
    print("-" * 72)
    if ok:
        print("成果展示环境就绪：可直接打开 index.html，或运行 --serve 启动本地服务。")
        print("若 JS / ECharts / 网络异常，打开 fallback.html（纯 HTML + CSS 保底版）。")
    else:
        print(f"未就绪：缺失资源 {missing or '无'}；异常数据 {problems or '无'}。")
    return ok


class FrontendHandler(SimpleHTTPRequestHandler):
    """把 web/frontend 作为站点根目录托管，保证页面相对路径可用。"""

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, directory=str(FRONTEND_DIR), **kwargs)  # type: ignore[arg-type]

    def log_message(self, fmt: str, *args: object) -> None:
        """保持答辩演示输出干净；需要排查时可直接改回 super()。"""
        pass


def serve(host: str, port: int) -> int:
    """用标准库启动静态服务，直到 Ctrl+C。"""
    address = (host, port)
    server = ThreadingHTTPServer(address, FrontendHandler)
    print(f"\n静态服务已启动：http://{host}:{port}/index.html")
    print(f"纯 HTML 保底版：http://{host}:{port}/fallback.html")
    print("按 Ctrl+C 停止服务。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")
    finally:
        server.server_close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="成果展示环境：零依赖校验 + 静态服务")
    parser.add_argument("--serve", action="store_true", help="校验通过后启动标准库静态服务")
    parser.add_argument("--check-only", action="store_true", help="只校验，不启动服务（默认）")
    parser.add_argument("--host", default="127.0.0.1", help="静态服务监听地址")
    parser.add_argument("--port", type=int, default=8000, help="静态服务端口")
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_encoding()
    args = build_parser().parse_args(argv)
    if not check():
        return 1
    if args.serve and not args.check_only:
        return serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
