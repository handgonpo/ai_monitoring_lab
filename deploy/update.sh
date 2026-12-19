#!/usr/bin/env bash

# 명령어 실행 중 오류가 발생하면 중단
set -euo pipefail

# 전달받은 이미지 태그
TAG="${1:?배포할 TAG를 입력하세요}"

# 이미지 태그 형식 확인
[[ "$TAG" =~ ^[0-9a-f]{40}-[0-9]+-[0-9]+$ ]]

# EC2 배포 폴더로 이동
cd "$HOME/vision14"

# 동시에 여러 배포가 실행되지 않도록 잠금 설정
exec 9>update.lock
flock -n 9 || {
    echo "다른 배포가 진행 중입니다."
    exit 1
}

# 전달받은 배포 버전 폴더로 이동
cd "$TAG"

# 배포 버전과 필수 파일 확인
test "$(cat tag.txt)" = "$TAG"
test -s ai.env
test -s probe.py

# 새로운 Docker 이미지 등록
sudo -n docker load -i image.tar.gz

# 이미지가 정상적으로 등록되었는지 확인
sudo -n docker image inspect "ai-lab-ai:$TAG" >/dev/null

# 현재 실행 중인 FastAPI 컨테이너 확인
OLD_ID=$(sudo -n docker inspect -f '{{.Id}}' vision14-ai)

# 이전 배포의 백업 컨테이너가 있다면 정리
# 실행 중인 백업은 강제로 삭제하지 않음
if sudo -n docker inspect vision14-previous >/dev/null 2>&1; then
    sudo -n docker rm vision14-previous
fi

# 현재 컨테이너를 백업 이름으로 변경
sudo -n docker rename "$OLD_ID" vision14-previous

# 기존 컨테이너 중지, 신규 컨테이너 실행, 추론 테스트
if sudo -n docker stop "$OLD_ID" &&
   sudo -n docker run -d \
       --name vision14-ai \
       --restart unless-stopped \
       --env-file ai.env \
       -v vision14-cache:/tmp/huggingface \
       --log-opt max-size=5m \
       --log-opt max-file=2 \
       -p 127.0.0.1:8001:8001 \
       "ai-lab-ai:$TAG" &&
   python3 probe.py 8001
then
    # 성공한 배포 버전 기록
    echo "$TAG" > "$HOME/vision14/current"

    # 등록이 완료된 압축 파일 정리
    rm image.tar.gz

    echo "배포 성공: $TAG"

else
    # 신규 배포 실패 시 FastAPI 로그 확인
    echo "배포 실패: 이전 컨테이너 복구"

    sudo -n docker logs --tail 30 vision14-ai || true

    # 실패한 신규 컨테이너 제거
    sudo -n docker rm -f vision14-ai || true

    # 기존 컨테이너 복구
    sudo -n docker rename "$OLD_ID" vision14-ai
    sudo -n docker start "$OLD_ID"

    # GitHub Actions에 배포 실패 전달
    exit 1
fi