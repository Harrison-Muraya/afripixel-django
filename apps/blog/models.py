from django.db import models


class BlogCategory(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=120, unique=True)
    slug = models.CharField(max_length=140, unique=True, db_index=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "blog_category"
        ordering = ["name"]


class BlogPost(models.Model):
    id = models.AutoField(primary_key=True)
    title = models.CharField(max_length=220)
    slug = models.CharField(max_length=240, unique=True, db_index=True)
    excerpt = models.TextField(blank=True, default="")
    content = models.TextField(blank=True, default="")
    featured_image = models.CharField(max_length=500, blank=True, default="")
    status = models.CharField(max_length=20, default="draft", db_index=True)
    category = models.ForeignKey(BlogCategory, on_delete=models.DO_NOTHING, null=True, blank=True, db_column="category_id", db_constraint=False, related_name="posts")
    seo_title = models.CharField(max_length=255, blank=True, default="")
    seo_description = models.CharField(max_length=300, blank=True, default="")
    seo_keywords = models.CharField(max_length=255, blank=True, default="")
    canonical_url = models.CharField(max_length=500, blank=True, default="")
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(db_index=True)
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "blog_post"
        ordering = ["-published_at", "-created_at"]
