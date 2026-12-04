"""Pruebas de periodos: carga inicial, cambio, inhabilitar/habilitar y borrado individual de bloques."""

import tempfile
import unittest
from datetime import date
from pathlib import Path

from datos.escenario_generador_demo import crear_escenario_generador
from modelos.academico.periodo_academico import PeriodoAcademico
from persistencia import AlmacenJSON
from servicios.gestor_horarios import GestorHorarios
from servicios.servicio_generacion import ServicioGeneracion
from servicios.servicio_periodos import ServicioPeriodos


def _generar_horario(sistema):
    for codigo, ids in sistema.candidatos_docente.items():
        sistema.establecer_candidatos_docente(codigo, ids)
    candidatos = {
        codigo: tuple(sistema.usuarios[i] for i in ids)
        for codigo, ids in sistema.candidatos_docente.items()
    }
    servicio = ServicioGeneracion(sistema, candidatos)
    resultado = servicio.generar()
    assert resultado.exito, resultado.motivo
    servicio.aceptar()


def _bloques(sistema):
    return {
        h.id_horario: (a.id_asignacion, h.dia, h.hora_inicio, h.hora_fin, h.aula.codigo_aula)
        for p in sistema.periodo.paralelos
        for a in p.asignaciones
        for h in a.horarios
    }


class BasePeriodos(unittest.TestCase):
    """Periodo 2026-2 (inicio 2026-11-01) con horario generado y periodo 2027-1 (más reciente)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.almacen = AlmacenJSON(Path(self._tmp.name) / "schos.json")
        self.servicio = ServicioPeriodos(self.almacen)

        escenario = crear_escenario_generador()
        for codigo, docentes in escenario.candidatos_docente.items():
            escenario.sistema.establecer_candidatos_docente(codigo, [d.id for d in docentes])
        _generar_horario(escenario.sistema)
        self.almacen.guardar(escenario.sistema)
        self.bloques_2026 = _bloques(escenario.sistema)

        # Segundo periodo: se inhabilita el primero para poder crear otro y se vuelve a habilitar.
        sistema = self.servicio.inhabilitar(escenario.sistema, "preparación")
        self.assertIsNone(sistema.periodo)
        nuevo = PeriodoAcademico("2027-1", "Periodo 2027-1", date(2027, 4, 1), date(2027, 7, 30))
        nuevo.abrir_periodo()
        sistema.establecer_periodo(nuevo)
        self.sistema = self.servicio.habilitar(sistema, "2026-2")


class TestCargaInicial(BasePeriodos):
    def test_carga_el_periodo_mas_reciente(self):
        self.assertEqual(self.almacen.cargar().periodo.codigo, "2027-1")
        self.assertEqual(self.servicio.mas_reciente()["codigo"], "2027-1")

    def test_ignora_el_mas_reciente_si_esta_inhabilitado(self):
        sistema = self.servicio.inhabilitar(self.sistema, "prueba")
        self.assertEqual(sistema.periodo.codigo, "2026-2")
        self.assertEqual(self.almacen.cargar().periodo.codigo, "2026-2")

    def test_sin_periodos_disponibles_inicia_sin_periodo_activo(self):
        sistema = self.servicio.inhabilitar(self.sistema)
        sistema = self.servicio.inhabilitar(sistema)
        self.assertIsNone(sistema.periodo)
        self.assertIsNone(self.almacen.cargar().periodo)


class TestCambioDePeriodo(BasePeriodos):
    def test_cambiar_conserva_los_datos_de_cada_periodo(self):
        sistema = self.servicio.cambiar(self.sistema, "2026-2")
        self.assertEqual(sistema.periodo.codigo, "2026-2")
        self.assertEqual(_bloques(sistema), self.bloques_2026)
        sistema = self.servicio.cambiar(sistema, "2027-1")
        self.assertEqual(sistema.periodo.codigo, "2027-1")
        self.assertEqual(_bloques(sistema), {})

    def test_cambiar_no_reescribe_otros_periodos(self):
        ruta_2026 = self.almacen.carpeta / "periodos" / "Periodo-2026-2.json"
        antes = ruta_2026.read_bytes()
        self.servicio.cambiar(self.sistema, "2027-1")  # ya activo: sin cambios
        self.almacen.guardar(self.sistema)
        self.assertEqual(ruta_2026.read_bytes(), antes)

    def test_no_se_puede_seleccionar_un_periodo_inhabilitado(self):
        sistema = self.servicio.inhabilitar(self.sistema)  # inhabilita 2027-1
        with self.assertRaises(ValueError):
            self.servicio.cambiar(sistema, "2027-1")

    def test_periodo_inexistente(self):
        with self.assertRaises(ValueError):
            self.servicio.cambiar(self.sistema, "NO-EXISTE")


class TestHabilitarPeriodos(BasePeriodos):
    def test_habilitar_devuelve_el_periodo_a_la_lista_seleccionable(self):
        sistema = self.servicio.inhabilitar(self.sistema, "cierre")
        self.assertEqual([p["codigo"] for p in self.servicio.inhabilitados()], ["2027-1"])
        sistema = self.servicio.habilitar(sistema, "2027-1")
        self.assertEqual(self.servicio.inhabilitados(), [])
        self.assertEqual(sistema.periodo.codigo, "2026-2")  # sigue el activo
        sistema = self.servicio.cambiar(sistema, "2027-1")
        self.assertEqual(sistema.periodo.codigo, "2027-1")
        self.assertEqual(sistema.periodo.estado, PeriodoAcademico.ABIERTO)

    def test_habilitar_con_activar_lo_carga_con_sus_datos(self):
        sistema = self.servicio.inhabilitar(self.sistema)          # 2027-1 inhabilitado
        sistema = self.servicio.inhabilitar(sistema)               # 2026-2 inhabilitado
        self.assertIsNone(sistema.periodo)
        sistema = self.servicio.habilitar(sistema, "2026-2", activar=True)
        self.assertEqual(sistema.periodo.codigo, "2026-2")
        self.assertEqual(_bloques(sistema), self.bloques_2026)

    def test_habilitar_sin_periodo_activo_carga_el_mas_reciente_disponible(self):
        sistema = self.servicio.inhabilitar(self.sistema)
        sistema = self.servicio.inhabilitar(sistema)
        sistema = self.servicio.habilitar(sistema, "2026-2")
        self.assertEqual(sistema.periodo.codigo, "2026-2")

    def test_habilitar_un_periodo_no_inhabilitado_falla(self):
        with self.assertRaises(ValueError):
            self.servicio.habilitar(self.sistema, "2026-2")
        with self.assertRaises(ValueError):
            self.servicio.habilitar(self.sistema, "NO-EXISTE")

    def test_inhabilitar_dos_veces_falla_en_el_almacen(self):
        self.almacen.inhabilitar_periodo("2027-1", "x")
        with self.assertRaises(ValueError):
            self.almacen.inhabilitar_periodo("2027-1")
        with self.assertRaises(ValueError):
            self.almacen.habilitar_periodo("NO-EXISTE")

    def test_inhabilitar_sin_periodo_activo_falla(self):
        sistema = self.servicio.inhabilitar(self.sistema)
        sistema = self.servicio.inhabilitar(sistema)
        with self.assertRaises(ValueError):
            self.servicio.inhabilitar(sistema)

    def test_ids_no_se_reutilizan_al_alternar_periodos(self):
        sistema = self.servicio.cambiar(self.sistema, "2026-2")
        id_horario = sistema.nuevo_id("horario")
        self.assertGreater(id_horario, max(self.bloques_2026))


class TestEliminarBloqueIndividual(BasePeriodos):
    def test_eliminar_un_bloque_no_afecta_a_los_demas(self):
        sistema = self.servicio.cambiar(self.sistema, "2026-2")
        gestor = GestorHorarios(sistema.periodo, sistema.aulas)
        antes = _bloques(sistema)
        asignacion, horario = next(
            (a, h) for p in sistema.periodo.paralelos for a in p.asignaciones for h in a.horarios
        )
        aula = horario.aula
        reservas = len(aula.reservas)
        id_eliminado = horario.id_horario

        gestor.eliminar_horario(asignacion, horario)

        despues = _bloques(sistema)
        self.assertNotIn(id_eliminado, despues)
        self.assertEqual(despues, {k: v for k, v in antes.items() if k != id_eliminado})
        self.assertEqual(len(aula.reservas), reservas - 1)

        self.almacen.guardar(sistema)
        recargado = self.almacen.cargar("2026-2")
        self.assertEqual(_bloques(recargado), despues)

    def test_eliminar_en_otro_periodo_no_modifica_el_actual(self):
        sistema = self.servicio.cambiar(self.sistema, "2026-2")
        gestor = GestorHorarios(sistema.periodo, sistema.aulas)
        asignacion, horario = next(
            (a, h) for p in sistema.periodo.paralelos for a in p.asignaciones for h in a.horarios
        )
        gestor.eliminar_horario(asignacion, horario)
        sistema = self.servicio.cambiar(sistema, "2027-1")
        self.assertEqual(_bloques(sistema), {})
        sistema = self.servicio.cambiar(sistema, "2026-2")
        self.assertEqual(len(_bloques(sistema)), len(self.bloques_2026) - 1)


if __name__ == "__main__":
    unittest.main()
