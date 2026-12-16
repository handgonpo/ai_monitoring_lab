from django.conf import settings
from django.http import HttpResponse
from prometheus_client import CollectorRegistry, Gauge, generate_latest, CONTENT_TYPE_LATEST
from redis import Redis


def pipeline_metrics(request):
    registry = CollectorRegistry()
    depth = Gauge("lab_redis_queue_depth", "Ready messages in default queue", registry=registry)
    try:
        with Redis.from_url(settings.CELERY_BROKER_URL,
                            socket_connect_timeout=2, socket_timeout=2) as client:
            depth.set(client.llen(getattr(settings, "CELERY_TASK_DEFAULT_QUEUE", "celery")))
    except Exception:
        return HttpResponse("Redis queue query failed", status=503)
    return HttpResponse(generate_latest(registry), content_type=CONTENT_TYPE_LATEST)