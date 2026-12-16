"""Hugging Face 가중치를 한 번 로드하여 CPU에서 실제 이미지 분류."""
import json
import os
from pathlib import Path
from time import perf_counter

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from PIL import Image

REPO = os.getenv("HF_REPO", "Heliosoph/mobilenetv2-onnx")
REVISION = os.getenv("HF_REVISION", "c0ec47a7c78d4a60f37c2cd8c65d6bd5e5e6289c")
SAMPLES = Path(__file__).resolve().parent / "samples"


def preprocess(image: Image.Image) -> np.ndarray:
    image = image.convert("RGB")
    width, height = image.size
    scale = 256 / min(width, height)
    image = image.resize((round(width * scale), round(height * scale)), Image.Resampling.BILINEAR)
    left, top = (image.width - 224) // 2, (image.height - 224) // 2
    image = image.crop((left, top, left + 224, top + 224))
    x = np.asarray(image, dtype=np.float32) / 255.0
    x = (x - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array([0.229, 0.224, 0.225], dtype=np.float32)
    return np.ascontiguousarray(x.transpose(2, 0, 1)[None, ...])


class Classifier:
    def __init__(self):
        model = hf_hub_download(REPO, "mobilenetv2-12.onnx", revision=REVISION)
        labels = hf_hub_download(REPO, "imagenet-classes.json", revision=REVISION)
        self.labels = json.loads(Path(labels).read_text(encoding="utf-8"))
        if not isinstance(self.labels, list) or len(self.labels) != 1000:
            raise ValueError("Expected 1000 ImageNet labels")
        options = ort.SessionOptions()
        options.intra_op_num_threads = int(os.getenv("AI_THREADS", "1"))
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(model, sess_options=options, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        self.predict("rocket")  # warm-up: 모델과 샘플 실제 실행에 성공해야 health가 열림

    def predict(self, sample: str) -> dict:
        start = perf_counter()
        with Image.open(SAMPLES / f"{sample}.jpg") as image:
            x = preprocess(image)
        logits = self.session.run(None, {self.input_name: x})[0].reshape(-1)
        if logits.size != 1000 or not np.isfinite(logits).all():
            raise ValueError("Unexpected model output")
        scores = np.exp(logits - logits.max())
        scores /= scores.sum()
        idx = int(scores.argmax())
        return {"label": self.labels[idx], "confidence": float(scores[idx]),
                "inference_ms": round((perf_counter()-start)*1000, 3), "model": REPO}
