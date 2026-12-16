"""실제 컨테이너 연동 검사. 호스트 Python 표준 라이브러리만 사용."""
import argparse
import json
import time
import urllib.request


def request(base, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as res:
        return res.status, json.load(res)


def wait(base, job_id, timeout=90):
    until = time.monotonic() + timeout
    while time.monotonic() < until:
        _, job = request(base, f"/api/jobs/{job_id}/")
        if job["status"] in ("SUCCESS", "FAILURE"):
            return job
        time.sleep(0.5)
    raise TimeoutError(f"Job {job_id} did not finish")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://localhost:8000")
    p.add_argument("--ai", default="http://localhost:8001")
    args = p.parse_args()
    base, ai = args.base.rstrip("/"), args.ai.rstrip("/")
    assert request(base, "/health/")[1]["postgres"] == "ok"
    assert request(ai, "/health")[1]["status"] == "ok"
    for payload, expected in [({"sample":"rocket"}, "SUCCESS"), ({"sample":"astronaut", "delay_ms":2000}, "SUCCESS"), ({"force_error":True}, "FAILURE")]:
        status, created = request(base, "/api/jobs/", payload)
        assert status == 202, status
        result = wait(base, created["id"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
        assert result["status"] == expected, result
        if expected == "SUCCESS":
            assert result["label"] and 0 <= result["confidence"] <= 1
            assert result["inference_ms"] > 0
            assert result["total_ms"] >= 0
            if payload.get("delay_ms"):
                assert result["ai_total_ms"] >= 2000
        else:
            assert result["error"] and result["confidence"] is None
    print("PASS: normal, delayed, failed jobs saved and retrieved from PostgreSQL")

if __name__ == "__main__":
    main()
