# ADR 0001: Python 3.14 + FastAPI, one service

Status: accepted (2026-10-07)

## Context
Needs: OAuth server, HTML UI, JSON API, MCP server, background jobs; small team; one VPS.
## Decision
One FastAPI application (gunicorn + uvicorn workers) serving UI (Jinja2 + HTMX), API, OAuth and MCP; a scheduler process from the same image; PostgreSQL; no Node build.
## Consequences
Simple deploy and testing (one image, Testcontainers). The official MCP Python SDK runs in-process. Horizontal scaling is possible because all state is in PostgreSQL and MCP runs stateless.
