from unittest.mock import patch
from django.test import TestCase
from rest_framework.test import APIClient
from .models import InferenceJob
from .tasks import run_inference

class JobTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    @patch("jobs.views.run_inference.apply_async")
    def test_create_and_retrieve(self, publish):
        res = self.client.post("/api/jobs/", {"sample":"rocket"}, format="json")
        self.assertEqual(res.status_code, 202)
        job_id = res.data["id"]
        publish.assert_called_once_with(args=[job_id], task_id=job_id)
        self.assertEqual(self.client.get(f"/api/jobs/{job_id}/").data["status"], "PENDING")

    def test_invalid_input(self):
        res = self.client.post("/api/jobs/", {"sample":"../secret", "delay_ms":6000}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(InferenceJob.objects.exists())

    @patch("jobs.views.run_inference.apply_async", side_effect=RuntimeError("broker offline"))
    def test_broker_error(self, _):
        res = self.client.post("/api/jobs/", {}, format="json")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(InferenceJob.objects.get().status, "FAILURE")

    @patch("jobs.tasks.predict", return_value={"label":"rocket", "confidence":0.9, "inference_ms":5.0,"ai_total_ms":5.1})
    def test_worker_success_and_duplicate(self, predict):
        job = InferenceJob.objects.create(sample="rocket")
        run_inference.run(str(job.id))
        run_inference.run(str(job.id))
        job.refresh_from_db()
        self.assertEqual(job.status, "SUCCESS")
        self.assertEqual(job.label, "rocket")
        predict.assert_called_once()

    @patch("jobs.tasks.predict", side_effect=RuntimeError("AI offline"))
    def test_worker_error(self, _):
        job = InferenceJob.objects.create(sample="rocket")
        with self.assertRaises(RuntimeError):
            run_inference.run(str(job.id))
        job.refresh_from_db()
        self.assertEqual(job.status, "FAILURE")
        self.assertIsNone(job.confidence)
