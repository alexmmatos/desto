"""Local, encrypted secrets store: global variables and per-script variables.

Values are encrypted at rest with Fernet (AES-128-CBC + HMAC) using a key kept in a separate
file with owner-only permissions. Names and scopes are stored as plain text metadata; only the
values - the actual credentials - are encrypted. Nothing here ever touches Redis, logs or the
session's shell command: callers get a plain {name: value} dict to pass as the new tmux
session's environment (see DestoService.start_tmux_session's env parameter).
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken

GLOBAL_SCOPE = "__global__"


@dataclass
class Secret:
    secret_id: str
    name: str
    scope: str  # GLOBAL_SCOPE or a script filename
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self, encrypted_value: str) -> dict:
        return {
            "id": self.secret_id,
            "name": self.name,
            "scope": self.scope,
            "created_at": self.created_at,
            "value": encrypted_value,
        }


class SecretsStore:
    """Encrypted key/value secrets, global or scoped to one script filename.

    Args:
        data_dir: where secrets.json and secret.key live. Defaults to ~/.desto.
    """

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir) if data_dir else Path.home() / ".desto"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.key_path = self.data_dir / "secret.key"
        self.store_path = self.data_dir / "secrets.json"
        self._fernet = Fernet(self._load_or_create_key())

    def _load_or_create_key(self) -> bytes:
        if self.key_path.exists():
            return self.key_path.read_bytes()
        key = Fernet.generate_key()
        self.key_path.write_bytes(key)
        os.chmod(self.key_path, 0o600)
        return key

    def _read_all(self) -> list[dict]:
        if not self.store_path.exists():
            return []
        try:
            return json.loads(self.store_path.read_text())
        except (json.JSONDecodeError, OSError):
            return []

    def _write_all(self, records: list[dict]) -> None:
        self.store_path.write_text(json.dumps(records, indent=2))
        os.chmod(self.store_path, 0o600)

    # --- Listing (never returns decrypted values) ---------------------------------

    def list_secrets(self, scope: Optional[str] = None) -> list[dict]:
        """Metadata only (id, name, scope, created_at) - no values, for scope or every secret."""
        records = self._read_all()
        if scope is not None:
            records = [r for r in records if r.get("scope") == scope]
        return [{k: v for k, v in r.items() if k != "value"} for r in records]

    def list_scopes_with_secrets(self) -> list[str]:
        """Script filenames (scopes other than global) that have at least one secret."""
        return sorted({r["scope"] for r in self._read_all() if r.get("scope") != GLOBAL_SCOPE})

    # --- CRUD -----------------------------------------------------------------------

    def add_secret(self, name: str, value: str, scope: str = GLOBAL_SCOPE) -> dict:
        name = (name or "").strip()
        if not name:
            raise ValueError("O nome da secret não pode ser vazio.")
        records = self._read_all()
        if any(r["name"] == name and r["scope"] == scope for r in records):
            raise ValueError(f"Já existe uma secret '{name}' nesse escopo.")
        secret = Secret(secret_id=str(uuid.uuid4()), name=name, scope=scope)
        encrypted = self._fernet.encrypt(value.encode()).decode()
        records.append(secret.to_dict(encrypted))
        self._write_all(records)
        return {k: v for k, v in records[-1].items() if k != "value"}

    def update_secret(self, secret_id: str, name: Optional[str] = None, value: Optional[str] = None) -> bool:
        records = self._read_all()
        for r in records:
            if r["id"] == secret_id:
                if name:
                    r["name"] = name.strip()
                if value is not None:
                    r["value"] = self._fernet.encrypt(value.encode()).decode()
                self._write_all(records)
                return True
        return False

    def delete_secret(self, secret_id: str) -> bool:
        records = self._read_all()
        remaining = [r for r in records if r["id"] != secret_id]
        if len(remaining) == len(records):
            return False
        self._write_all(remaining)
        return True

    # --- Reading values (only when actually needed) ---------------------------------

    def reveal(self, secret_id: str) -> Optional[str]:
        """Decrypt and return one secret's value, or None if it no longer exists or can't be read."""
        for r in self._read_all():
            if r["id"] == secret_id:
                try:
                    return self._fernet.decrypt(r["value"].encode()).decode()
                except InvalidToken:
                    return None
        return None

    def env_for_script(self, script_filename: str) -> dict[str, str]:
        """{name: value} for a script: global secrets first, then script-scoped ones override by name."""
        env: dict[str, str] = {}
        for scope in (GLOBAL_SCOPE, script_filename):
            for r in self._read_all():
                if r.get("scope") != scope:
                    continue
                try:
                    env[r["name"]] = self._fernet.decrypt(r["value"].encode()).decode()
                except InvalidToken:
                    continue
        return env
