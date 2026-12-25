"""Network and login settings for the dashboard, shared by the NiceGUI app and the API."""

import ipaddress
import hmac
import os
import secrets
import socket
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class AuthConfig:
    """Network and login settings for the dashboard."""

    host: str
    port: int
    password: str
    storage_secret: str


def get_auth_config() -> AuthConfig:
    """Read the dashboard settings from environment variables."""
    return AuthConfig(
        # An empty host would make the server listen on all interfaces, so it falls back to loopback instead.
        host=os.getenv("DESTO_HOST", "").strip() or "127.0.0.1",
        port=int(os.getenv("DESTO_PORT", "").strip() or "8809"),
        password=os.getenv("DESTO_PASSWORD", ""),
        # Without a fixed secret a random one is generated, so browser sessions end when the process restarts.
        storage_secret=os.getenv("DESTO_STORAGE_SECRET", "") or secrets.token_urlsafe(32),
    )


def is_loopback(host: str) -> bool:
    """Return True if the host only accepts connections from this machine."""
    host = host.strip().strip("[]").lower()
    if host == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        # Other hostnames and empty values are treated as reachable from the network.
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return address.is_loopback


def check_password(candidate: str, expected: str) -> bool:
    """Compare two passwords in constant time. An empty expected password never matches."""
    if not expected:
        return False
    return hmac.compare_digest(candidate.encode("utf-8"), expected.encode("utf-8"))


def safe_redirect_target(target: Optional[str]) -> str:
    """Return a same-site path to redirect to after login, or "/" for anything else."""
    # Protocol-relative ("//host") and backslash forms are treated as other hosts by browsers.
    if not target or not target.startswith("/") or target.startswith("//") or "\\" in target:
        return "/"
    return target


def port_is_free(host: str, port: int) -> bool:
    """Return True if the dashboard can listen on host:port."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        # Same option uvicorn uses, so a port left in TIME_WAIT still counts as free.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host.strip("[]"), port))
        except OSError:
            return False
    return True
