"""Celery Worker → FastAPI HTTP 요청. 모델은 여기서 로드하지 않는다."""
import requests
from django.conf import settings


def predict(job):
    response = requests.post(f"{settings.AI_SERVICE_URL}/predict", json={
        "job_id": str(job.id), "sample": job.sample, "delay_ms": job.delay_ms,
        "force_error": job.force_error,
    }, timeout=(3, settings.AI_TIMEOUT_SECONDS))
    response.raise_for_status()
    return response.json()
