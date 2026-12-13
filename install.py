"""Install the Windows PC tools from the repository root with Python 3.11+."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request
import venv

ROOT = Path(__file__).resolve().parent
MODELS = ("qwen2.5:3b", "qwen2.5:1.5b")


def run(*args, timeout=1200):
    subprocess.run(args, cwd=ROOT, timeout=timeout, check=True)


def main():
    if os.name != "nt" or sys.version_info < (3, 11):
        sys.exit("Use Windows and Python 3.11+ (tested with 3.13).")
    env = ROOT / ".venv"
    python = env / "Scripts/python.exe"
    if not python.exists():
        venv.create(env, with_pip=True)
    run(python, "-m", "pip", "install", "--disable-pip-version-check", "-r", "src/requirements.txt")
    run(python, "-m", "pip", "check")
    os.environ["OLLAMA_HOST"] = "127.0.0.1:11434"
    folder = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama"
    if not shutil.which("ollama") and not (folder / "ollama.exe").is_file():
        if not shutil.which("winget"):
            sys.exit("Install Ollama from https://ollama.com/download/windows and rerun.")
        run("winget", "install", "--id", "Ollama.Ollama", "-e", "--source", "winget")
    cli = shutil.which("ollama") or folder / "ollama.exe"
    api = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for attempt in range(31):
        try:
            with api.open("http://127.0.0.1:11434/api/tags", timeout=2) as res:
                import json
                installed = {m["name"] for m in json.load(res)["models"]}
            break
        except OSError:
            if attempt == 0 and (folder / "ollama app.exe").exists():
                os.startfile(folder / "ollama app.exe")
            time.sleep(1)
    else:
        sys.exit("Start Ollama locally and rerun this installer.")
    for model in MODELS:
        if model not in installed:
            run(cli, "pull", model, timeout=1800)
    run(cli, "list")
    print("PC environment ready. See docs/ollama.md for hardware setup.")


if __name__ == "__main__":
    main()
