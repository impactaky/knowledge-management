"""Start the Knowledge Browser from a checkout or an installed wheel."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import threading
import time
from urllib.request import urlopen
import webbrowser

from dotenv import dotenv_values
from platformdirs import user_config_path

PACKAGE_DIR = Path(__file__).resolve().parent
INSTALLED_APP = PACKAGE_DIR / "foundation" / "tools" / "knowledge-ui"
APP_DIR = INSTALLED_APP if INSTALLED_APP.is_dir() else PACKAGE_DIR.parent


def default_env_file() -> Path:
    return user_config_path("knowledge-management", appauthor=False) / "runtime.env"


def load_env_file(path: Path) -> None:
    """Values already present in the process environment win."""
    for key, value in dotenv_values(path, encoding="utf-8").items():
        if value is not None:
            os.environ.setdefault(key, value)


def catalog_from_answer(answer: str) -> Path | None:
    """Accept a store folder or its CATALOG.md, including a quoted Windows path."""
    answer = answer.strip().strip('"').strip("'")
    if not answer:
        return None
    path = Path(answer).expanduser()
    if path.is_dir():
        path = path / "CATALOG.md"
    return path.resolve() if path.is_file() else None


def save_catalog(env_file: Path, catalog: Path) -> None:
    # Forward slashes work on Windows and need no dotenv escaping.
    value = catalog.as_posix().replace("'", "\\'")
    text = env_file.read_text(encoding="utf-8") if env_file.exists() else ""
    if text and not text.endswith("\n"):
        text += "\n"
    env_file.parent.mkdir(parents=True, exist_ok=True)
    env_file.write_text(f"{text}FEDERATION_CATALOG='{value}'\n", encoding="utf-8")


def ask_for_catalog(env_file: Path) -> None:
    print("記事のフォルダ (CATALOG.md があるフォルダ) を入力してください。")
    print("Enter the folder that contains CATALOG.md.")
    while True:
        catalog = catalog_from_answer(input("> "))
        if catalog is not None:
            break
        print("CATALOG.md が見つかりません。 / CATALOG.md was not found there.")
    save_catalog(env_file, catalog)
    os.environ["FEDERATION_CATALOG"] = str(catalog)
    print(f"Saved to {env_file}")


def is_knowledge_ui(url: str) -> bool:
    try:
        with urlopen(url, timeout=1) as response:
            return b"<title>Knowledge Browser</title>" in response.read()
    except OSError:
        return False


def open_when_ready(url: str, timeout: float = 60) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_knowledge_ui(url):
            webbrowser.open(url)
            return
        time.sleep(0.3)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="knowledge-ui", description="Start the Knowledge Browser UI.")
    parser.add_argument("--env-file", type=Path, help=f"settings file (default: {default_env_file()}, if present)")
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser window")
    parser.add_argument("--check-config", action="store_true", help="validate settings and exit")
    args = parser.parse_args(argv)

    # Child processes and redirected output must handle Japanese text on Windows.
    os.environ.setdefault("PYTHONUTF8", "1")
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    env_file = (args.env_file or default_env_file()).absolute()
    if env_file.is_file():
        load_env_file(env_file)
    elif args.env_file:
        print(f"Error: env file not found: {env_file}", file=sys.stderr)
        return 1

    if not (os.environ.get("FEDERATION_CATALOG") or os.environ.get("KNOWLEDGE_CATALOG")):
        if sys.stdin.isatty() and not args.check_config:
            try:
                ask_for_catalog(env_file)
            except (EOFError, KeyboardInterrupt):
                return 1

    sys.path.insert(0, str(APP_DIR))
    import launch

    if args.check_config:
        return launch.main(["--check-config"])
    if not args.no_browser:
        host = os.environ.get("UI_HOST", "127.0.0.1")
        if launch.is_loopback_host(host):
            url = f"http://{host}:{os.environ.get('UI_PORT', '7776')}/"
            if is_knowledge_ui(url):
                print(f"Already running at {url}")
                webbrowser.open(url)
                return 0
            threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
    return launch.main([])


if __name__ == "__main__":
    sys.exit(main())
