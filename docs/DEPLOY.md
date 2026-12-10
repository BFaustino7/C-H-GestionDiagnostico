# Deploy en Oracle Cloud Always Free + Cloudflare Tunnel

Esta guía describe el entorno de producción sin abrir puertos y sin VPS pago.

## Arquitectura

```
Cliente
  │ HTTPS
  ▼
Cloudflare (DNS + TLS + Access + WAF básico)
  │ túnel saliente
  ▼
cloudflared (VM Oracle)
  │ HTTP interno
  ▼
Gunicorn / Django ── PostgreSQL
```

- `web` y `db` no publican puertos.
- `cloudflared` es el único que sale a internet.
- El dominio se administra en Cloudflare.

## 1. Crear la VM en Oracle Cloud

1. Crear cuenta en Oracle Cloud Free Tier. La tarjeta se usa para verificar identidad; configurar alertas de presupuesto.
2. Elegir la región “home” más cercana.
3. Crear una instancia **Always Free**:
   - Preferida: `VM.Standard.A1.Flex` con **2 OCPU / 12 GB** (o 1 OCPU / 6 GB).
   - Alternativa si no hay capacidad ARM: `VM.Standard.E2.1.Micro` (1 GB RAM; agregar swap y usar 1 worker de Gunicorn).
4. Imagen: **Ubuntu 24.04**.
5. Descargar/registrar la clave SSH.
6. Security List / NSG:
   - Permitir **SSH (22)** solo desde tu IP.
   - **No** abrir 80, 443, 5432 ni 8000.
7. Conectarse:

```bash
ssh ubuntu@IP_PUBLICA
```

> Oracle puede reclamar instancias Always Free inactivas. No es un hosting con garantía de permanencia; mantené backups y la posibilidad de recrear la VM.

## 2. Instalar Docker

```bash
sudo apt update
sudo apt install -y ca-certificates curl gnupg
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
newgrp docker
docker --version
docker compose version
```

Firewall local:

```bash
sudo ufw allow from TU_IP to any port 22 proto tcp
sudo ufw enable
sudo ufw status
```

No abras 80/443: el tráfico entra por el túnel.

## 3. Dominio y Cloudflare

El dominio ya está registrado: `hhrefrigeracion.com`.

1. En Cloudflare: **Add a site** → `hhrefrigeracion.com` → plan Free.
2. Cloudflare entrega dos nameservers.
3. En el registrador del dominio, configurar la delegación DNS con esos nameservers.
4. Esperar propagación y verificar que el dominio esté “Active” en Cloudflare.

> Si el dominio fuera `.com.ar`, el registrador es NIC Argentina. En este caso es `.com`.

## 4. Crear el túnel

1. Cloudflare Zero Trust → **Networks → Tunnels → Create a tunnel**.
2. Tipo **Cloudflared**; nombre `gestion-produccion`.
3. Copiar el **token** del túnel.
4. Public hostname:
   - Subdomain: `app`
   - Domain: `hhrefrigeracion.com`
   - Service: `http://web:8000`
5. Cloudflare crea el CNAME `app.hhrefrigeracion.com` automáticamente.

## 5. Preparar el proyecto en la VM

```bash
git clone git@github.com:BFaustino7/C-H-GestionDiagnostico.git
cd C-H-GestionDiagnostico
cp .env.prod.example .env.prod
```

Editar `.env.prod`:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"  # SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(32))"  # POSTGRES_PASSWORD
```

Valores importantes:

```env
SECRET_KEY=...
ALLOWED_HOSTS=app.hhrefrigeracion.com,127.0.0.1
CSRF_TRUSTED_ORIGINS=https://app.hhrefrigeracion.com
POSTGRES_DB=gestion_diagnostico
POSTGRES_USER=gestion
POSTGRES_PASSWORD=...
CLOUDFLARE_TUNNEL_TOKEN=...
```

Levantar:

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
docker compose --env-file .env.prod -f docker-compose.prod.yml ps
```

El entrypoint aplica migraciones y `collectstatic` automáticamente.

Crear el administrador:

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec web \
  python manage.py createsuperuser
```

**No** ejecutar `seed_demo` en producción con datos reales.

Verificar:

```bash
curl -I https://app.hhrefrigeracion.com/health/
curl -I https://app.hhrefrigeracion.com/login/
```

## 6. Proteger el admin con Cloudflare Access

1. Zero Trust → **Access → Applications → Add an application → Self-hosted**.
2. Application domain: `app.hhrefrigeracion.com`, path `admin`.
3. Policy: **Allow** con emails de las personas autorizadas.
4. Repetir para `registro` si corresponde.
5. Probar en una ventana privada: `/admin/` debe pedir OTP por email antes de llegar a Django.

## 7. Backups

En la VM:

```bash
ENV_FILE=.env.prod ./scripts/backup.sh
```

Para backups offsite:

- **Oracle Object Storage**: 20 GB Always Free; crear bucket y configurar `rclone` S3-compatible.
- **Cloudflare R2 / Backblaze B2**: free tier, pero suelen pedir método de pago.
- Configurar `RCLONE_REMOTE` en `.env.prod` y probar:

```bash
ENV_FILE=.env.prod rclone copy backups/ r2:gestion-backups
```

Programar cron:

```cron
0 3 * * * cd /home/ubuntu/C-H-GestionDiagnostico && ENV_FILE=.env.prod ./scripts/backup.sh >> /var/log/gestion-backup.log 2>&1
```

**Probar el restore** en una base scratch antes de confiar en el backup:

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml exec -T db \
  createdb -U gestion gestion_restore_test
docker compose --env-file .env.prod -f docker-compose.prod.yml exec -T db \
  pg_restore -U gestion -d gestion_restore_test --no-owner --no-acl < backups/gestion_...dump
docker compose --env-file .env.prod -f docker-compose.prod.yml exec -T db \
  dropdb -U gestion gestion_restore_test
```

## 8. Operación

Actualizar:

```bash
ENV_FILE=.env.prod ./scripts/backup.sh
git pull
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
```

Ver logs:

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml logs -f web
docker compose --env-file .env.prod -f docker-compose.prod.yml logs -f cloudflared
```

Rollback de código:

```bash
git checkout <commit-anterior>
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
```

## 9. Checklist de seguridad

- [ ] `SECRET_KEY` única y fuera de Git.
- [ ] `DEBUG=False` y `PRODUCTION=True` efectivo vía `nucleo.settings.prod`.
- [ ] `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` con el dominio real.
- [ ] Sin puertos 80/443/5432/8000 abiertos en Oracle.
- [ ] SSH restringido a tu IP.
- [ ] `/admin/` detrás de Cloudflare Access.
- [ ] `django-axes` activo.
- [ ] Backups automáticos + restore probado.
- [ ] Sentry configurado (opcional) y uptime monitor apuntando a `/health/`.
- [ ] Docker y sistema operativo actualizados.

## 10. Limitaciones de Oracle Always Free

- Capacidad ARM limitada; puede fallar el alta.
- Oracle puede reclamar recursos inactivos.
- El free tier puede cambiar.
- Para un cliente que exige 24/7, un VPS de ~€4/mes es más predecible. Oracle free sirve muy bien para arrancar, no como garantía contractual.
