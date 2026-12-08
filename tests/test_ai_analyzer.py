import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ats_optimizer import AIConfigurationError, GeminiSkillAnalyzer
from ats_optimizer.ai_analyzer import MODEL_NAME
from ats_optimizer.analyzer import score_status


class GeminiSkillAnalyzerTests(unittest.TestCase):
    def _analyzer(self, payload):
        generate_content = Mock(return_value=SimpleNamespace(text=json.dumps(payload)))
        client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
        return GeminiSkillAnalyzer(client=client), generate_content

    def test_one_call_preserves_names_matches_aliases_and_calculates_score(self):
        analyzer, generate_content = self._analyzer({
            "skills": [
                {
                    "name": "AWS",
                    "category": "cloud_computing",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["AWS"],
                    "resume_evidence": ["Amazon Web Services"],
                },
                {
                    "name": "K8s",
                    "category": "development_tools",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["K8s"],
                    "resume_evidence": ["Kubernetes"],
                },
                {
                    "name": "Java",
                    "category": "programming_languages",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["Java"],
                    "resume_evidence": ["JavaScript"],
                },
                {
                    "name": "React",
                    "category": "frameworks",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["React"],
                    "resume_evidence": ["Angular"],
                },
            ]
        })

        result = analyzer.analyze(
            "Amazon Web Services, Kubernetes, JavaScript, and Angular",
            "Experience with AWS, K8s, Java, and React",
        )

        self.assertEqual(generate_content.call_count, 1)
        self.assertEqual(generate_content.call_args.kwargs["model"], MODEL_NAME)
        self.assertEqual(
            [skill.name for skill in result.skills], ["AWS", "K8s", "Java", "React"]
        )
        # The model decides semantic equivalence; the server independently guarantees
        # every accepted evidence span is verbatim and uses it for the match flag.
        self.assertEqual(result.score, 50)
        self.assertEqual(result.status, "Good")
        self.assertFalse(result.skills[2].is_available_in_resume)
        self.assertFalse(result.skills[3].is_available_in_resume)
        self.assertEqual(
            result.to_dict()["skill_extraction_method"],
            "llm_with_context_aliases_and_evidence_validation",
        )

    def test_rejects_fabricated_duplicate_resume_only_and_negative_evidence(self):
        analyzer, _ = self._analyzer({
            "skills": [
                {
                    "name": "Docker",
                    "category": "development_tools",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["Docker"],
                    "resume_evidence": ["Docker"],
                },
                {
                    "name": "docker",
                    "category": "development_tools",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["Docker"],
                    "resume_evidence": ["Docker"],
                },
                {
                    "name": "Python",
                    "category": "programming_languages",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["Python"],
                    "resume_evidence": ["Python"],
                },
                {
                    "name": "React",
                    "category": "frameworks",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["React"],
                    "resume_evidence": ["React"],
                },
            ]
        })

        result = analyzer.analyze(
            "No experience with Docker. React is present only in this fabricated model output.",
            "Docker is required",
        )

        self.assertEqual(len(result.skills), 1)
        self.assertEqual(result.skills[0].name, "Docker")
        self.assertFalse(result.skills[0].is_available_in_resume)
        self.assertEqual(result.skills[0].resume_evidence, ())
        self.assertEqual(result.score, 0)
        self.assertEqual(result.status, "Below Average")

    def test_empty_skill_list_is_not_applicable(self):
        analyzer, _ = self._analyzer({"skills": []})
        result = analyzer.analyze("Resume", "General role")
        self.assertEqual(result.score, 0)
        self.assertEqual(result.status, "Below Average")
        self.assertEqual(result.total_required_skills, 0)

    def test_equivalent_catalogue_names_are_deduplicated(self):
        analyzer, _ = self._analyzer({
            "skills": [
                {
                    "name": "AWS",
                    "category": "cloud_computing",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["AWS"],
                    "resume_evidence": ["AWS"],
                },
                {
                    "name": "Amazon Web Services",
                    "category": "cloud_computing",
                    "is_available_in_resume": True,
                    "job_description_evidence": ["Amazon Web Services"],
                    "resume_evidence": ["AWS"],
                },
            ]
        })
        result = analyzer.analyze(
            "AWS platform experience",
            "AWS (Amazon Web Services) experience",
        )
        self.assertEqual([skill.name for skill in result.skills], ["AWS"])

    def test_status_thresholds(self):
        self.assertEqual(score_status(81), "Best")
        self.assertEqual(score_status(61), "Excellent")
        self.assertEqual(score_status(41), "Good")
        self.assertEqual(score_status(21), "Average")
        self.assertEqual(score_status(20), "Below Average")

    def test_missing_api_key_is_an_explicit_configuration_error(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(AIConfigurationError):
                GeminiSkillAnalyzer().analyze("Resume", "Job")


if __name__ == "__main__":
    unittest.main()
