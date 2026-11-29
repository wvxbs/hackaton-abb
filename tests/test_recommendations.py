import unittest

from backend.scenarios import recommend, recommendation_rules


class RecommendationTests(unittest.TestCase):
    def test_unknown_name_uses_evidence(self):
        detail = {"finding": "Low free space", "recommendation": "Review disk capacity",
                  "source": {"file": "plant.docx", "paragraph": 12}}
        result = recommend({"name": "New indicator"}, detail, recommendation_rules())
        self.assertIn("disco", result["action"])
        self.assertEqual(result["fingerprint_guidance"]["source"], detail["source"])

    def test_unknown_evidence_requires_investigation(self):
        result = recommend({"name": "New indicator"}, {}, recommendation_rules())
        self.assertEqual(result["origin"], "Diagnóstico inicial")
