"""Service entry point.

Run with: python -m python_app2.main
"""

import uvicorn

from python_app2 import __version__
from python_app2.app import create_app
from python_app2.config import AppConfig
from python_commons.logging import get_logger, setup_logging


def main() -> None:
    cfg = AppConfig()
    setup_logging(cfg.log_level, cfg.app_mode)
    log = get_logger(cfg.app_name)
    log.info("server starting", version=__version__, mode=cfg.app_mode, port=cfg.app_port, tls=cfg.tls_enabled)

    app = create_app(cfg)

    ssl_kwargs: dict = {}
    if cfg.tls_enabled and cfg.tls_cert_file and cfg.tls_key_file:
        ssl_kwargs = {"ssl_certfile": cfg.tls_cert_file, "ssl_keyfile": cfg.tls_key_file}

    uvicorn.run(app, host="0.0.0.0", port=cfg.app_port, log_config=None, **ssl_kwargs)


if __name__ == "__main__":
    main()
