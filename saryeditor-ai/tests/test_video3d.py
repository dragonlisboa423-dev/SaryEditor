import unittest

from studio.video3d import plan


class VideoPlanTest(unittest.TestCase):
    def test_creates_a_bounded_plan_for_the_requested_animation(self):
        result = plan("Crie uma aranha subindo em uma árvore e um passarinho olhando ela")
        self.assertTrue(result["bird"])
        self.assertEqual(result["fps"] * result["seconds"], 60)
        self.assertEqual(result, plan("Crie uma aranha subindo em uma árvore e um passarinho olhando ela"))

    def test_allows_the_observer_to_be_omitted(self):
        result = plan("Uma aranha escalando o tronco por 7 segundos")
        self.assertFalse(result["bird"])
        self.assertEqual(result["seconds"], 7)

    def test_rejects_an_unsupported_scene_instead_of_substituting_storyboard_cards(self):
        with self.assertRaisesRegex(ValueError, "ainda não têm um motor"):
            plan("Gere um gato correndo na praia")
        with self.assertRaisesRegex(ValueError, "4 a 8 segundos"):
            plan("Uma aranha subindo em uma árvore por 15 segundos")
