from rest_framework import serializers
from .models import InferenceJob

class JobCreateSerializer(serializers.Serializer):
    sample = serializers.ChoiceField(choices=["rocket", "astronaut"], default="rocket")
    delay_ms = serializers.IntegerField(min_value=0, max_value=5000, default=0)
    force_error = serializers.BooleanField(default=False)

class JobSerializer(serializers.ModelSerializer):
    queue_ms = serializers.SerializerMethodField()
    total_ms = serializers.SerializerMethodField()

    def get_queue_ms(self, obj):
        return round((obj.started_at-obj.created_at).total_seconds()*1000, 3) if obj.started_at else None

    def get_total_ms(self, obj):
        return round((obj.finished_at-obj.created_at).total_seconds()*1000, 3) if obj.finished_at else None

    class Meta:
        model = InferenceJob
        fields = ["id", "sample", "delay_ms", "force_error", "status", "label", "confidence", "inference_ms", "ai_total_ms", "queue_ms", "total_ms", "error", "created_at", "started_at", "finished_at"]
