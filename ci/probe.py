"""FastAPI 단독 검사. WSL에서 python3 ci/probe.py 28001 로 실행한다."""
import http.client
import json
import math
import signal
import sys
import time

# 모델 다운로드와 첫 실행을 기다리는 시간, 실제 추론을 기다리는 시간(초)
READY_SECONDS = 120
PREDICT_SECONDS = 60


def request_json(port, path, timeout, payload=None):
    """요청 본문이 없으면 GET, 있으면 JSON으로 변환하여 POST한다."""
    # 내 PC에서 실행하거나 SSH로 연결한 로컬 포트만 사용한다.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        if payload is None:
            conn.request("GET", path)
        else:
            body = json.dumps(payload).encode("utf-8")
            conn.request("POST", path, body, {"Content-Type": "application/json"})

        # 다른 주소로 이동하거나 오류를 반환한 경우에도 성공으로 처리하지 않는다.
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"{path} HTTP {response.status} (기대값 200)")
        data = json.load(response)
        if not isinstance(data, dict) or data.get("error") or data.get("detail"):
            raise ValueError(f"{path} 정상 JSON 객체가 필요합니다.")
        return data
    finally:
        # 오류가 발생해도 연결을 닫아 다음 검사에 영향을 주지 않는다.
        conn.close()


def text_field(data, key):
    """모델 이름과 분류 결과가 빠졌거나 빈 문자열이면 실패한다."""
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} 필드가 없거나 올바른 문자열이 아닙니다.")
    return value


def number_field(data, key):
    """문자열, 참/거짓, 무한대, NaN 등은 측정값으로 인정하지 않는다."""
    value = data.get(key)
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{key} 필드에 유효한 숫자가 필요합니다.")
    return value


def wait_for_health(port):
    # ai/main.py는 모델을 로드하고 첫 추론을 마친 후 요청을 받는다.
    print(f"[1/2] GET /health 준비 대기 (최대 {READY_SECONDS}초)", flush=True)
    while True:
        try:
            data = request_json(port, "/health", timeout=3)
            if data.get("status") != "ok":
                raise ValueError("status가 ok가 아닙니다.")
            model = text_field(data, "model")
            print(f"[통과] /health HTTP 200, model={model}", flush=True)
            return model
        except (OSError, http.client.HTTPException, ValueError) as exc:
            # 서버가 아직 시작 중일 수 있으므로 준비 시간 안에서만 재시도한다.
            print(f"[대기] {exc} (2초 후 재시도)", flush=True)
            time.sleep(2)


def check_prediction(port, model):
    # ai/main.py의 PredictRequest 형식. job_id는 선택 사항이다.
    # 서버의 ai/inference.py가 samples/rocket.jpg를 열어 실제 모델에 넣는다.
    payload = {"sample": "rocket", "delay_ms": 0, "force_error": False}
    print("[2/2] POST /predict (rocket)", flush=True)
    data = request_json(port, "/predict", PREDICT_SECONDS, payload)

    # 기존 scripts/smoke_test.py의 분류 결과 검사에 모델 일치 여부를 추가한다.
    label = text_field(data, "label")
    if text_field(data, "model") != model:
        raise ValueError("/health와 /predict의 모델 이름이 다릅니다.")
    confidence = number_field(data, "confidence")
    inference = number_field(data, "inference_ms")
    total = number_field(data, "ai_total_ms")
    if not 0 <= confidence <= 1:
        raise ValueError("confidence는 0~1 범위여야 합니다.")
    if inference <= 0 or total < inference:
        raise ValueError("0 < inference_ms <= ai_total_ms 조건을 확인하세요.")

    print(f"[통과] /predict HTTP 200, label={label}, confidence={confidence:.4f}")
    print(f"추론 시간 {inference} ms, AI 전체 처리 시간 {total} ms")


def time_limit(signum, frame):
    # Linux의 알람으로 응답이 멈춘 경우에도 단계별 최대 시간을 지킨다.
    raise RuntimeError("제한 시간을 초과했습니다.")


def main():
    stage = "포트 확인"
    try:
        # 명령어에서 파일명 다음에 입력한 숫자가 서버의 포트 번호이다.
        if len(sys.argv) != 2 or not sys.argv[1].isdecimal():
            raise ValueError("사용법: python3 ci/probe.py 28001")
        port = int(sys.argv[1])
        if not 1 <= port <= 65535:
            raise ValueError("포트는 1~65535 사이의 정수여야 합니다.")

        # WSL, Ubuntu EC2, GitHub Actions의 Linux 실행 환경을 기준으로 한다.
        if not hasattr(signal, "SIGALRM"):
            raise RuntimeError("WSL 또는 Linux 터미널에서 실행하세요.")
        signal.signal(signal.SIGALRM, time_limit)
        stage = "GET /health"
        signal.alarm(READY_SECONDS)
        model = wait_for_health(port)

        # 준비가 끝나면 타이머를 새로 설정하고 추론은 한 번만 요청한다.
        stage = "POST /predict"
        signal.alarm(PREDICT_SECONDS)
        check_prediction(port, model)
        return 0
    except (OSError, http.client.HTTPException, ValueError, RuntimeError, OverflowError) as exc:
        print(f"[실패] {stage} - {exc}", file=sys.stderr)
        return 1
    finally:
        if hasattr(signal, "alarm"):
            signal.alarm(0)


if __name__ == "__main__":
    # GitHub Actions가 종료 코드 0은 성공, 1은 실패로 판단한다.
    sys.exit(main())
