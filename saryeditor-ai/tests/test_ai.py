import json
import unittest
from unittest.mock import patch

from studio import ai


class StoryboardTest(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(ai, "models", return_value=["qwen2.5:0.5b"])
        patcher.start()
        self.addCleanup(patcher.stop)
        self.request = {"model": "qwen2.5:0.5b", "prompt": "Crie uma aranha em 3D caçando um pequeno tenébrio."}

    def response(self):
        return {"message": {"content": json.dumps({
            "title": "A caçada",
            "scenes": [
                {"title": "A espera", "caption": "A aranha observa a presa.", "kind": "motion", "duration": 4},
                {"title": "A aproximação", "caption": "O tenébrio se aproxima.", "kind": "motion", "duration": 4},
            ],
        })}}

    def test_sends_schema_and_validates_project(self):
        with patch.object(ai, "call", return_value=self.response()) as call:
            generated = ai.generate(self.request)
        schema = call.call_args.args[1]["format"]
        self.assertIn("scenes", schema["required"])
        self.assertEqual(len(generated["scenes"]), 2)
        self.assertEqual(generated["scenes"][0]["kind"], "motion")
        self.assertEqual(generated["scenes"][0]["narration"], "A aranha observa a presa.")

    def test_retries_when_ollama_omits_scenes(self):
        with patch.object(ai, "call", side_effect=[{"message": {"content": "{}"}}, self.response()]) as call:
            generated = ai.generate(self.request)
        self.assertEqual(call.call_count, 2)
        self.assertEqual(generated["title"], "A caçada")
        self.assertIn(self.request["prompt"], [item["content"] for item in call.call_args.args[1]["messages"]])

    def test_explains_failure_after_two_invalid_responses(self):
        with patch.object(ai, "call", return_value={"message": {"content": '{"scenes":[]}'}}) as call:
            with self.assertRaisesRegex(ValueError, "O Ollama não gerou um roteiro válido"):
                ai.generate(self.request)
        self.assertEqual(call.call_count, 2)
