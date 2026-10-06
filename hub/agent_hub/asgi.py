"""ASGI entrypoint for gunicorn/uvicorn: `agent_hub.asgi:app`."""

from agent_hub.main import create_app

app = create_app()
