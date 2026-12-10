"""Database migration integration tests."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from backend.app.db.session import make_engine


class DatabaseMigrationTests(unittest.TestCase):
    def test_initial_migration_creates_expected_schema_and_downgrades(self) -> None:
        repository_root = Path(__file__).resolve().parents[2]
        alembic_config = Config(str(repository_root / "alembic.ini"))
        expected_tables = {
            "api_keys",
            "applications",
            "audit_logs",
            "batch_jobs",
            "login_throttles",
            "model_versions",
            "predictions",
            "rate_limit_counters",
            "refresh_sessions",
            "settings",
            "users",
        }

        with tempfile.TemporaryDirectory() as directory:
            database_url = f"sqlite:///{(Path(directory) / 'migration.db').as_posix()}"
            with patch.dict(os.environ, {"DATABASE_URL": database_url}):
                command.upgrade(alembic_config, "head")
                command.check(alembic_config)

                engine = make_engine(database_url)
                try:
                    inspector = inspect(engine)
                    tables = set(inspector.get_table_names())
                    self.assertSetEqual(expected_tables, tables - {"alembic_version"})
                    with engine.connect() as connection:
                        self.assertEqual(
                            1,
                            connection.exec_driver_sql("PRAGMA foreign_keys").scalar(),
                        )
                    application_columns = {
                        column["name"]
                        for column in inspector.get_columns("applications")
                    }
                    self.assertSetEqual(
                        {"id", "applicant_hash", "submitted_by_user_id", "created_at"},
                        application_columns,
                    )
                    user_columns = {
                        column["name"] for column in inspector.get_columns("users")
                    }
                    self.assertIn("must_change_password", user_columns)
                    prediction_columns = {
                        column["name"]
                        for column in inspector.get_columns("predictions")
                    }
                    self.assertTrue({"batch_job_id", "source"} <= prediction_columns)
                    prediction_checks = {
                        constraint["name"]
                        for constraint in inspector.get_check_constraints("predictions")
                    }
                    self.assertIn("ck_predictions_source", prediction_checks)
                    self.assertIn(
                        "ck_predictions_source_batch_link",
                        prediction_checks,
                    )
                    prediction_foreign_keys = {
                        constraint["name"]
                        for constraint in inspector.get_foreign_keys("predictions")
                    }
                    self.assertIn("fk_predictions_batch_job", prediction_foreign_keys)
                finally:
                    engine.dispose()

                command.downgrade(alembic_config, "base")

                engine = make_engine(database_url)
                try:
                    self.assertSetEqual(
                        {"alembic_version"},
                        set(inspect(engine).get_table_names()),
                    )
                finally:
                    engine.dispose()


if __name__ == "__main__":
    unittest.main()
