"""The scoring scripts stop on a SQLite version that gives different scores."""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import db_exec  # noqa: E402


class RequireSqlite(unittest.TestCase):
    def check(self, version):
        with mock.patch.object(db_exec.sqlite3, "sqlite_version_info", version):
            db_exec.require_sqlite()

    def test_old_versions_stop(self):
        for version in ((3, 46, 1), (3, 51, 2), (3, 51, 3)):
            with self.subTest(version=version), self.assertRaises(SystemExit):
                self.check(version)

    def test_new_versions_pass(self):
        for version in ((3, 53, 0), (3, 55, 0)):
            with self.subTest(version=version):
                self.check(version)


if __name__ == "__main__":
    unittest.main()
