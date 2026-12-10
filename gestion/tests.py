import os
import shutil
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from auditlog.models import LogEntry
from django.conf import settings
from django.contrib.auth.models import User
from django.http import Http404
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from gestion import query_selectors as sel
from gestion.models import Cliente, Equipo, OrdenReparacion
from nucleo.views import servir_media


@override_settings(DEBUG=True)
class GestionTests(TestCase):
    """Tests mínimos para los flujos críticos de gestión."""

    def setUp(self):
        """Crear un usuario técnico para las pruebas."""
        self.user = User.objects.create_user(username='tecnico', password='clave12345')
        self.client.force_login(self.user)

    def test_ingreso_equipo_flow(self):
        """Test que el flujo completo de ingreso de equipo funcione."""
        response = self.client.post('/ingresar/', {
            'nombre': 'Cliente Test', 'telefono': '3410000000',
            'tipo': 'SPLIT', 'marca': 'Samsung', 'modelo': 'Inverter 4500',
            'capacidad': '3000', 'tipo_gas': 'R410a', 'ubicacion': 'Living',
            'falla_declarada': 'No enfría correctamente',
        })
        self.assertEqual(response.status_code, 302)  # Redirige al tablero
        self.assertEqual(Cliente.objects.count(), 1)
        self.assertEqual(Equipo.objects.count(), 1)
        self.assertGreater(OrdenReparacion.objects.count(), 0)

    def test_detalle_orden_post(self):
        """Test que guardar detalle de orden funciona."""
        # Primero crear una orden
        from gestion.models import Cliente, Equipo, OrdenReparacion
        cliente = Cliente.objects.create(nombre='Test', telefono='1234')
        equipo = Equipo.objects.create(cliente=cliente, marca='Test', modelo='M', tipo='SPLIT')
        orden = OrdenReparacion.objects.create(equipo=equipo, estado='PENDIENTE', falla_declarada='Test')
        
        response = self.client.post(
            reverse('detalle_orden', args=[orden.id]),
            data={'diagnostico_tecnico': 'Fallo el compresor', 'reparacion_realizada': 'Cambiar compresor', 'costo_mano_obra': '5000', 'estado': 'REPARACION'},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'success')

    def test_api_evento_fecha_pasada(self):
        """Test que el API de calendario rechaza fechas pasadas."""
        response = self.client.post(
            reverse('crear_evento_api'),
            data={'tipo': 'TURNO', 'fecha_hora': '2020-01-15T10:00:00', 'titulo': 'Passado', 'descripcion': 'Test'},
            content_type='application/json'
        )
        self.assertNotEqual(response.status_code, 200)  # Debe fallar por fecha pasada

    def test_lista_clientes_con_busqueda(self):
        """Test que el buscador de clientes funciona."""
        response = self.client.get('/clientes/', {'q': 'Juan'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Juan')

    def test_health_endpoint(self):
        """El healthcheck debe responder 200 con la base disponible."""
        response = self.client.get('/health/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'ok')
        self.assertEqual(response.json()['database'], 'ok')

    def test_tablero_renderiza_sin_iot(self):
        """El tablero ya no debe depender de datos simulados de IoT."""
        response = self.client.get(reverse('tablero'))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Módulo IoT')
        self.assertNotContains(response, 'Monitoreo Activo')

    def test_rutas_iot_eliminadas(self):
        """Las rutas de alarmas/SCADA ya no deben existir."""
        self.assertEqual(self.client.get('/alarmas/').status_code, 404)
        self.assertEqual(self.client.post('/api/alarmas/simular/').status_code, 404)

    # --- REGRESIÓN: contadores del listado de equipos ---

    def test_contadores_equipos_incluyen_camara_y_service(self):
        """El listado debe informar cámaras y equipos con/sin service vigente."""
        cliente = Cliente.objects.create(nombre='Contadores', telefono='3410000001')

        split_ok = Equipo.objects.create(
            cliente=cliente, tipo='SPLIT', marca='Split', ubicacion='Living'
        )
        heladera_vieja = Equipo.objects.create(
            cliente=cliente, tipo='HELADERA', marca='Heladera', ubicacion='Cocina'
        )
        Equipo.objects.create(
            cliente=cliente, tipo='CAMARA', marca='Camara', ubicacion='Deposito'
        )

        orden_ok = OrdenReparacion.objects.create(
            equipo=split_ok, estado='PENDIENTE', falla_declarada='Service reciente'
        )
        OrdenReparacion.objects.filter(pk=orden_ok.pk).update(
            fecha_ingreso=timezone.now() - timedelta(days=10)
        )

        orden_vieja = OrdenReparacion.objects.create(
            equipo=heladera_vieja, estado='PENDIENTE', falla_declarada='Service viejo'
        )
        OrdenReparacion.objects.filter(pk=orden_vieja.pk).update(
            fecha_ingreso=timezone.now() - timedelta(days=120)
        )

        _, counts = sel.get_equipos_con_stats()

        self.assertEqual(counts['count_total'], 3)
        self.assertEqual(counts['count_split'], 1)
        self.assertEqual(counts['count_heladera'], 1)
        self.assertEqual(counts['count_camara'], 1)
        self.assertEqual(counts['equipos_ok'], 1)
        self.assertEqual(counts['equipos_pendientes'], 2)

    # --- REGRESIÓN: cierre de órdenes desde la UI ---

    def _crear_orden(self):
        cliente = Cliente.objects.create(nombre='Cierre', telefono='3410000002')
        equipo = Equipo.objects.create(
            cliente=cliente, marca='Marca', modelo='Modelo', tipo='SPLIT', ubicacion='Living'
        )
        return OrdenReparacion.objects.create(
            equipo=equipo, estado='REPARACION', falla_declarada='No enfría'
        )

    def test_auditlog_registra_cambio_de_estado(self):
        """Auditlog debe guardar el cambio de estado con su actor."""
        orden = self._crear_orden()
        orden.estado = 'COMPLETADO'
        orden.save()

        self.assertTrue(
            LogEntry.objects.filter(
                content_type__model='ordenreparacion',
                object_pk=str(orden.pk),
                action=LogEntry.Action.UPDATE,
            ).exists()
        )

    def test_axes_registra_intentos_fallidos(self):
        """Axes debe acumular los intentos fallidos por usuario."""
        from axes.models import AccessAttempt

        self.client.logout()

        for _ in range(5):
            self.client.post(
                reverse('login'),
                {'username': 'tecnico', 'password': 'incorrecta'},
            )

        attempt = AccessAttempt.objects.get(username='tecnico')
        self.assertGreaterEqual(attempt.failures_since_start, 5)

    def test_detalle_orden_permite_marcar_completado(self):
        """Debe poder cerrarse una orden desde el detalle, no solo desde el admin."""
        orden = self._crear_orden()

        response = self.client.post(
            reverse('detalle_orden', args=[orden.id]),
            data={'estado': 'COMPLETADO'},
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'success')
        orden.refresh_from_db()
        self.assertEqual(orden.estado, 'COMPLETADO')

    def test_detalle_orden_permite_marcar_entregado(self):
        """El estado ENTREGADO también debe persistirse desde el detalle."""
        orden = self._crear_orden()

        response = self.client.post(
            reverse('detalle_orden', args=[orden.id]),
            data={'estado': 'ENTREGADO'},
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 200)
        orden.refresh_from_db()
        self.assertEqual(orden.estado, 'ENTREGADO')

    def test_detalle_orden_rechaza_estado_invalido(self):
        """Un estado fuera del catálogo debe rechazarse sin cambiar la orden."""
        orden = self._crear_orden()

        response = self.client.post(
            reverse('detalle_orden', args=[orden.id]),
            data={'estado': 'PIRATA'},
            content_type='application/json',
        )

        self.assertEqual(response.status_code, 400)
        orden.refresh_from_db()
        self.assertEqual(orden.estado, 'REPARACION')

    # --- REGRESIÓN: alta de usuarios sin perder la sesión del staff ---

    def test_registro_no_desloguea_al_staff(self):
        """Crear un usuario no debe reemplazar la sesión del staff que lo crea."""
        staff = User.objects.create_user(
            username='admin', password='ClaveAdmin123', is_staff=True
        )
        self.client.force_login(staff)

        response = self.client.post(reverse('registro'), {
            'username': 'nuevo_tecnico',
            'password1': 'ClaveNueva123',
            'password2': 'ClaveNueva123',
        })

        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username='nuevo_tecnico').exists())
        self.assertEqual(
            int(self.client.session['_auth_user_id']), staff.pk,
            'La sesión debe seguir siendo la del staff que creó el usuario',
        )

    def test_registro_ignorado_para_no_staff(self):
        """Un usuario común no puede crear cuentas."""
        response = self.client.post(reverse('registro'), {
            'username': 'intruso',
            'password1': 'ClaveNueva123',
            'password2': 'ClaveNueva123',
        })

        self.assertEqual(response.status_code, 302)
        self.assertFalse(User.objects.filter(username='intruso').exists())


class MediaTests(TestCase):
    """Regresiones del servicio de archivos media."""

    def setUp(self):
        self.user = User.objects.create_user(username='media', password='clave12345')
        self.client.force_login(self.user)

        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.media_root = self.tmp / 'media'
        self.media_root.mkdir()
        (self.media_root / 'foto.txt').write_text('contenido', encoding='utf-8')

    def test_media_configurado_en_settings(self):
        """MEDIA_ROOT y MEDIA_URL deben estar definidos."""
        self.assertEqual(settings.MEDIA_URL, '/media/')
        self.assertTrue(str(settings.MEDIA_ROOT), 'MEDIA_ROOT no puede estar vacío')
        self.assertTrue(Path(settings.MEDIA_ROOT).is_absolute())
        self.assertIn(Path(settings.MEDIA_ROOT).name, {'media', 'media_test', 'gestion_media_test'})

    def test_media_requiere_login(self):
        """Un anónimo no puede descargar archivos media."""
        self.client.logout()
        with self.settings(MEDIA_ROOT=str(self.media_root)):
            response = self.client.get('/media/foto.txt')
        self.assertEqual(response.status_code, 302)

    def test_media_sirve_archivo_dentro_del_root(self):
        """Un usuario logueado puede descargar un archivo válido."""
        with self.settings(MEDIA_ROOT=str(self.media_root)):
            response = self.client.get('/media/foto.txt')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'contenido')

    def test_media_rechaza_traversal_por_prefijo(self):
        """No debe servirse una carpeta hermana que comparte el prefijo del root."""
        hermana = self.tmp / 'media-evil'
        hermana.mkdir()
        (hermana / 'secreto.txt').write_text('no', encoding='utf-8')

        request = RequestFactory().get('/media/x')
        request.user = self.user

        with self.settings(MEDIA_ROOT=str(self.media_root)):
            with self.assertRaises(Http404):
                servir_media(request, '../media-evil/secreto.txt')

    def test_media_rechaza_escape_del_root(self):
        """No debe servirse un archivo por encima del media root."""
        (self.tmp / 'secreto.txt').write_text('no', encoding='utf-8')

        request = RequestFactory().get('/media/x')
        request.user = self.user

        with self.settings(MEDIA_ROOT=str(self.media_root)):
            with self.assertRaises(Http404):
                servir_media(request, '../secreto.txt')


class RegresionExtraTests(TestCase):
    """Cobertura adicional de los bordes más delicados de los cuatro fixes."""

    def setUp(self):
        self.user = User.objects.create_user(username='extra', password='clave12345')
        self.client.force_login(self.user)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.media_root = self.tmp / 'media'
        self.media_root.mkdir()
        (self.media_root / 'foto.txt').write_text('ok', encoding='utf-8')
        (self.tmp / 'secreto.txt').write_text('no', encoding='utf-8')
        self.evil = self.tmp / 'media-evil'
        self.evil.mkdir()
        (self.evil / 'secreto.txt').write_text('no', encoding='utf-8')

    def _orden(self):
        cliente = Cliente.objects.create(nombre='X', telefono='9')
        equipo = Equipo.objects.create(cliente=cliente, marca='m', tipo='SPLIT')
        return OrdenReparacion.objects.create(
            equipo=equipo, estado='REPARACION', falla_declarada='f'
        )

    def test_media_rechaza_ruta_absoluta(self):
        request = RequestFactory().get('/media/x')
        request.user = self.user
        with self.settings(MEDIA_ROOT=str(self.media_root)):
            with self.assertRaises(Http404):
                servir_media(request, '/etc/passwd')

    def test_media_rechaza_dotdot_suelto(self):
        request = RequestFactory().get('/media/x')
        request.user = self.user
        with self.settings(MEDIA_ROOT=str(self.media_root)):
            with self.assertRaises(Http404):
                servir_media(request, '..')

    def test_media_url_rechaza_traversal_codificado(self):
        with self.settings(MEDIA_ROOT=str(self.media_root), DEBUG=False):
            self.assertEqual(
                self.client.get('/media/%2e%2e/secreto.txt').status_code, 404
            )
            self.assertEqual(
                self.client.get('/media/..%2Fmedia-evil%2Fsecreto.txt').status_code, 404
            )
            self.assertEqual(self.client.get('/media/foto.txt').status_code, 200)

    @unittest.skipUnless(os.name == 'posix', 'symlinks not portable')
    def test_media_rechaza_symlink_fuera_del_root(self):
        (self.media_root / 'link.txt').symlink_to(self.tmp / 'secreto.txt')
        request = RequestFactory().get('/media/x')
        request.user = self.user
        with self.settings(MEDIA_ROOT=str(self.media_root)):
            with self.assertRaises(Http404):
                servir_media(request, 'link.txt')

    def test_estado_minusculas_o_vacio(self):
        orden = self._orden()
        response = self.client.post(
            reverse('detalle_orden', args=[orden.id]),
            data={'estado': 'completado'},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['errors'], ['Estado inválido: completado'])

        response = self.client.post(
            reverse('detalle_orden', args=[orden.id]),
            data={'estado': ''},
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 200)
        orden.refresh_from_db()
        self.assertEqual(orden.estado, 'REPARACION')

    def test_no_staff_no_accede_a_registro_get(self):
        normal = User.objects.create_user(username='comun', password='clave12345')
        self.client.force_login(normal)
        self.assertEqual(self.client.get(reverse('registro')).status_code, 302)