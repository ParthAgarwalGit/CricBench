"""Only SQL that returns a result set counts as executed."""

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from db_exec import execute_sql  # noqa: E402


class ExecuteSql(unittest.TestCase):
    def test_result_set(self):
        with tempfile.TemporaryDirectory() as folder:
            db = str(Path(folder) / "t.db")
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE t (x)")
            conn.close()
            self.assertEqual(execute_sql(db, "SELECT 1"), [(1,)])
            self.assertEqual(execute_sql(db, "SELECT x FROM t"), [])  # no rows is still a result
            for sql in ("", ";", "-- the schema cannot answer this", "SELECT y FROM t"):
                with self.subTest(sql=sql):
                    self.assertIsNone(execute_sql(db, sql))


if __name__ == "__main__":
    unittest.main()
