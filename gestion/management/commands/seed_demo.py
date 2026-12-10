from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from gestion.models import (
    Cliente,
    Equipo,
    EventoCalendario,
    FichaTecnica,
    OrdenReparacion,
)


class Command(BaseCommand):
    help = 'Crea datos de demostración para probar el sistema.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Borra los datos existentes antes de crear los de demostración.',
        )

    def handle(self, *args, **options):
        if options['reset']:
            EventoCalendario.objects.all().delete()
            OrdenReparacion.objects.all().delete()
            Equipo.objects.all().delete()
            FichaTecnica.objects.all().delete()
            Cliente.objects.all().delete()

        if Cliente.objects.exists():
            self.stdout.write(
                self.style.WARNING(
                    'Ya existen datos. Usá --reset si querés recrear la demo.'
                )
            )
            return

        ahora = timezone.now()

        juan = Cliente.objects.create(
            nombre='Juan Pérez',
            telefono='3415551001',
            direccion='Calle 1 123',
            email='juan@example.com',
        )
        split = Equipo.objects.create(
            cliente=juan,
            tipo='SPLIT',
            marca='Samsung',
            modelo='Inverter 4500',
            capacidad='3000 frigorías',
            tipo_gas='R410a',
            ubicacion='Living',
        )
        FichaTecnica.objects.create(
            equipo=split,
            gas_tipo='R410a',
            gas_cantidad=900,
            datos_electricos='220V - 1.5A',
        )
        orden_split = OrdenReparacion.objects.create(
            equipo=split,
            estado='PENDIENTE',
            falla_declarada='No enfría correctamente.',
            costo_mano_obra=15000,
        )

        maria = Cliente.objects.create(
            nombre='María García',
            telefono='3415551002',
            direccion='Calle 2 456',
        )
        heladera = Equipo.objects.create(
            cliente=maria,
            tipo='HELADERA',
            marca='BGH',
            modelo='No Frost 400L',
            capacidad='400 litros',
            tipo_gas='R134a',
            ubicacion='Cocina',
        )
        FichaTecnica.objects.create(
            equipo=heladera,
            gas_tipo='R134a',
            gas_cantidad=120,
        )
        orden_heladera = OrdenReparacion.objects.create(
            equipo=heladera,
            estado='REPARACION',
            falla_declarada='No enfría el freezer.',
            diagnostico_tecnico='Fuga en la línea de baja.',
            reparacion_realizada='Soldadura y carga de gas.',
            costo_mano_obra=25000,
        )

        taller = Cliente.objects.create(
            nombre='Talleres Rosario',
            telefono='3415551003',
            direccion='Ruta 9 km 12',
        )
        camara = Equipo.objects.create(
            cliente=taller,
            tipo='CAMARA',
            marca='Bitzer',
            modelo='Semihermético',
            capacidad='10 m3',
            tipo_gas='R404a',
            ubicacion='Depósito',
        )
        FichaTecnica.objects.create(
            equipo=camara,
            gas_tipo='R404a',
            gas_cantidad=3500,
        )
        OrdenReparacion.objects.create(
            equipo=camara,
            estado='COMPLETADO',
            falla_declarada='Mantenimiento preventivo.',
            diagnostico_tecnico='Sin fallas.',
            reparacion_realizada='Limpieza y control de carga.',
            costo_mano_obra=40000,
        )

        EventoCalendario.objects.create(
            tipo='TURNO',
            fecha_hora=ahora + timedelta(days=1, hours=10),
            titulo='Visita a domicilio',
            descripcion='Revisión del split de Juan.',
            orden=orden_split,
        )
        EventoCalendario.objects.create(
            tipo='ENTREGA',
            fecha_hora=ahora + timedelta(days=2, hours=15),
            titulo='Entrega de heladera',
            descripcion='María retira el equipo.',
            orden=orden_heladera,
        )
        EventoCalendario.objects.create(
            tipo='ALERTA',
            fecha_hora=ahora + timedelta(days=3, hours=9),
            titulo='Control de cámara',
            descripcion='Revisar temperatura de la cámara.',
        )

        self.stdout.write(
            self.style.SUCCESS('Datos de demostración creados correctamente.')
        )
