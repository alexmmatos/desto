"""Python packages for the configured interpreter: listing them and installing more via pip.

Lets the dashboard manage a script's dependencies without a terminal.
"""

import json
import shutil
import subprocess


def _list_command(python_executable: str) -> list[str]:
    # uv-managed venvs (the Docker image, `uv tool install`) have no pip module installed, but
    # uv itself can drive pip's interface against any interpreter; use it when present.
    if shutil.which("uv"):
        return ["uv", "pip", "list", "--python", python_executable, "--format=json"]
    return [python_executable, "-m", "pip", "list", "--format=json"]


def _install_command(python_executable: str, name: str) -> list[str]:
    if shutil.which("uv"):
        return ["uv", "pip", "install", "--python", python_executable, name]
    return [python_executable, "-m", "pip", "install", name]


def list_packages(python_executable: str = "python3") -> list[dict]:
    """Return [{"name": ..., "version": ...}] for every package installed, sorted by name."""
    result = subprocess.run(_list_command(python_executable), capture_output=True, text=True, timeout=30, check=True)
    return sorted(json.loads(result.stdout), key=lambda p: p["name"].lower())


def install_package(name: str, python_executable: str = "python3", timeout: int = 180) -> dict:
    """Install one package spec (e.g. "requests" or "requests==2.31.0").

    Returns {"ok": bool, "output": combined stdout+stderr}, so a failure's reason is visible.
    """
    try:
        result = subprocess.run(_install_command(python_executable, name), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "output": f"Timed out after {timeout}s"}
    return {"ok": result.returncode == 0, "output": result.stdout + result.stderr}
