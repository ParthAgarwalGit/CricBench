"""Tests for run_eval.py --only and the optional codex service tier."""

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import codex_client  # noqa: E402
from run_eval import select_instances  # noqa: E402

INSTANCES = [
    {"base_question_id": 4, "language": "english", "variant_num": None},
    {"base_question_id": 4, "language": "hindi", "variant_num": 1},
    {"base_question_id": 4, "language": "hindi", "variant_num": 2},
    {"base_question_id": 36, "language": "punjabi", "variant_num": None},
]


class Only(unittest.TestCase):
    def test_selects_named_instances(self):
        self.assertEqual(select_instances(INSTANCES, "4:english, 36:Punjabi"),
                         [INSTANCES[0], INSTANCES[3]])

    def test_language_without_variant_takes_every_variant(self):
        self.assertEqual(select_instances(INSTANCES, "4:hindi"), INSTANCES[1:3])
        self.assertEqual(select_instances(INSTANCES, "4:hindi:2"), [INSTANCES[2]])

    def test_unknown_or_malformed_name_fails(self):
        with self.assertRaises(ValueError):
            select_instances(INSTANCES, "5:english")
        with self.assertRaises(ValueError):
            select_instances(INSTANCES, "english")


class ServiceTier(unittest.TestCase):
    def sent_payload(self, **kwargs):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"output_text": "SELECT 1"}'
        with mock.patch.dict("os.environ", {"OPENAI_API_KEY": "test"}), \
                mock.patch("urllib.request.urlopen", return_value=response) as urlopen:
            codex_client._request_responses("q", "s", "m", 5, **kwargs)
        return json.loads(urlopen.call_args[0][0].data)

    def test_left_out_by_default(self):
        self.assertNotIn("service_tier", self.sent_payload())

    def test_sent_when_set(self):
        payload = self.sent_payload(service_tier="flex", reasoning_effort="high", max_output_tokens=64000)
        self.assertEqual(payload["service_tier"], "flex")
        self.assertEqual(payload["reasoning"], {"effort": "high"})
        self.assertNotIn("temperature", payload)


if __name__ == "__main__":
    unittest.main()
