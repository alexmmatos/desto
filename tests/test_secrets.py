import os
import stat

import pytest

from desto.core.secrets import GLOBAL_SCOPE, SecretsStore


@pytest.fixture
def store(tmp_path):
    return SecretsStore(data_dir=tmp_path)


def test_key_file_is_owner_only(store):
    mode = stat.S_IMODE(os.stat(store.key_path).st_mode)
    assert mode == 0o600


def test_add_list_and_reveal_global_secret(store):
    created = store.add_secret("API_KEY", "super-secret", GLOBAL_SCOPE)
    assert created["name"] == "API_KEY"
    assert "value" not in created  # list/create responses never carry the plaintext

    listed = store.list_secrets(GLOBAL_SCOPE)
    assert len(listed) == 1 and "value" not in listed[0]

    assert store.reveal(created["id"]) == "super-secret"


def test_value_is_encrypted_on_disk(store):
    store.add_secret("TOKEN", "do-not-leak-me", GLOBAL_SCOPE)
    raw = store.store_path.read_text()
    assert "do-not-leak-me" not in raw


def test_duplicate_name_in_same_scope_rejected(store):
    store.add_secret("DUP", "a", GLOBAL_SCOPE)
    with pytest.raises(ValueError):
        store.add_secret("DUP", "b", GLOBAL_SCOPE)


def test_same_name_allowed_in_different_scopes(store):
    store.add_secret("DUP", "a", GLOBAL_SCOPE)
    store.add_secret("DUP", "b", "my_script.py")  # should not raise


def test_update_and_delete_secret(store):
    created = store.add_secret("ROTATE_ME", "old", GLOBAL_SCOPE)
    assert store.update_secret(created["id"], value="new")
    assert store.reveal(created["id"]) == "new"
    assert store.delete_secret(created["id"])
    assert store.reveal(created["id"]) is None
    assert not store.delete_secret(created["id"])  # already gone


def test_env_for_script_merges_global_and_scoped_with_scoped_winning(store):
    store.add_secret("SHARED", "global-value", GLOBAL_SCOPE)
    store.add_secret("ONLY_GLOBAL", "g", GLOBAL_SCOPE)
    store.add_secret("SHARED", "script-value", "deploy.py")
    store.add_secret("ONLY_SCRIPT", "s", "deploy.py")

    env = store.env_for_script("deploy.py")
    assert env == {"SHARED": "script-value", "ONLY_GLOBAL": "g", "ONLY_SCRIPT": "s"}

    other_env = store.env_for_script("other.py")
    assert other_env == {"SHARED": "global-value", "ONLY_GLOBAL": "g"}
