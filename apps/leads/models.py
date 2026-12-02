from django.db import models


class Lead(models.Model):
    id = models.AutoField(primary_key=True)
    form_type = models.CharField(max_length=60, db_index=True)
    name = models.CharField(max_length=180, blank=True, default="")
    email = models.CharField(max_length=220, blank=True, default="")
    phone = models.CharField(max_length=60, blank=True, default="")
    company = models.CharField(max_length=180, blank=True, default="")
    service = models.CharField(max_length=180, blank=True, default="")
    message = models.TextField(blank=True, default="")
    source_path = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=32, default="new", db_index=True)
    notes = models.TextField(blank=True, default="")
    payload_json = models.TextField(blank=True, default="{}")
    created_at = models.DateTimeField(db_index=True)
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "lead"
        ordering = ["-created_at"]
