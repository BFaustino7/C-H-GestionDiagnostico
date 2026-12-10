import os
from pathlib import Path
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.http import FileResponse, Http404, JsonResponse


def health(request):
    """Healthcheck para Docker/uptime. No expone detalles internos."""
    try:
        connection.ensure_connection()
        database = 'ok'
        status = 200
    except Exception:
        database = 'error'
        status = 503
    payload = {'status': 'ok' if status == 200 else 'error', 'database': database}
    return JsonResponse(payload, status=status)


@login_required
def servir_media(request, ruta):
    """Sirve archivos de media de forma segura solo para usuarios autenticados."""
    media_root = Path(settings.MEDIA_ROOT).resolve()
    ruta_segura = (media_root / ruta).resolve()
    try:
        ruta_segura.relative_to(media_root)
    except ValueError:
        raise Http404
    if not ruta_segura.is_file():
        raise Http404
    return FileResponse(ruta_segura.open('rb'))