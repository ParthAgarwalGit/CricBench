"""Database paths in config.yaml resolve to the right Hugging Face file and revision."""

import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import yaml

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

from run_eval import resolve_db_path  # noqa: E402


def requested(path):
    """The arguments resolve_db_path passes to hf_hub_download."""
    hub = types.SimpleNamespace(hf_hub_download=mock.Mock(return_value=__file__))
    with mock.patch.dict(sys.modules, huggingface_hub=hub):
        resolve_db_path(path)
    return hub.hf_hub_download.call_args.kwargs


class DatabasePath(unittest.TestCase):
    def test_without_revision(self):
        self.assertEqual(requested("hf://owner/data/ipl.db"),
                         {"repo_id": "owner/data", "filename": "ipl.db", "repo_type": "dataset", "revision": None})

    def test_with_revision(self):
        self.assertEqual(requested("hf://owner/data@abc123/t20_I.db"),
                         {"repo_id": "owner/data", "filename": "t20_I.db", "repo_type": "dataset", "revision": "abc123"})

    def test_databases_are_pinned(self):
        paths = yaml.safe_load((SCRIPTS / "config.yaml").read_text(encoding="utf-8"))["paths"]
        for key in ("cric_db", "odi_db", "t20i_db", "test_db"):
            with self.subTest(database=key):
                self.assertRegex(requested(paths[key])["revision"] or "", r"^[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
