import json
import unittest
from unittest.mock import patch

from studio import ai, scene_agent, video3d


FISH = {"id": "f"*32, "title": "Peixe-palhaço animado", "tags": ["peixe", "Clownfish"], "kind": "model",
        "provider": "quaternius", "identifier": "quaternius-clownfish", "variant": {"size": 1500}}
PART = {"shape": "sphere", "position": [0, 0, .5], "scale": [1.2, .4, .5],
        "rotation": [0, 0, 0], "color": "#DD9922"}
ACTOR = {"name": "Submarino", "asset": "", "position": [0, 0, .8], "size": 2, "motion": "swim", "parts": [PART]}
PLAN = {"title": "Recife", "environment": "underwater", "camera": "orbit",
        "narration": "Um passeio no recife.", "voice": "pt", "actors": [ACTOR]}


class SceneAgentTest(unittest.TestCase):
    def test_can_plan_from_existing_catalog_without_ollama(self):
        with patch.object(ai, "models", side_effect=RuntimeError("Ollama desligado")):
            result = scene_agent.create("Um peixe-palhaço nadando no recife", [FISH], "")
        self.assertEqual(result["actors"][0]["resource"], FISH["id"])
        self.assertEqual(result["actors"][0]["motion"], "swim")

    def test_agent_can_fill_missing_asset_with_procedural_geometry(self):
        response = {"message": {"content": json.dumps(PLAN)}}
        with patch.object(ai, "models", return_value=["local"]), patch.object(ai, "call", return_value=response):
            result = scene_agent.create("Um submarino amarelo no recife", [FISH], "local")
        self.assertFalse(result["actors"][0]["resource"])
        self.assertEqual(result["actors"][0]["parts"], [PART])

    def test_out_of_scope_asset_and_unapproved_shape_are_rejected(self):
        plan = {**PLAN, "actors": [{**ACTOR, "asset": "/etc/passwd"}]}
        with self.assertRaises(ValueError):
            scene_agent.validate(plan, {"a1": FISH})
        plan["actors"] = [{**ACTOR, "parts": [{**PART, "shape": "python"}]}]
        with self.assertRaises(ValueError):
            scene_agent.validate(plan, {"a1": FISH})

    def test_common_words_do_not_add_unrelated_models_to_a_city(self):
        stairs = {**FISH, "title": "Escadaria de pedra", "tags": ["arena", "escadas"],
                  "identifier": "kenney-stairs"}
        with patch.object(ai, "models", return_value=[]):
            scene = scene_agent.create("Cenário de cidade visto em órbita", [stairs], "")
        self.assertEqual(scene["actors"], [])

    def test_city_scenery_uses_pinned_catalog_items(self):
        records = [{"provider": "kenney", "identifier": "kenney-pavement-fountain", "title": "Fonte", "id": "a"*32}]
        self.assertEqual(video3d.stage_decor("city", records)[0]["resource"], "a"*32)
        self.assertEqual(video3d.stage_decor("underwater", records), [])
