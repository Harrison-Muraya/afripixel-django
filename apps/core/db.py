"""Guard optional legacy data reads until a configured database is present."""
from pathlib import Path
from django.conf import settings


def legacy_database_exists():
    db = settings.DATABASES["default"]
    if db["ENGINE"].endswith("sqlite3"):
        name = db["NAME"]
        return str(name) == ":memory:" or Path(name).is_file()
    return True
