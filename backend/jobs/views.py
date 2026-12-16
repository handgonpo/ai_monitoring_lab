import logging
from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from redis import Redis
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from .models import InferenceJob
from .serializers import JobCreateSerializer, JobSerializer
from .tasks import run_inference

log = logging.getLogger(__name__)

def home(request):
    return render(request, "index.html")

def health(request):
    checks = {}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        checks["postgres"] = "ok"
    except Exception:
        checks["postgres"] = "error"
    try:
        with Redis.from_url(settings.CELERY_BROKER_URL, socket_connect_timeout=2, socket_timeout=2) as client:
            checks["redis"] = "ok" if client.ping() else "error"
    except Exception:
        checks["redis"] = "error"
    ok = all(value == "ok" for value in checks.values())
    return JsonResponse({"status": "ok" if ok else "error", **checks}, status=200 if ok else 503)

class JobViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = InferenceJob.objects.all()
    serializer_class = JobSerializer
    lookup_value_regex = r"[0-9a-fA-F-]{36}"

    def list(self, request, *args, **kwargs):
        return Response(JobSerializer(self.get_queryset()[:20], many=True).data)

    def create(self, request, *args, **kwargs):
        serializer = JobCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        # autocommit: DB INSERT가 완료된 뒤 메시지를 발행한다.
        job = InferenceJob.objects.create(**serializer.validated_data)
        try:
            run_inference.apply_async(args=[str(job.id)], task_id=str(job.id))
        except Exception:
            log.exception("enqueue_failure job_id=%s", job.id)
            InferenceJob.objects.filter(pk=job.id, status="PENDING").update(status="FAILURE", error="Redis queue publish failed", finished_at=timezone.now())
            job.refresh_from_db()
            return Response(JobSerializer(job).data, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        log.info("job_enqueued job_id=%s", job.id)
        return Response(JobSerializer(job).data, status=status.HTTP_202_ACCEPTED)
