import unittest
from unittest.mock import Mock, patch

import app as flask_app
from ats_optimizer import AIAnalysisError, AnalysisResult


class ExtractSkillsEndpointTests(unittest.TestCase):
    def setUp(self):
        self.client = flask_app.app.test_client()

    def test_quick_is_default_and_never_calls_ai(self):
        with patch.object(flask_app.ai_optimizer, "analyze") as ai_analyze:
            response = self.client.post("/extract_skills", json={
                "resume": "Python",
                "job_description": "Python",
            })
        self.assertEqual(response.status_code, 200)
        ai_analyze.assert_not_called()
        self.assertEqual(
            response.get_json()["skill_extraction_method"],
            "curated_catalogue_with_context_and_aliases",
        )

    def test_ai_mode_uses_ai_analyzer(self):
        result = AnalysisResult(0, "Not Applicable", ())
        with patch.object(flask_app.ai_optimizer, "analyze", return_value=result) as analyze:
            response = self.client.post("/extract_skills", json={
                "resume": "Resume",
                "job_description": "Job description",
                "scan_mode": "ai",
            })
        self.assertEqual(response.status_code, 200)
        analyze.assert_called_once_with(resume="Resume", job_description="Job description")

    def test_invalid_mode_is_rejected(self):
        response = self.client.post("/extract_skills", json={
            "resume": "Resume",
            "job_description": "Job description",
            "scan_mode": "turbo",
        })
        self.assertEqual(response.status_code, 400)

    def test_ai_failure_does_not_fall_back(self):
        with patch.object(
            flask_app.ai_optimizer, "analyze", side_effect=AIAnalysisError("failed")
        ), patch.object(flask_app.optimizer, "analyze") as quick_analyze:
            response = self.client.post("/extract_skills", json={
                "resume": "Resume",
                "job_description": "Job description",
                "scan_mode": "ai",
            })
        self.assertEqual(response.status_code, 502)
        quick_analyze.assert_not_called()


if __name__ == "__main__":
    unittest.main()
