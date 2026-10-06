"""Gunicorn settings for production. Values can be overridden with GUNICORN_* env vars."""

import os

# Container-internal bind; only Caddy is published.
bind = os.environ.get("GUNICORN_BIND", "0.0.0.0:8000")
workers = int(os.environ.get("GUNICORN_WORKERS", "2"))
worker_class = "uvicorn_worker.UvicornWorker"
timeout = int(os.environ.get("GUNICORN_TIMEOUT", "60"))
graceful_timeout = 30
keepalive = 5
max_requests = 2000
max_requests_jitter = 200
accesslog = None  # access logs come from RequestContextMiddleware
errorlog = "-"
# /tmp is a tmpfs in the container (read-only rootfs).
worker_tmp_dir = "/tmp"  # noqa: S108 # nosec B108
forwarded_allow_ips = os.environ.get("FORWARDED_ALLOW_IPS", "*")
# Control socket is not used; the rootfs is read-only.
control_socket_disable = True
