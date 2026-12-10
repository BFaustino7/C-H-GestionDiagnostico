"""Configuración para desarrollo local y Docker sin TLS."""
import os

from .base import *  # noqa: F401,F403
from .base import env_list

DEBUG = True

SECRET_KEY = os.getenv('SECRET_KEY', 'dev-insecure-key-change-me')

ALLOWED_HOSTS = env_list(
    'ALLOWED_HOSTS',
    'localhost,127.0.0.1,0.0.0.0,web',
)

CSRF_TRUSTED_ORIGINS = env_list(
    'CSRF_TRUSTED_ORIGINS',
    'http://localhost:8000,http://127.0.0.1:8000',
)

EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
