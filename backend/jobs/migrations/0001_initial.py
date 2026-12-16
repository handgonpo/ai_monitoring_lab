import uuid
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [migrations.CreateModel(name="InferenceJob", fields=[
        ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
        ("sample", models.CharField(max_length=20)),
        ("delay_ms", models.PositiveIntegerField(default=0)),
        ("force_error", models.BooleanField(default=False)),
        ("status", models.CharField(choices=[("PENDING", "Pending"), ("RUNNING", "Running"), ("SUCCESS", "Success"), ("FAILURE", "Failure")], db_index=True, default="PENDING", max_length=10)),
        ("label", models.CharField(blank=True, max_length=255)),
        ("confidence", models.FloatField(null=True)),
        ("inference_ms", models.FloatField(null=True)),
        ("ai_total_ms", models.FloatField(null=True)),
        ("error", models.TextField(blank=True)),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("started_at", models.DateTimeField(null=True)),
        ("finished_at", models.DateTimeField(null=True)),
    ], options={"ordering": ["-created_at"]})]
