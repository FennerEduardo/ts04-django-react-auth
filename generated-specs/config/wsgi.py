import os

from django.core.wsgi import get_wsgi_application

from app.runtime.otel import start_telemetry
from app.worker import migrate_on_start

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
# OTLP export when OTEL_EXPORTER_OTLP_ENDPOINT is set (one tracer provider per gunicorn worker).
start_telemetry()
# The kernel's tables, before the first request (GHK_MIGRATE=false when a migration job owns them).
migrate_on_start()
application = get_wsgi_application()
