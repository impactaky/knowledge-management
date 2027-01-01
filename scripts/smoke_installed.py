"""Start an installed knowledge-ui command on a synthetic store and use it over HTTP.

Usage: python scripts/smoke_installed.py [path to the knowledge-ui command]
Uses only the standard library, so it runs outside the project environment.
"""
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
IS_WINDOWS = os.name == "nt"


def get(url):
    with urlopen(url, timeout=5) as response:
        return response.read().decode("utf-8")


def use(base, article):
    assert "<title>Knowledge Browser</title>" in get(base + "/")
    tree = json.loads(get(base + "/api/tree"))
    assert "sample-articles" in [package["name"] for package in tree["packages"]], tree
    assert "Computing a window mean" in get(base + "/article?" + urlencode({"file": article}))
    for asset in ("water.min.css", "katex.min.css", "katex.min.js", "mermaid.min.js"):
        assert get(f"{base}/static/browser-assets/{asset}")
    assert json.loads(get(base + "/api/search?q=window%20mean&deep=false"))["index_results"]
    body = {"file": str(article), "quote": "window", "body": "確認コメント"}
    request = Request(base + "/api/comments", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urlopen(request, timeout=5) as response:
        assert response.status == 200
    assert "確認コメント" in get(base + "/api/comments?" + urlencode({"file": article}))
    sidecar = article.parent / ".comments" / article.name
    assert "確認コメント" in sidecar.read_text(encoding="utf-8")


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else shutil.which("knowledge-ui")
    assert command, "knowledge-ui is not on PATH"
    with tempfile.TemporaryDirectory(prefix="knowledge smoke ") as directory:
        store = (Path(directory) / "記事 store").resolve()
        shutil.copytree(ROOT / "examples/minimal", store)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env_file = Path(directory) / "runtime.env"
        env_file.write_text(f"FEDERATION_CATALOG='{(store / 'CATALOG.md').as_posix()}'\nUI_PORT={port}\n"
                            f"KNOWLEDGE_DATA_DIR='{(Path(directory) / 'data').as_posix()}'\n", encoding="utf-8")
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("FEDERATION_", "KNOWLEDGE_", "MEILI_", "OLLAMA_", "UI_", "PYTHONPATH"))}
        options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if IS_WINDOWS else {}
        log_path = Path(directory) / "ui.log"
        with log_path.open("wb") as log:
            process = subprocess.Popen([command, "--no-browser", "--env-file", str(env_file)],
                                       cwd=directory, env=env, stdout=log, stderr=log, **options)
        base = f"http://127.0.0.1:{port}"
        try:
            for _ in range(150):
                try:
                    get(base + "/")
                    break
                except OSError:
                    assert process.poll() is None, "knowledge-ui exited early"
                    time.sleep(0.2)
            use(base, store / "articles/measurement/window-mean.md")
            process.send_signal(signal.CTRL_BREAK_EVENT if IS_WINDOWS else signal.SIGTERM)
            process.wait(timeout=20)
            with socket.socket() as sock:
                assert sock.connect_ex(("127.0.0.1", port)) != 0, "the server is still running"
        except BaseException:
            print(log_path.read_text(encoding="utf-8", errors="replace"), file=sys.stderr)
            raise
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    print("Installed command passed: startup, article, assets, search, comment, shutdown")


if __name__ == "__main__":
    main()
