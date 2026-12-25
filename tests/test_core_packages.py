import subprocess
import sys

from desto.core import packages


def test_list_packages_returns_sorted_name_version_pairs():
    result = packages.list_packages(sys.executable)
    assert any(p["name"].lower() == "pip" for p in result)
    names = [p["name"].lower() for p in result]
    assert names == sorted(names)


def test_commands_use_uv_pip_when_uv_is_on_path(monkeypatch):
    monkeypatch.setattr(packages.shutil, "which", lambda name: "/usr/local/bin/uv")
    assert packages._list_command("/app/.venv/bin/python3") == [
        "uv",
        "pip",
        "list",
        "--python",
        "/app/.venv/bin/python3",
        "--format=json",
    ]
    assert packages._install_command("/app/.venv/bin/python3", "requests") == [
        "uv",
        "pip",
        "install",
        "--python",
        "/app/.venv/bin/python3",
        "requests",
    ]


def test_commands_fall_back_to_pip_module_without_uv(monkeypatch):
    monkeypatch.setattr(packages.shutil, "which", lambda name: None)
    assert packages._list_command("python3") == ["python3", "-m", "pip", "list", "--format=json"]
    assert packages._install_command("python3", "requests") == ["python3", "-m", "pip", "install", "requests"]


def test_install_package_reports_success(monkeypatch):
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a[0], 0, stdout="Successfully installed foo\n", stderr="")
    )
    result = packages.install_package("foo")
    assert result == {"ok": True, "output": "Successfully installed foo\n"}


def test_install_package_reports_failure(monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a[0], 1, stdout="", stderr="No matching distribution"))
    result = packages.install_package("does-not-exist")
    assert result["ok"] is False
    assert "No matching distribution" in result["output"]


def test_install_package_reports_timeout(monkeypatch):
    def raise_timeout(*a, **k):
        raise subprocess.TimeoutExpired(cmd=a[0], timeout=1)

    monkeypatch.setattr(subprocess, "run", raise_timeout)
    result = packages.install_package("slow-pkg", timeout=1)
    assert result["ok"] is False
    assert "Timed out" in result["output"]
