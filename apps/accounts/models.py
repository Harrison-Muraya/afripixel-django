from django.db import models


class AdminUser(models.Model):
    """Read/write mapping to Flask's existing admin_user table; never auto-managed."""
    id = models.AutoField(primary_key=True)
    username = models.CharField(max_length=80, unique=True)
    email = models.CharField(max_length=220, blank=True, default="")
    password_hash = models.CharField(max_length=255)
    role = models.CharField(max_length=20, default="blog", db_index=True)
    is_active = models.BooleanField(default=True)
    reset_token = models.CharField(max_length=120, blank=True, default="")
    reset_token_expires = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "admin_user"

    @property
    def role_label(self):
        return {"superadmin": "Super admin (full access)", "blog": "Blog editor only", "leads": "Leads manager only"}.get(self.role, self.role)
