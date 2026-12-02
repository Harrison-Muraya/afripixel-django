from django.db import models


class PageSeo(models.Model):
    id = models.AutoField(primary_key=True)
    path = models.CharField(max_length=255, unique=True, db_index=True)
    title = models.CharField(max_length=255, blank=True, default="")
    description = models.CharField(max_length=320, blank=True, default="")
    canonical_url = models.CharField(max_length=500, blank=True, default="")
    og_title = models.CharField(max_length=255, blank=True, default="")
    og_description = models.CharField(max_length=320, blank=True, default="")
    og_image = models.CharField(max_length=500, blank=True, default="")
    noindex = models.BooleanField(default=False)
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "page_seo"
        ordering = ["path"]


class LegacyRedirect(models.Model):
    id = models.AutoField(primary_key=True)
    from_path = models.CharField(max_length=255, unique=True, db_index=True)
    to_path = models.CharField(max_length=500, blank=True, default="")
    note = models.CharField(max_length=255, blank=True, default="")
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "legacy_redirect"
        ordering = ["from_path"]
