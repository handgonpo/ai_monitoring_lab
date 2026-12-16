from django.http import HttpResponse

# Prometheus 측정 기능을 사용하기 위한 라이브러리
from prometheus_client import (
    Counter,             # 누적 건수 측정
    Histogram,           # 처리시간 및 분포 측정
    generate_latest,     # 측정 데이터를 Prometheus 형식으로 변환
    CONTENT_TYPE_LATEST  # Prometheus 응답 데이터 형식
)


# ==================================================
# 1. 측정 지표 정의
# ==================================================

# M01. 검사 접수 건수 측정
# route: 요청 주소
# method: HTTP 요청 방식
# status: HTTP 응답 상태 코드
HTTP_COUNT = Counter(
    "lab_http_requests_total",
    "Accepted HTTP requests",
    ["route", "method", "status"]
)


# M02. Worker 작업 완료 건수 측정
# outcome으로 성공(success)과 실패(failure)를 구분
FINISHED = Counter(
    "lab_worker_jobs_finished_total",
    "Saved terminal jobs",
    ["outcome"]
)


# M04, M06. 작업 대기시간 및 전체 작업 완료시간 측정
# stage: 어느 구간에서 측정한 시간인지 구분
# buckets: 처리시간을 분류하는 구간 기준값 (초)
STAGE = Histogram(
    "lab_stage_duration_seconds",
    "Pipeline stage duration",
    ["stage"],
    buckets=(
        .005, .01, .05, .1, .25, .5,
        1, 2, 5, 10, 30, 60, 120, 300, 600
    )
)


# ==================================================
# 2. Django HTTP 요청 및 응답 감시
# ==================================================

class HttpMetricsMiddleware:

    # Django에서 다음 처리 단계의 함수를 전달받음
    def __init__(self, get_response):
        self.get_response = get_response

    # HTTP 요청이 들어올 때마다 실행
    def __call__(self, request):

        # 기존 Django 요청 처리 실행 및 응답 받기
        response = self.get_response(request)

        # AI 검사 요청이 정상적으로 접수되었는지 확인
        if (
            request.path_info == "/api/jobs/"
            and request.method == "POST"
            and response.status_code == 202
        ):

            # 검사 접수 건수를 1 증가시킴
            HTTP_COUNT.labels(
                "/api/jobs/", "POST", "202"
            ).inc()

        # 기존 응답을 그대로 반환
        return response


# ==================================================
# 3. Prometheus에 측정 데이터 제공
# ==================================================

def metrics_view(request):

    # 검사 요청이 아직 없어도 초기값 0을 조회할 수 있도록
    # 해당 지표의 구분값을 초기화
    HTTP_COUNT.labels("/api/jobs/", "POST", "202")

    # 현재 측정 데이터를 Prometheus가 읽을 수 있는
    # 형식으로 변환하여 HTTP 응답으로 반환
    return HttpResponse(
        generate_latest(),
        content_type=CONTENT_TYPE_LATEST
    )