"""Run the desto dashboard (API + built React frontend) with: python -m desto.api, or `desto`."""

import sys

import uvicorn
from loguru import logger

from desto.core.auth import get_auth_config, is_loopback, port_is_free


def main():
    cfg = get_auth_config()

    if not port_is_free(cfg.host, cfg.port):
        logger.error(
            f"Port {cfg.port} on {cfg.host} is already in use, so the dashboard can't start.\n"
            f"Is desto already running? Open http://localhost:{cfg.port} to check, or stop it first "
            "(for Docker, run 'docker compose down' in the desto folder).\n"
            f"To run on another port instead: DESTO_PORT={cfg.port + 1} desto"
        )
        sys.exit(1)

    if not is_loopback(cfg.host) and not cfg.password:
        logger.warning(
            f"desto dashboard is reachable on {cfg.host}:{cfg.port} without a password.\n"
            "Anyone who can reach this address can run commands on this machine.\n"
            "Set DESTO_PASSWORD to require a login, or set DESTO_HOST=127.0.0.1 to keep the dashboard local."
        )
    logger.info(f"Serving the desto dashboard at http://{cfg.host}:{cfg.port}")

    uvicorn.run("desto.api.app:app", host=cfg.host, port=cfg.port)


if __name__ == "__main__":
    main()
