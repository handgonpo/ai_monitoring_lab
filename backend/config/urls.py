from django.urls import include, path
from jobs.views import home, health
from jobs.metrics import metrics_view
from jobs.pipeline_metrics import pipeline_metrics

urlpatterns = [
    path("", home), 
    path("health/", health),
    path("api/", include("jobs.urls")),
    path("metrics", metrics_view),
    path("pipeline-metrics", pipeline_metrics),
]
