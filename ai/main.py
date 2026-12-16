import logging
import time
from contextlib import asynccontextmanager
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from inference import Classifier, REPO, SAMPLES
from fastapi.responses import Response
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from metrics import STAGE


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("ai")

@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.classifier = Classifier()
    log.info("model_ready model=%s", REPO)
    yield

app = FastAPI(title="Monitoring Lab AI", lifespan=lifespan)

@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

class PredictRequest(BaseModel):
    job_id: UUID | None = None
    sample: Literal["rocket", "astronaut"] = "rocket"
    delay_ms: int = Field(default=0, ge=0, le=5000)
    force_error: bool = False

@app.get("/health")
def health():
    return {"status": "ok", "model": REPO}

@app.get("/samples/{sample}")
def sample_image(sample: Literal["rocket", "astronaut"]):
    return FileResponse(SAMPLES / f"{sample}.jpg", media_type="image/jpeg")

@app.post("/predict")
def predict(data: PredictRequest, request: Request):
    start = time.perf_counter()
    log.info("predict_start job_id=%s sample=%s", data.job_id, data.sample)
    if data.delay_ms:
        delay_start = time.perf_counter()
        time.sleep(data.delay_ms / 1000)
        STAGE.labels("ai_delay").observe(time.perf_counter() - delay_start)
    else:
        STAGE.labels("ai_delay").observe(0)
    if data.force_error:
        log.warning("predict_error job_id=%s simulated=true", data.job_id)
        raise HTTPException(503, "Simulated AI failure (classroom only)")
    try:
        result = request.app.state.classifier.predict(data.sample)
        STAGE.labels("ai_pipeline").observe(result["inference_ms"] / 1000)
    except Exception:
        log.exception("predict_error job_id=%s", data.job_id)
        raise HTTPException(500, "AI inference failed")
    result["ai_total_ms"] = round((time.perf_counter()-start)*1000, 3)
    log.info("predict_done job_id=%s inference_ms=%s total_ms=%s", data.job_id, result["inference_ms"], result["ai_total_ms"])
    return result

