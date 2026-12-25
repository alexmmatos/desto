import os
import tempfile

_SCRIPTS_DIR = tempfile.mkdtemp()
_LOGS_DIR = tempfile.mkdtemp()

# DestoService reads DESTO_SCRIPTS_DIR/DESTO_LOGS_DIR once, at import time (desto.api.state
# builds its singleton at module load). Set them only for that import, then restore the
# environment so other test modules' own tmp_path-based directories aren't silently overridden.
_prev_scripts_dir = os.environ.get("DESTO_SCRIPTS_DIR")
_prev_logs_dir = os.environ.get("DESTO_LOGS_DIR")
os.environ["DESTO_SCRIPTS_DIR"] = _SCRIPTS_DIR
os.environ["DESTO_LOGS_DIR"] = _LOGS_DIR
try:
    from fastapi.testclient import TestClient  # noqa: E402

    from desto.api.app import app  # noqa: E402
finally:
    if _prev_scripts_dir is None:
        os.environ.pop("DESTO_SCRIPTS_DIR", None)
    else:
        os.environ["DESTO_SCRIPTS_DIR"] = _prev_scripts_dir
    if _prev_logs_dir is None:
        os.environ.pop("DESTO_LOGS_DIR", None)
    else:
        os.environ["DESTO_LOGS_DIR"] = _prev_logs_dir

client = TestClient(app)


def test_snapshot_shape():
    resp = client.get("/api/snapshot")
    assert resp.status_code == 200
    data = resp.json()
    assert set(data.keys()) == {"rows", "counts", "scheduled", "usage"}
    assert isinstance(data["counts"]["total"], int)


def test_scripts_list_empty_by_default():
    resp = client.get("/api/scripts")
    assert resp.status_code == 200
    assert resp.json() == []


def test_settings_reports_real_state():
    resp = client.get("/api/settings")
    assert resp.status_code == 200
    data = resp.json()
    assert data["scripts_dir"] == _SCRIPTS_DIR
    assert data["logs_dir"] == _LOGS_DIR
    assert "redis_connected" in data


def test_secrets_round_trip():
    created = client.post("/api/secrets", json={"name": "API_KEY", "value": "s3cret", "scope": "__global__"}).json()
    assert "value" not in created

    listed = client.get("/api/secrets").json()
    assert any(s["name"] == "API_KEY" for s in listed["__global__"])

    revealed = client.get(f"/api/secrets/{created['id']}/reveal").json()
    assert revealed["value"] == "s3cret"

    assert client.delete(f"/api/secrets/{created['id']}").json()["ok"] is True
    assert client.get(f"/api/secrets/{created['id']}/reveal").status_code == 404


def test_duplicate_secret_name_rejected():
    client.post("/api/secrets", json={"name": "DUP", "value": "a", "scope": "__global__"})
    resp = client.post("/api/secrets", json={"name": "DUP", "value": "b", "scope": "__global__"})
    assert resp.status_code == 400
    client.delete(f"/api/secrets/{client.get('/api/secrets').json()['__global__'][-1]['id']}")


def test_chain_queue_round_trip():
    assert client.get("/api/chain").json() == []
    client.post("/api/chain", json={"script_path": "/tmp/fake.sh", "arguments": "."})
    assert len(client.get("/api/chain").json()) == 1
    client.delete("/api/chain")
    assert client.get("/api/chain").json() == []


def test_script_not_found_returns_404():
    resp = client.post("/api/scripts/does-not-exist.sh/run", json={"session_name": "x"})
    assert resp.status_code == 404


def test_invoke_runs_script_synchronously_and_returns_output():
    script = os.path.join(_SCRIPTS_DIR, "invoke_me.sh")
    with open(script, "w") as f:
        f.write("#!/bin/bash\necho hello\n")
    os.chmod(script, 0o755)

    resp = client.post("/api/scripts/invoke_me.sh/invoke", json={})
    assert resp.status_code == 200
    data = resp.json()
    assert data["stdout"] == "hello\n"
    assert data["exit_code"] == 0


def test_invoke_not_found_returns_404():
    resp = client.post("/api/scripts/does-not-exist.sh/invoke", json={})
    assert resp.status_code == 404


def test_list_packages_includes_pip():
    resp = client.get("/api/packages")
    assert resp.status_code == 200
    names = [p["name"].lower() for p in resp.json()]
    assert "pip" in names


def test_install_package_rejects_blank_name():
    resp = client.post("/api/packages", json={"name": "  "})
    assert resp.status_code == 400


def test_install_package_reports_pip_failure(monkeypatch):
    from desto.api import app as app_module

    monkeypatch.setattr(app_module.packages, "install_package", lambda *a, **k: {"ok": False, "output": "boom"})
    resp = client.post("/api/packages", json={"name": "does-not-exist"})
    assert resp.status_code == 400
    assert "boom" in resp.json()["detail"]
