from django.apps import AppConfig


class GestionConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'gestion'

    def ready(self):
        from auditlog.registry import auditlog

        from .models import (
            Cliente,
            ConfiguracionSistema,
            DetalleInsumo,
            Equipo,
            FichaTecnica,
            OrdenReparacion,
            Producto,
        )

        # Solo los modelos sensibles; auditar todo genera ruido y volumen.
        for model in (
            Cliente,
            Equipo,
            FichaTecnica,
            OrdenReparacion,
            DetalleInsumo,
            Producto,
            ConfiguracionSistema,
        ):
            auditlog.register(model)
