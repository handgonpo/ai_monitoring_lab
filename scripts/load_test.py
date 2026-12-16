"""로컬 수업용 요청 발생기. 별도 패키지 설치 불필요. 202와 추론 성공을 구분."""
import argparse
import concurrent.futures
import random
import time
from collections import Counter
from smoke_test import request


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://localhost:8000")
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--concurrency", type=int, default=4)
    p.add_argument("--delay-ms", type=int, default=0)
    p.add_argument("--error-rate", type=float, default=0)
    p.add_argument("--wait-seconds", type=int, default=0, help="0이면 등록까지만 확인")
    a = p.parse_args()
    if not (1 <= a.count <= 500 and 1 <= a.concurrency <= 20 and 0 <= a.delay_ms <= 5000 and 0 <= a.error_rate <= 1 and 0 <= a.wait_seconds <= 600):
        p.error("수업용 한도: count 1~500, concurrency 1~20, delay 0~5000, error-rate 0~1, wait 0~600")
    base = a.base.rstrip("/")
    def submit(i):
        try:
            code, job = request(base, "/api/jobs/", {"sample": "rocket" if i%2 else "astronaut", "delay_ms":a.delay_ms, "force_error":random.random()<a.error_rate})
            return code, job["id"]
        except Exception as exc:
            print(f"submit error: {exc}")
            return None, None
    start = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.concurrency) as pool:
        results = list(pool.map(submit, range(a.count)))
    ids = [job_id for code, job_id in results if code == 202]
    elapsed = time.monotonic()-start
    print(f"Accepted HTTP 202: {len(ids)}/{a.count}, submit rate={len(ids)/max(elapsed,0.001):.2f}/s")
    if a.wait_seconds and ids:
        deadline = time.monotonic()+a.wait_seconds
        pending = set(ids)
        final = Counter()
        while pending and time.monotonic() < deadline:
            for job_id in list(pending):
                if time.monotonic() >= deadline:
                    break
                try:
                    _, job = request(base, f"/api/jobs/{job_id}/")
                    if job["status"] in ("SUCCESS", "FAILURE"):
                        final[job["status"]]+=1
                        pending.remove(job_id)
                except Exception as exc:
                    print(f"poll error: {exc}")
            if pending: time.sleep(1)
        print(dict(final), "unfinished_or_unconfirmed=", len(pending))

if __name__ == "__main__":
    main()
