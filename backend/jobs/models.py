import uuid
from django.db import models

class InferenceJob(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING"
        RUNNING = "RUNNING"
        SUCCESS = "SUCCESS"
        FAILURE = "FAILURE"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sample = models.CharField(max_length=20)
    delay_ms = models.PositiveIntegerField(default=0)
    force_error = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    label = models.CharField(max_length=255, blank=True)
    confidence = models.FloatField(null=True)
    inference_ms = models.FloatField(null=True)
    ai_total_ms = models.FloatField(null=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)

    class Meta:
        ordering = ["-created_at"]
