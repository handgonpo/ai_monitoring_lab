import os
from celery import Celery
from celery.signals import worker_ready
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
app = Celery("config")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
app.autodiscover_tasks()

# [추가] Worker가 실행 준비를 완료하면 호출되는 함수
@worker_ready.connect
def expose_worker_metrics(**kwargs):

    # 다중 프로세스 측정 환경이 설정되어 있는지 확인
    # 설정되어 있지 않으면 측정 서버를 실행하지 않음
    if not os.getenv("PROMETHEUS_MULTIPROC_DIR"):
        return

    # Prometheus 측정 데이터 수집 및 제공 기능 가져오기
    from prometheus_client import (
        CollectorRegistry,
        multiprocess,
        start_http_server
    )

    # metrics.py에서 정의한 측정 기능 가져오기
    from jobs.metrics import FINISHED, STAGE

    # M02. 성공·실패 건수 초기화
    for outcome in ("success", "failure"):
        FINISHED.labels(outcome)

    # M04, M06. 대기시간·전체 완료시간 지표 초기화
    for stage in ("queue_wait", "end_to_end"):
        STAGE.labels(stage)

    # 측정 데이터를 모아서 제공할 수집 관리 객체 생성
    registry = CollectorRegistry()

    # 여러 Worker 프로세스의 측정값을 합쳐서 수집
    multiprocess.MultiProcessCollector(registry)

    # Prometheus가 접속할 수 있는 HTTP 서버 실행
    # Docker 내부에서 9101 포트 사용
    start_http_server(
        9101,
        addr="0.0.0.0",
        registry=registry
    )