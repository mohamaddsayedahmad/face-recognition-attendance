"""FastAPI transport layer. Loads .env before any submodule reads settings."""

from infrastructure.settings import load_env

load_env()
