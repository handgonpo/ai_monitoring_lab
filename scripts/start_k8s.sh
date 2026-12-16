#!/usr/bin/env bash

# 명령어 실행 중 오류가 발생하면 스크립트 종료
set -e

# 1. 기존 Kubernetes 클러스터 시작
minikube start -p ai-monitoring-k8s

# 2. Kubernetes 단축 명령어 정의
k() {
    minikube -p ai-monitoring-k8s kubectl -- \
        --context=ai-monitoring-k8s "$@"
}

# 3. 전체 7개 서비스가 준비될 때까지 확인
for svc in postgres redis backend worker ai prometheus grafana
do
    k -n ai-lab rollout status deployment/$svc --timeout=900s
done

# 4. 기존 포트포워딩과 충돌하는지 확인
for port in 18000 18001 19090 13000
do
    if [ -n "$(ss -H -ltn "sport = :$port")" ]; then
        echo "포트 $port 사용 중. 기존 연결을 확인하세요."
        exit 1
    fi
done

# 5. 포트포워딩 로그를 저장할 폴더 생성
mkdir -p /tmp/ai-k8s-logs

# 6. Django 포트포워딩 백그라운드 실행
nohup minikube -p ai-monitoring-k8s kubectl -- \
    --context=ai-monitoring-k8s \
    -n ai-lab port-forward svc/backend 18000:8000 \
    > /tmp/ai-k8s-logs/backend.log 2>&1 < /dev/null &

# 7. FastAPI 포트포워딩 백그라운드 실행
nohup minikube -p ai-monitoring-k8s kubectl -- \
    --context=ai-monitoring-k8s \
    -n ai-lab port-forward svc/ai 18001:8001 \
    > /tmp/ai-k8s-logs/ai.log 2>&1 < /dev/null &

# 8. Prometheus 포트포워딩 백그라운드 실행
nohup minikube -p ai-monitoring-k8s kubectl -- \
    --context=ai-monitoring-k8s \
    -n ai-lab port-forward svc/prometheus 19090:9090 \
    > /tmp/ai-k8s-logs/prometheus.log 2>&1 < /dev/null &

# 9. Grafana 포트포워딩 백그라운드 실행
nohup minikube -p ai-monitoring-k8s kubectl -- \
    --context=ai-monitoring-k8s \
    -n ai-lab port-forward svc/grafana 13000:3000 \
    > /tmp/ai-k8s-logs/grafana.log 2>&1 < /dev/null &

# 10. 전체 Pod 실행 상태 확인
k -n ai-lab get pods

# 11. 각 서버의 실제 응답 확인
for url in \
    http://localhost:18000/health/ \
    http://localhost:18001/health \
    http://localhost:19090/-/ready \
    http://localhost:13000/api/health
do
    curl -fsS --retry 10 --retry-connrefused \
        --retry-delay 1 --max-time 5 "$url"
    echo
done

# 12. 전체 서비스 연결 완료 메시지 출력
echo "Kubernetes 전체 서비스 및 접속 연결 완료"