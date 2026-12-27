from pathlib import Path

from django.test import SimpleTestCase

from .dbconfig import build_database


class DatabaseConfigTests(SimpleTestCase):
    def test_sqlite_when_no_url(self):
        cfg = build_database("", Path("/tmp/project"))
        self.assertEqual((cfg["ENGINE"], str(cfg["NAME"])), ("django.db.backends.sqlite3", "/tmp/project/db.sqlite3"))

    def test_supabase_transaction_pooler_url(self):
        url = "postgresql://postgres.abcdefgh:p%40ss%2Fw0rd@aws-0-eu-west-1.pooler.supabase.com:6543/postgres?sslmode=require"
        cfg = build_database(url, Path("/tmp/project"), serverless=True)
        self.assertEqual(cfg["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual((cfg["HOST"], cfg["PORT"], cfg["NAME"], cfg["USER"]), ("aws-0-eu-west-1.pooler.supabase.com", 6543, "postgres", "postgres.abcdefgh"))
        self.assertEqual(cfg["PASSWORD"], "p@ss/w0rd")  # special characters survive URL encoding
        self.assertTrue(cfg["DISABLE_SERVER_SIDE_CURSORS"])
        self.assertIsNone(cfg["OPTIONS"]["prepare_threshold"])
        self.assertEqual(cfg["OPTIONS"]["sslmode"], "require")
        self.assertEqual(cfg["CONN_MAX_AGE"], 0)

    def test_long_lived_connections_when_not_serverless(self):
        cfg = build_database("postgresql://u:p@host:5432/db", Path("/tmp"), serverless=False)
        self.assertEqual(cfg["CONN_MAX_AGE"], 600)
