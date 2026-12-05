"""The Vercel deployment's requirements.txt (repo root) lists the backend's packages, minus the uvicorn server."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _packages(path: Path) -> set[str]:
    lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    return {line for line in lines if line and not line.startswith("#")}


def test_vercel_requirements_match_the_backend():
    backend = {p for p in _packages(ROOT / "backend" / "requirements.txt") if not p.startswith("uvicorn")}
    assert _packages(ROOT / "requirements.txt") == backend
