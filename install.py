"""Prepare the PC tools from the repository root with Python 3.11+."""
import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import venv

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
MODELS = ("qwen2.5:3b", "qwen2.5:1.5b")


def run(*args, timeout=1200):
    subprocess.run(args, cwd=ROOT, timeout=timeout, check=True)


def ollama_cli():
    cli = shutil.which("ollama")
    if os.name == "nt":
        binary = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/ollama.exe"
        if not cli and not binary.is_file():
            if not shutil.which("winget"):
                sys.exit("Install Ollama from https://ollama.com/download/windows and rerun.")
            run("winget", "install", "--id", "Ollama.Ollama", "-e", "--source", "winget")
        return Path(shutil.which("ollama") or binary)

    # Keep a local Linux installation isolated from any system service.
    folder = ENV / "ollama"
    binary = folder / "bin/ollama"
    if not binary.exists() and cli:
        return Path(cli)
    if not binary.exists():
        arch = {"x86_64": "amd64", "aarch64": "arm64"}.get(platform.machine())
        if not arch or not all(shutil.which(cmd) for cmd in ("curl", "tar", "zstd")):
            sys.exit("Install curl, tar and zstd, or install Ollama for Linux separately.")
        ENV.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ENV) as tmp:
            archive = Path(tmp) / "ollama.tar.zst"
            run("curl", "-fL", "--retry", "2", "-o", archive,
                f"https://ollama.com/download/ollama-linux-{arch}.tar.zst")
            folder.mkdir(exist_ok=True)
            run("tar", "--zstd", "-xf", archive, "-C", folder)
    os.environ["HOME"] = str(folder)
    return binary


def prepare_models(cli):
    api = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    server = None
    try:
        for attempt in range(31):
            try:
                with api.open("http://127.0.0.1:11434/api/tags", timeout=2) as res:
                    installed = {m["name"] for m in json.load(res)["models"]}
                break
            except OSError:
                if attempt == 0:
                    if os.name != "nt":
                        server = subprocess.Popen([cli, "serve"])
                    elif (cli.parent / "ollama app.exe").exists():
                        os.startfile(cli.parent / "ollama app.exe")
                time.sleep(1)
        else:
            sys.exit("Start Ollama locally and rerun this installer.")
        for model in MODELS:
            if model not in installed:
                run(cli, "pull", model, timeout=1800)
        run(cli, "list")
    finally:
        if server is not None:
            server.terminate()
            server.wait(timeout=15)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--python-only", action="store_true", help="Skip Ollama and models")
    mode.add_argument("--serve", action="store_true", help="Run Ollama locally in this terminal")
    args = parser.parse_args()
    if (os.name != "nt" and sys.platform != "linux") or sys.version_info < (3, 11):
        sys.exit("Use Linux or Windows and Python 3.11+.")
    os.environ["OLLAMA_HOST"] = "127.0.0.1:11434"
    if args.serve:
        cli = ollama_cli()
        if os.name != "nt":
            os.execv(cli, [str(cli), "serve"])
        subprocess.run([cli, "serve"], check=True)
        return
    python = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        venv.create(ENV, with_pip=True)
    run(python, "-m", "pip", "install", "--disable-pip-version-check", "-r", "src/requirements.txt")
    run(python, "-m", "pip", "check")
    if not args.python_only:
        prepare_models(ollama_cli())
        print("If Ollama is stopped, run this script with --serve in another terminal.")
    print("PC environment ready. See docs/ollama.md for the demo.")


if __name__ == "__main__":
    main()
