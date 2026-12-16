import logging
from celery import shared_task
from django.utils import timezone
from .models import InferenceJob
from .services import predict
from .metrics import FINISHED, STAGE

log = logging.getLogger(__name__)

# [추가] 작업 완료 건수 및 전체 완료시간 측정 함수
def record_finished(job, outcome):
    FINISHED.labels(outcome).inc()

    # M06. 전체 작업 완료시간 측정
    elapsed = (timezone.now() - job.created_at).total_seconds()
    STAGE.labels("end_to_end").observe(max(0.0, elapsed))


@shared_task(name="jobs.run_inference")
def run_inference(job_id):
    
    # 조건부 UPDATE로 중복 메시지의 중복 실행을 막는다.
    if not InferenceJob.objects.filter(pk=job_id, status="PENDING").update(status="RUNNING", started_at=timezone.now()):

        return
 
    job = InferenceJob.objects.get(pk=job_id)

    # [추가] M04. 작업 대기시간 측정
    wait_seconds = (job.started_at - job.created_at).total_seconds()
    STAGE.labels("queue_wait").observe(max(0.0, wait_seconds))

    log.info("job_start job_id=%s", job_id)
    try:
        result = predict(job)
        InferenceJob.objects.filter(pk=job_id).update(status="SUCCESS", label=result["label"], confidence=result["confidence"], inference_ms=result["inference_ms"], ai_total_ms=result["ai_total_ms"], finished_at=timezone.now())
    except Exception as exc:
        InferenceJob.objects.filter(pk=job_id).update(status="FAILURE", error=str(exc)[:500], finished_at=timezone.now())

        # [추가] M02, M06. 실패 건수 및 전체 완료시간
        record_finished(job, "failure")

        log.exception("job_failure job_id=%s", job_id)

        raise  # Celery 로그에서도 FAILURE로 보임 (자동 재시도 없음)

    # [추가] M02, M06. 성공 건수 및 전체 완료시간
    record_finished(job, "success")

    log.info("job_success job_id=%s", job_id)


