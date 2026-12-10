import json
import os
import unittest
from unittest.mock import Mock, patch
from engine import workflow


class FixtureIndex:
    rows = [
        {
            "id": "source:1",
            "ticker": "TEST",
            "year": 2023,
            "quote": "383,285",
            "kind": "fact",
        }
    ]

    def search(self, question, mode):
        return [0]


class ProviderTests(unittest.TestCase):
    def run_response(self, provider, content):
        key = provider.upper()
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 6},
        }
        with patch.dict(
            os.environ,
            {key + "_MODEL": "fixture", key + "_BASE_URL": "http://localhost:8000/v1"},
        ), patch("engine.requests.post", return_value=response) as post:
            result = workflow(FixtureIndex()).invoke(
                {
                    "question": "What was TEST revenue?",
                    "mode": "router",
                    "provider": provider,
                }
            )
            self.assertTrue(post.call_args.args[0].endswith("/v1/chat/completions"))
        return result

    def test_both_backends_and_numeric_guard(self):
        for provider in ("api", "vllm"):
            valid = self.run_response(
                provider,
                json.dumps({"claims": [{"id": "source:1", "quote": "383,285"}]}),
            )
            self.assertEqual(valid["valid"], ["source:1"])
            bad = self.run_response(
                provider,
                json.dumps({"claims": [{"id": "source:1", "quote": "383,286"}]}),
            )
            self.assertFalse(bad["valid"])
            self.assertEqual(bad["usage"]["completion_tokens"], 6)

    def test_invalid_json_is_scored_as_failure(self):
        res = self.run_response("api", "[]")
        self.assertTrue(res["error"])
        self.assertFalse(res["valid"])
