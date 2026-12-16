from prometheus_client import Histogram

STAGE = Histogram("lab_stage_duration_seconds", "AI stage duration", ["stage"],
                  buckets=(.005, .01, .05, .1, .25, .5, 1, 2, 5, 10, 30, 60))
for stage in ("ai_delay", "ai_pipeline"):
    STAGE.labels(stage)