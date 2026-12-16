# 검증 기록

| 항목 | 결과 |
|---|---|
| 전체 Python 소스 AST 문법 파싱 | 통과 |
| compose.yaml YAML 로딩 / 5개 서비스 / depends_on 및 Dockerfile 경로 | 통과 (Docker Compose 자체 검증 아님) |
| HTML 내부 JavaScript `node --check` | 통과 |
| 제공 이미지 두 장의 실제 Pillow/NumPy 전처리 (NCHW float32 1×3×224×224) | 통과 |
| 가짜 ONNX 세션 출력으로 softmax 및 결과 필드 검증 | 통과 (실제 AI 추론 아님) |
| smoke_test.py / load_test.py CLI --help | 통과 |
| 실제 Docker 빌드·기동, 모델 다운로드·추론, DRF 테스트, 통합 smoke test | 미실행: 제작 환경에 Docker 없음, Hugging Face 직접 다운로드 불가 |

실제 운영 전 README의 실행 및 smoke test 절차로 검증하십시오. 공개 모델 저장소의 파일명과 모델 카드상의 전처리 규격을 확인하여 구현했습니다.
