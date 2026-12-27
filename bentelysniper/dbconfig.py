"""Database settings: SQLite locally, hosted Postgres (for example Supabase) when DATABASE_URL is set."""
import dj_database_url


def build_database(url, base_dir, serverless=False):
    if not url:
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": base_dir / "db.sqlite3"}
    config = dj_database_url.parse(url, conn_max_age=0 if serverless else 600)
    if "postgresql" in config["ENGINE"]:
        # Supabase's transaction pooler (port 6543) does not support server-side cursors
        # or prepared statements, so both are switched off. This is harmless on other Postgres hosts.
        config["DISABLE_SERVER_SIDE_CURSORS"] = True
        config.setdefault("OPTIONS", {})["prepare_threshold"] = None
    return config
