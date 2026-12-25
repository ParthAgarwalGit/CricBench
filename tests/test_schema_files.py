"""schemas/*.sql match the databases that scripts/config.yaml names.

db_schemas.json is a saved copy of each database's CREATE TABLE statements, so the test
needs no download. After changing a database in config.yaml, save them again with
"python tests/test_schema_files.py --update" (downloads the databases).
"""

import json
import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAVED = Path(__file__).with_name("db_schemas.json")
DB_KEYS = {"ipl": "cric_db", "odi": "odi_db", "t20i": "t20i_db", "test": "test_db"}


def structure(ddl):
    """{table: (columns, foreign keys)} of the tables a DDL script creates."""
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(ddl)
        names = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        # column: name, type, NOT NULL, default, primary key; foreign key: table, from, to
        return {n: ([c[1:6] for c in conn.execute(f'PRAGMA table_info("{n}")')],
                    sorted((k[2:5] for k in conn.execute(f'PRAGMA foreign_key_list("{n}")')), key=str))
                for n in names}
    finally:
        conn.close()


def update():
    import yaml
    sys.path.insert(0, str(ROOT / "scripts"))
    from run_eval import resolve_db_path

    paths = yaml.safe_load((ROOT / "scripts" / "config.yaml").read_text(encoding="utf-8"))["paths"]
    saved = {}
    for fmt, key in DB_KEYS.items():
        conn = sqlite3.connect(f"file:{resolve_db_path(paths[key])}?mode=ro", uri=True)
        saved[fmt] = {"database": paths[key], "ddl": [r[0] for r in conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]}
        conn.close()
    SAVED.write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8")


class SchemaFiles(unittest.TestCase):
    maxDiff = None

    def test_match_the_databases(self):
        saved = json.loads(SAVED.read_text(encoding="utf-8"))
        for fmt in DB_KEYS:
            with self.subTest(format=fmt):
                file_ddl = (ROOT / "schemas" / f"schema_{fmt}.sql").read_text(encoding="utf-8")
                self.assertEqual(structure(file_ddl), structure(";\n".join(saved[fmt]["ddl"])))

    def test_saved_copy_is_of_the_configured_databases(self):
        config = (ROOT / "scripts" / "config.yaml").read_text(encoding="utf-8")
        for fmt, entry in json.loads(SAVED.read_text(encoding="utf-8")).items():
            with self.subTest(format=fmt):
                self.assertIn(f'{DB_KEYS[fmt]}: "{entry["database"]}"', config)


if __name__ == "__main__":
    if "--update" in sys.argv:
        update()
    else:
        unittest.main()
