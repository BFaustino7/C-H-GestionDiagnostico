# C&H Gestión Diagnóstico

Sistema de gestión para taller de refrigeración: clientes, equipos, órdenes de reparación, agenda, insumos, configuración y remitos.

## Stack

- Python 3.13 + Django 5.2
- PostgreSQL 17
- Gunicorn (servidor WSGI)
- WhiteNoise (archivos estáticos)
- Tailwind CSS (CSS compilado)
- uv (dependencias y entorno)
- Ruff + pre-commit (calidad)
- GitHub Actions (CI)
- Docker + Docker Compose

## Requisitos

- Docker Engine
- Docker Compose v2 (`docker compose`)
- Si tu usuario no está en el grupo `docker`, ejecutá `newgrp docker` o abrí una sesión nueva.

## Configuración

1. Copiá el archivo de ejemplo:

```bash
cp .env.example .env
```

2. Generá una `SECRET_KEY` y una contraseña de base seguras:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
```

3. Editá `.env` con esos valores. El archivo `.env` no se commitea.

Variables principales:

| Variable | Uso |
|---|---|
| `SECRET_KEY` | Firma de sesiones/CSRF. Obligatoria en producción. |
| `DEBUG` | `True` solo en desarrollo. |
| `ALLOWED_HOSTS` | Hosts permitidos, separados por coma. |
| `CSRF_TRUSTED_ORIGINS` | Orígenes HTTPS confiables para POST. |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | Credenciales de PostgreSQL. |
| `DB_HOST` / `DB_PORT` | Dentro de Docker: `db` / `5432`. |
| `GUNICORN_WORKERS` / `GUNICORN_TIMEOUT` | Workers y timeout de Gunicorn. |
| `AXES_*` | Rate limiting de login (límite, cool-off, habilitado). |
| `SENTRY_DSN` | Monitoreo de errores; vacío = desactivado. |
| `BACKUP_DIR` / `BACKUP_RETENTION_DAYS` | Backups locales y retención. |
| `RCLONE_REMOTE` | Destino offsite opcional (R2/S3 vía rclone). |

## Levantar la aplicación

```bash
docker compose up --build -d
docker compose logs -f web
```

La app queda en <http://localhost:8000>.

Crear un administrador:

```bash
docker compose exec web python manage.py createsuperuser
```

Cargar datos de demostración:

```bash
docker compose exec web python manage.py seed_demo
```

Resetear la demo:

```bash
docker compose exec web python manage.py seed_demo --reset
```

## Tests

Los tests usan SQLite en memoria y no tocan la base de Docker:

```bash
docker compose exec web python manage.py test --settings=nucleo.settings.test
```

Fuera de Docker:

```bash
uv sync
uv run python manage.py test --settings=nucleo.settings.test
```

En CI se ejecutan contra PostgreSQL real:

```bash
uv run python manage.py test --settings=nucleo.settings.test_postgres
```

## Estructura de settings

```
nucleo/settings/
├── base.py         # configuración común
├── dev.py          # desarrollo local / Docker sin TLS
├── prod.py         # producción: exige SECRET_KEY, ALLOWED_HOSTS y CSRF_TRUSTED_ORIGINS
├── test.py         # SQLite en memoria y hashing rápido
└── test_postgres.py # PostgreSQL real para CI
```

`manage.py` usa `dev` por defecto. Docker define `DJANGO_SETTINGS_MODULE=nucleo.settings.dev`.
En producción se usa `nucleo.settings.prod` y el proceso falla si faltan variables críticas.

## Desarrollo local

```bash
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

Instalar los hooks de pre-commit:

```bash
uv run pre-commit install
```

Ruff:

```bash
uv run ruff check .
uv run ruff check --fix .
```

## Frontend (Tailwind)

El CSS se compila a `nucleo/static/css/app.css`. El navegador **no instala Tailwind**: solo descarga el CSS ya compilado. Node solo es necesario para desarrollar o para CI.

```bash
npm ci
npm run build:css    # compila una vez
npm run watch:css    # compila al guardar
```

`staticfiles/` es salida de `collectstatic` y no se versiona; la genera Docker/CI.

## CI

GitHub Actions ejecuta en cada push/PR:

- Ruff.
- `manage.py check` y control de migraciones.
- Tests contra PostgreSQL 17.
- Build de Tailwind y verificación de que el CSS commiteado esté actualizado.

El workflow está en `.github/workflows/ci.yml`.

## Backups

El script `scripts/backup.sh` genera un dump comprimido de PostgreSQL y un tar de `media/`, aplica retención y opcionalmente sube a un remoto de `rclone`.

```bash
./scripts/backup.sh
```

Variables:

- `BACKUP_DIR`: carpeta local (default `./backups`).
- `BACKUP_RETENTION_DAYS`: días a conservar (default 14).
- `RCLONE_REMOTE`: destino offsite, por ejemplo `r2:gestion-backups`. Requiere `rclone` configurado.

Para programarlo a diario:

```cron
0 3 * * * cd /ruta/al/proyecto && ./scripts/backup.sh >> /var/log/gestion-backup.log 2>&1
```

Restore de base:

```bash
./scripts/restore.sh backups/gestion_YYYYMMDD_HHMMSS.dump
```

Al reiniciar el contenedor `web`, el entrypoint vuelve a aplicar migraciones.

Restore de media:

```bash
docker compose exec -T web tar -xzf - -C /app/media < backups/media_YYYYMMDD_HHMMSS.tar.gz
```

Un backup local en el mismo VPS no protege contra pérdida del disco. Configurá `RCLONE_REMOTE` y probá un restore real antes de cargar datos definitivos.

## Rate limiting y auditoría

- `django-axes` bloquea intentos de login fallidos por combinación usuario + IP.
  Configurable con `AXES_ENABLED`, `AXES_FAILURE_LIMIT` y `AXES_COOLOFF_MINUTES`.
- `django-auditlog` registra altas, cambios y bajas de clientes, equipos, órdenes, insumos, productos y configuración. Los registros se consultan desde el admin.

## Monitoreo

- `/health/` verifica base de datos y sirve para Docker/uptime.
- Sentry se activa solo si `SENTRY_DSN` está definido. No envía datos personales (`send_default_pii=False`, sin bodies de request).
- Para uptime externo, apuntá un monitor a `https://tu-dominio/health/`.

## Base de datos

PostgreSQL corre en el contenedor `db` y persiste en el volumen `pgdata`.
`docker compose down` detiene los contenedores pero **no** borra los datos.
`docker compose down -v` elimina también los volúmenes (destructivo).

Backup manual:

```bash
docker compose exec db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" > backup.sql
```

## Archivos media

Las fotos subidas se guardan en el volumen `media`, montado en `/app/media`.
No se commitean al repositorio.

## Producción

La configuración de producción (`nucleo.settings.prod`) incluye:

- `SECURE_SSL_REDIRECT`, cookies seguras y HSTS.
- `SECURE_PROXY_SSL_HEADER` para Cloudflare Tunnel.
- `CompressedManifestStaticFilesStorage` para WhiteNoise.

El despliegue en Oracle Cloud Always Free con Cloudflare Tunnel está documentado en
[`docs/DEPLOY.md`](docs/DEPLOY.md). Usa `docker-compose.prod.yml` y `.env.prod.example`.
