"""Vercel entry point: the NutriSense API as one Python function, next to the web app (see vercel.json).

This is a public DEMO with fictional data, set up so it works on Vercel's free plan with no settings at all:
- The web app is built into `public/` and served by Vercel; every /api/... request comes here.
- Database: if the project has a PostgreSQL database connected (Vercel Storage -> Neon, which sets DATABASE_URL),
  the data is kept. Without one, each server instance starts from fresh demo data in /tmp and loses changes when
  Vercel stops it (after some minutes without visitors).
- Secrets: NUTRISENSE_JWT_SECRET and NUTRISENSE_ENCRYPTION_KEY from the project's environment variables (set them:
  README, "Put it online"). Without them, random ones are made once and kept in the database, so every server
  instance uses the same ones; fine for demo data, not for real data (the key sits next to the data it protects).
  Without them AND without PostgreSQL, each instance makes its own, so a login token from one instance is refused by
  the next one and the app keeps returning to the login page: a warning is logged.
For real data, use the Docker image with a managed database and fixed secrets (README, "Production checklist").
"""
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

# libpq settings psycopg2 understands; hosted databases sometimes add others (e.g. Supabase's "supa") that it refuses.
_LIBPQ_PARAMS = {"sslmode", "sslrootcert", "channel_binding", "connect_timeout", "options", "application_name", "target_session_attrs"}


def _database_url() -> str:
    url = os.environ.get("DATABASE_URL") or os.environ.get("POSTGRES_URL")
    if not url:
        return "sqlite:////tmp/nutrisense/nutrisense.db"
    parts = urlsplit(url)
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query) if k in _LIBPQ_PARAMS])
    return urlunsplit(parts._replace(scheme="postgresql+psycopg2", query=query))


def _shared_secrets(engine) -> dict[str, str]:
    """Secrets made once and stored in the database, so all instances (and restarts, with PostgreSQL) agree."""
    from sqlalchemy import text

    with engine.begin() as c:
        c.execute(text("CREATE TABLE IF NOT EXISTS nutrisense_demo_secrets (name VARCHAR(64) PRIMARY KEY, value VARCHAR(128) NOT NULL)"))
        for name in ("NUTRISENSE_JWT_SECRET", "NUTRISENSE_ENCRYPTION_KEY"):
            c.execute(text("INSERT INTO nutrisense_demo_secrets (name, value) VALUES (:n, :v) ON CONFLICT (name) DO NOTHING"),
                      {"n": name, "v": secrets.token_hex(32)})
        return dict(c.execute(text("SELECT name, value FROM nutrisense_demo_secrets")).all())


Path("/tmp/nutrisense").mkdir(parents=True, exist_ok=True)
for key, value in {
    "NUTRISENSE_ENVIRONMENT": "production",
    "NUTRISENSE_SEED_DEMO_DATA": "true",
    "NUTRISENSE_ALLOW_DEMO": "1",
    "NUTRISENSE_DATABASE_URL": _database_url(),
    "NUTRISENSE_MODEL_DIR": "/tmp/nutrisense/models",
    "NUTRISENSE_UPLOAD_DIR": "/tmp/nutrisense/uploads",
    "NUTRISENSE_WEB_DIR": "/tmp/nutrisense/no-web",  # Vercel serves the web app itself, from public/
}.items():
    os.environ.setdefault(key, value)

from sqlalchemy import create_engine, text  # noqa: E402

# Start-up (secrets, tables, demo data, risk model) runs here, before the first request, also in case the platform
# skips start-up events. With PostgreSQL, instances that start at the same moment take turns (an advisory lock), so
# the secrets are made and the demo data is seeded once. The lock's connection stays inside one open transaction until
# the unlock, so a connection pooler in transaction mode (Neon's default address) keeps both on the same server session.
_boot = create_engine(os.environ["NUTRISENSE_DATABASE_URL"])
_turn = _boot.connect()
_pg = _boot.dialect.name == "postgresql"
if _pg:
    _turn.execute(text("SELECT pg_advisory_lock(7270101)"))
if not (os.environ.get("NUTRISENSE_JWT_SECRET") and os.environ.get("NUTRISENSE_ENCRYPTION_KEY")):
    if not _pg:
        print("WARNING: no NUTRISENSE_JWT_SECRET / NUTRISENSE_ENCRYPTION_KEY and no database: every server instance makes "
              "its own keys, so logins break when another instance answers. Set both in the project's environment "
              "variables (README, 'Put it online').", flush=True)
    for _key, _value in _shared_secrets(_boot).items():
        os.environ.setdefault(_key, _value)

from app.main import app, prepare  # noqa: E402  (Vercel serves `app`)

# Seeding the demo data commits in several steps. If a start is stopped half-way (e.g. by the platform's time limit),
# the next start would see users and skip seeding, leaving children without results. So a completed seed is marked,
# and on PostgreSQL a partial one (users but no mark) is wiped and seeded again. A completed demo is never seeded again;
# demo data added by later versions reaches it once, through seed.upgrade_demo (called by prepare).
_SEED_MARK = "DEMO_SEED_COMPLETE"


def _seed_state(engine) -> str:
    """'done', 'empty' or 'partial'."""
    with engine.begin() as c:
        c.execute(text("CREATE TABLE IF NOT EXISTS nutrisense_demo_secrets (name VARCHAR(64) PRIMARY KEY, value VARCHAR(128) NOT NULL)"))
        if c.execute(text("SELECT 1 FROM nutrisense_demo_secrets WHERE name = :n"), {"n": _SEED_MARK}).first():
            return "done"
        has_users = c.execute(text("SELECT to_regclass('public.users') IS NOT NULL")).scalar() and \
            c.execute(text("SELECT 1 FROM users LIMIT 1")).first() is not None
        return "partial" if has_users else "empty"


try:
    if _pg:
        _state = _seed_state(_boot)
        if _state == "partial":
            from app.database import Base, engine as _app_engine

            print("Demo data was only partly seeded (a start was stopped half-way): seeding it again.", flush=True)
            Base.metadata.drop_all(_app_engine)
    prepare()
    if _pg and _state != "done":
        with _boot.begin() as _c:
            _c.execute(text("INSERT INTO nutrisense_demo_secrets (name, value) VALUES (:n, '1') ON CONFLICT (name) DO NOTHING"),
                       {"n": _SEED_MARK})
finally:
    if _pg:
        _turn.execute(text("SELECT pg_advisory_unlock(7270101)"))
        _turn.commit()
    _turn.close()
    _boot.dispose()
