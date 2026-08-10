"""Static registration for the incremental Vue frontend build."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles


FRONTEND_DIST_DIR = Path(__file__).resolve().parents[1] / "frontend" / "dist"


def register_vue_frontend(app: FastAPI, dist_dir: Path = FRONTEND_DIST_DIR) -> None:
    """Register production assets used by the formal HTML entry points."""
    if dist_dir.exists():
        app.mount(
            "/vue-static",
            StaticFiles(directory=dist_dir),
            name="vue-static",
        )
