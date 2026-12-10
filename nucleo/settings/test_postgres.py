"""Tests contra PostgreSQL real (CI). Usa las variables POSTGRES_* del entorno."""
import tempfile
from pathlib import Path

from .base import *  # noqa: F401,F403

DEBUG = False

SECRET_KEY = 'test-secret-key-not-for-production'

ALLOWED_HOSTS = ['localhost', '127.0.0.1', 'testserver']

MEDIA_ROOT = Path(tempfile.gettempdir()) / 'gestion_media_test'

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]

EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
