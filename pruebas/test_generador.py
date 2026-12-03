"""Pruebas del generador automático de horarios)."""
import tempfile
import unittest
from datetime import time as T
from pathlib import Path
from datos.escenario_generador_demo import crear_escenario_generador
from modelos.horarios.horario import Horario
from servicios.aplicador_propuesta import AplicadorPropuesta, PropuestaNoAplicable
from modelos.usuarios.estudiante import Estudiante
from persistencia import AlmacenJSON
from servicios.consulta_horarios import ConsultaHorarios
from servicios.datos_horario import ConstructorHorarioExportable
from servicios.exportacion_horarios import ServicioExportacion
from servicios.exportadores import exportadores_por_defecto
from servicios.fachada_matricula import FachadaMatricula
from servicios.servicio_generacion import ServicioGeneracion
from servicios.generador_horarios import (
    ConfiguracionGenerador,
    dividir_en_bloques,
    tareas_de_paralelo,
)
from servicios.propuesta_horario import (
    BloquePropuesto,
    PropuestaHorario,
    ResultadoGeneracion,
    minutos_de_huecos,
)

from servicios.gestor_horarios import GestorHorarios
from servicios.generador_horarios import (
    ConfiguracionGenerador,
    GeneradorHorarios,
    dividir_en_bloques,
    tareas_de_paralelo,
)


def bloque(paralelo="A", asignatura="POO-101", docente=1, dia="LUNES",
           inicio=T(7), fin=T(9), aula="T-101", tipo="TEORIA"):
    return BloquePropuesto(paralelo, asignatura, docente, dia, inicio, fin, aula, tipo)


class TestPropuestaHorario(unittest.TestCase):
    def test_duracion_del_bloque_en_minutos(self):
        self.assertEqual(bloque(inicio=T(7, 30), fin=T(9)).duracion, 90)

    def test_huecos_entre_clases_del_mismo_paralelo_y_dia(self):
        bloques = [bloque(inicio=T(7), fin=T(9)), bloque(inicio=T(10), fin=T(12))]
        self.assertEqual(minutos_de_huecos(bloques), 60)

    def test_clases_contiguas_no_tienen_huecos(self):
        bloques = [bloque(inicio=T(7), fin=T(9)), bloque(inicio=T(9), fin=T(11))]
        self.assertEqual(minutos_de_huecos(bloques), 0)

    def test_huecos_no_se_mezclan_entre_paralelos_ni_dias(self):
        bloques = [
            bloque(paralelo="A", inicio=T(7), fin=T(9)),
            bloque(paralelo="B", inicio=T(11), fin=T(13)),
            bloque(paralelo="A", dia="MARTES", inicio=T(11), fin=T(13)),
        ]
        self.assertEqual(minutos_de_huecos(bloques), 0)

    def test_propuesta_expone_huecos_bloques_y_docentes(self):
        propuesta = PropuestaHorario((
            bloque(inicio=T(7), fin=T(9)),
            bloque(asignatura="BD-101", docente=2, inicio=T(10), fin=T(12)),
            bloque(paralelo="B", inicio=T(7), fin=T(9)),
        ))
        self.assertEqual(len(propuesta), 3)
        self.assertEqual(propuesta.huecos_minutos, 60)
        self.assertEqual(len(propuesta.bloques_de("A")), 2)
        self.assertEqual(
            propuesta.docentes_por_asignacion(),
            {("A", "POO-101"): 1, ("A", "BD-101"): 2, ("B", "POO-101"): 1},
        )

    def test_propuesta_es_inmutable(self):
        propuesta = PropuestaHorario((bloque(),))
        with self.assertRaises(Exception):
            propuesta.bloques = ()

    def test_resultado_exitoso_y_fallido(self):
        ok = ResultadoGeneracion(PropuestaHorario((bloque(),)), "Propuesta completa.")
        fallo = ResultadoGeneracion(None, "Sin solución.", limite_alcanzado=True)
        self.assertTrue(ok.exito)
        self.assertFalse(fallo.exito)
        self.assertTrue(fallo.limite_alcanzado)

class TestEscenarioDemo(unittest.TestCase):
    def test_escenario_tiene_paralelos_sin_planificar_y_candidatos(self):
        esc = crear_escenario_generador()
        self.assertEqual(sorted(esc.paralelos), ["A", "B"])
        self.assertTrue(all(not p.asignaciones for p in esc.paralelos.values()))
        self.assertEqual({d.id for d in esc.candidatos_docente["POO-101"]}, {1, 3})
        self.assertEqual({d.id for d in esc.candidatos_docente["BD-101"]}, {2})
        self.assertEqual(len(esc.aulas), 7)
        self.assertEqual(esc.periodo.estado, "ABIERTO")

    def test_escenario_acepta_otros_paralelos(self):
        esc = crear_escenario_generador((("N", "NOCTURNA"),))
        self.assertEqual(esc.paralelos["N"].jornada, "NOCTURNA")

class TestDemanda(unittest.TestCase):
    def test_horas_se_reparten_en_bloques(self):
        self.assertEqual(dividir_en_bloques(2, 120), [120])
        self.assertEqual(dividir_en_bloques(3, 120), [120, 60])
        self.assertEqual(dividir_en_bloques(4, 120), [120, 120])
        self.assertEqual(dividir_en_bloques(0, 120), [])
        self.assertEqual(dividir_en_bloques(2, 60), [60, 60])

    def test_tareas_cubren_todas_las_horas_del_nivel(self):
        esc = crear_escenario_generador()
        tareas = tareas_de_paralelo(esc.paralelos["A"], 120)
        resumen = sorted((t.asignatura.codigo, t.tipo_sesion, t.minutos) for t in tareas)
        self.assertEqual(resumen, [
            ("BD-101", "TEORIA", 120),
            ("POO-101", "PRACTICA", 120),
            ("POO-101", "TEORIA", 120),
        ])

    def test_tareas_con_bloques_cortos(self):
        esc = crear_escenario_generador()
        tareas = tareas_de_paralelo(esc.paralelos["A"], 60)
        self.assertEqual(sum(t.minutos for t in tareas), 6 * 60)
        self.assertEqual(len(tareas), 6)

    def test_configuracion_valida_y_rechazos(self):
        self.assertEqual(ConfiguracionGenerador().duracion_bloque_min, 120)
        casos = [
            {"duracion_bloque_min": 0},
            {"paso_min": 45},
            {"paso_min": 60, "duracion_bloque_min": 90},
            {"limite_nodos": -1},
            {"limite_segundos": 0},
            {"paso_min": True},
        ]
        for kwargs in casos:
            with self.subTest(kwargs), self.assertRaises(ValueError):
                ConfiguracionGenerador(**kwargs)

def instantanea(esc):
    """Estado observable del sistema, para comprobar que generar no cambia nada."""
    return {
        "reservas": {a.codigo_aula: [h.id_horario for h in a.reservas] for a in esc.aulas},
        "paralelos": {p.codigo: len(p.asignaciones) for p in esc.periodo.paralelos},
        "docentes": {d.id: len(d.asignaciones) for d in esc.docentes.values()},
        "ids": dict(esc.sistema.siguientes_ids),
    }


def generador(esc, **config):
    return GeneradorHorarios(
        esc.periodo, esc.aulas, esc.candidatos_docente,
        configuracion=ConfiguracionGenerador(**config) if config else None,
    )


class TestGeneracionValida(unittest.TestCase):
    def setUp(self):
        self.esc = crear_escenario_generador()

    def test_genera_propuesta_completa_para_todos_los_paralelos(self):
        resultado = generador(self.esc).generar()
        self.assertTrue(resultado.exito, resultado.motivo)
        for codigo in ("A", "B"):
            minutos = {}
            for b in resultado.propuesta.bloques_de(codigo):
                clave = (b.codigo_asignatura, b.tipo_sesion)
                minutos[clave] = minutos.get(clave, 0) + b.duracion
            self.assertEqual(minutos, {
                ("POO-101", "TEORIA"): 120,
                ("POO-101", "PRACTICA"): 120,
                ("BD-101", "TEORIA"): 120,
            })

    def test_la_ejecucion_es_reproducible(self):
        primera = generador(self.esc).generar().propuesta
        segunda = generador(self.esc).generar().propuesta
        self.assertEqual(primera, segunda)

    def test_no_hay_cruces_de_docente_aula_ni_paralelo(self):
        bloques = generador(self.esc).generar().propuesta.bloques
        for i, a in enumerate(bloques):
            for b in bloques[i + 1:]:
                if a.dia != b.dia or not (a.hora_inicio < b.hora_fin and b.hora_inicio < a.hora_fin):
                    continue
                self.assertNotEqual(a.id_docente, b.id_docente)
                self.assertNotEqual(a.codigo_aula, b.codigo_aula)
                self.assertNotEqual(a.codigo_paralelo, b.codigo_paralelo)

    def test_respeta_jornada_aforo_equipos_y_docente_habilitado(self):
        bloques = generador(self.esc).generar().propuesta.bloques
        for b in bloques:
            self.assertGreaterEqual(b.hora_inicio, T(7))
            self.assertLessEqual(b.hora_fin, T(13))
            self.assertNotIn(b.codigo_aula, ("T-102", "T-103", "LAB-2")
                             if b.codigo_asignatura == "POO-101" else ("T-102",))
            self.assertIn(b.id_docente, (1, 2))
            if b.tipo_sesion == "PRACTICA":
                self.assertEqual(b.codigo_aula, "LAB-1")

    def test_generar_no_modifica_el_sistema(self):
        antes = instantanea(self.esc)
        self.assertTrue(generador(self.esc).generar().exito)
        self.assertEqual(instantanea(self.esc), antes)

    def test_respeta_el_horario_vigente_de_otros_paralelos(self):
        esc = crear_escenario_generador((("A", "MATUTINA"), ("B", "MATUTINA")))
        gestor = GestorHorarios(esc.periodo, esc.sistema.aulas)
        asignacion = gestor.crear_asignacion(
            esc.sistema.nuevo_id("asignacion"), esc.docentes[2],
            esc.paralelos["A"].nivel.buscar_asignatura("BD-101"), esc.paralelos["A"])
        gestor.crear_horario(esc.sistema.nuevo_id("horario"), asignacion, "LUNES", T(7), T(9),
                             esc.sistema.aulas["T-101"], "TEORIA")
        resultado = generador(esc).generar()
        self.assertTrue(resultado.exito, resultado.motivo)
        self.assertEqual(resultado.paralelos_omitidos, ("A",))
        self.assertEqual(resultado.propuesta.bloques_de("A"), ())
        for b in resultado.propuesta.bloques:
            if b.dia == "LUNES" and b.hora_inicio < T(9):
                self.assertNotEqual(b.codigo_aula, "T-101")
                self.assertNotEqual(b.id_docente, 2)


class TestFalloSeguro(unittest.TestCase):
    def test_sin_disponibilidad_informa_el_motivo_y_no_cambia_nada(self):
        esc = crear_escenario_generador()
        esc.docentes[1]._disponibilidades.clear()
        antes = instantanea(esc)
        resultado = generador(esc).generar()
        self.assertFalse(resultado.exito)
        self.assertIsNone(resultado.propuesta)
        self.assertIn("POO-101", resultado.motivo)
        self.assertIn("no está disponible", resultado.motivo)
        self.assertEqual(instantanea(esc), antes)

    def test_sin_laboratorio_con_pc_no_hay_propuesta(self):
        esc = crear_escenario_generador()
        del esc.sistema.aulas["LAB-1"]
        resultado = generador(esc).generar()
        self.assertFalse(resultado.exito)
        self.assertIn("PRACTICA", resultado.motivo)

    def test_limite_de_busqueda_se_informa(self):
        esc = crear_escenario_generador()
        resultado = generador(esc, limite_nodos=2).generar()
        self.assertFalse(resultado.exito)
        self.assertTrue(resultado.limite_alcanzado)
        self.assertIn("límite de búsqueda", resultado.motivo)

    def test_docente_sin_horas_suficientes(self):
        esc = crear_escenario_generador()
        esc.docentes[1].max_horas_semanales = 5   # dos paralelos de POO necesitan 8
        resultado = generador(esc).generar()
        self.assertFalse(resultado.exito)
        self.assertIn("máximo semanal", resultado.motivo)

    def test_falta_matriz_de_candidatos(self):
        esc = crear_escenario_generador()
        esc.candidatos_docente["BD-101"] = ()
        resultado = generador(esc).generar()
        self.assertFalse(resultado.exito)
        self.assertIn("BD-101", resultado.motivo)

    def test_periodo_cerrado(self):
        esc = crear_escenario_generador()
        esc.periodo.cerrar_periodo()
        self.assertIn("ABIERTO", generador(esc).generar().motivo)

    def test_periodo_sin_paralelos(self):
        esc = crear_escenario_generador(())
        self.assertFalse(generador(esc).generar().exito)

    def test_el_generador_rechaza_periodo_nulo(self):
        with self.assertRaises(ValueError):
            GeneradorHorarios(None, [], {})

class TestHeuristicaDeHuecos(unittest.TestCase):
    def _escenario_con_lunes_limitado(self):
        """Dra. Mora solo puede el lunes de 11 a 13 y el Ing. Ruiz de 7 a 9; el martes ambos 7-13."""
        esc = crear_escenario_generador((("A", "MATUTINA"),))
        for docente, (inicio, fin) in ((esc.docentes[1], (11, 13)), (esc.docentes[2], (7, 9))):
            docente._disponibilidades.clear()
            docente.agregar_disponibilidad("LUNES", T(inicio), T(fin))
            docente.agregar_disponibilidad("MARTES", T(7), T(13))
        return esc

    def test_la_heuristica_reduce_huecos_frente_al_orden_natural(self):
        esc = self._escenario_con_lunes_limitado()
        natural = generador(esc, minimizar_huecos=False).generar()
        compacto = generador(esc).generar()
        self.assertTrue(natural.exito and compacto.exito)
        self.assertEqual(natural.propuesta.huecos_minutos, 120)
        self.assertEqual(compacto.propuesta.huecos_minutos, 0)

    def test_la_propuesta_compacta_sigue_siendo_valida_y_completa(self):
        esc = self._escenario_con_lunes_limitado()
        propuesta = generador(esc).generar().propuesta
        self.assertEqual(sum(b.duracion for b in propuesta.bloques), 6 * 60)
        self.assertEqual(len(propuesta.docentes_por_asignacion()), 2)

    def test_el_motivo_explica_que_es_una_heuristica(self):
        compacto = generador(crear_escenario_generador()).generar()
        natural = generador(crear_escenario_generador(), minimizar_huecos=False).generar()
        self.assertIn("heurística", compacto.motivo)
        self.assertIn("no una prueba", compacto.motivo)
        self.assertNotIn("heurística", natural.motivo)

    def test_en_el_escenario_base_el_horario_queda_compacto(self):
        self.assertEqual(generador(crear_escenario_generador()).generar().propuesta.huecos_minutos, 0)

    def test_minimizar_huecos_debe_ser_booleano(self):
        with self.assertRaises(ValueError):
            ConfiguracionGenerador(minimizar_huecos="si")

def aplicador(esc):
    gestor = GestorHorarios(esc.periodo, esc.sistema.aulas)
    return gestor, AplicadorPropuesta(gestor, esc.docentes, esc.sistema.nuevo_id)


class TestAplicadorPropuesta(unittest.TestCase):
    def setUp(self):
        self.esc = crear_escenario_generador()
        self.propuesta = generador(self.esc).generar().propuesta

    def test_aplicar_crea_un_plan_completo_y_valido(self):
        gestor, aplicar = aplicador(self.esc)
        creadas = aplicar.aplicar(self.propuesta)
        self.assertEqual(len(creadas), 4)
        self.assertEqual(gestor.validar_planificacion(), [])
        reservas = sum(len(a.reservas) for a in self.esc.aulas)
        self.assertEqual(reservas, len(self.propuesta))
        for paralelo in self.esc.paralelos.values():
            self.assertEqual(len(paralelo.asignaciones), 2)
        self.assertEqual(len(self.esc.docentes[1].asignaciones), 2)
        self.assertEqual(len(self.esc.docentes[2].asignaciones), 2)

    def test_lo_aplicado_coincide_con_lo_propuesto(self):
        _, aplicar = aplicador(self.esc)
        aplicar.aplicar(self.propuesta)
        aplicado = {
            (a.paralelo.codigo, a.asignatura.codigo, h.dia, h.hora_inicio, h.hora_fin,
             h.aula.codigo_aula, h.tipo_sesion)
            for p in self.esc.periodo.paralelos for a in p.asignaciones for h in a.horarios
        }
        propuesto = {(b.codigo_paralelo, b.codigo_asignatura, b.dia, b.hora_inicio, b.hora_fin,
                      b.codigo_aula, b.tipo_sesion) for b in self.propuesta.bloques}
        self.assertEqual(aplicado, propuesto)

    def test_si_un_bloque_falla_se_revierte_todo(self):
        # Alguien ocupa T-101 el lunes después de generar: el último bloque que la use fallará.
        T101 = self.esc.sistema.aulas["T-101"]
        ocupacion = Horario(900, "LUNES", T(7), T(13), T101, "TEORIA")
        T101.reservar(ocupacion)
        self.assertTrue(any(b.codigo_aula == "T-101" and b.dia == "LUNES" for b in self.propuesta.bloques))
        antes = instantanea(self.esc)
        _, aplicar = aplicador(self.esc)
        with self.assertRaises(PropuestaNoAplicable) as contexto:
            aplicar.aplicar(self.propuesta)
        self.assertIn("intacta", str(contexto.exception))
        despues = instantanea(self.esc)
        despues["ids"] = antes["ids"]          # los IDs consumidos no se reutilizan
        self.assertEqual(despues, antes)
        self.assertEqual(T101.reservas, [ocupacion])

    def test_periodo_cerrado_antes_de_aplicar(self):
        self.esc.periodo.cerrar_periodo()
        antes = instantanea(self.esc)
        _, aplicar = aplicador(self.esc)
        with self.assertRaises(PropuestaNoAplicable):
            aplicar.aplicar(self.propuesta)
        self.assertEqual(instantanea(self.esc), antes)

    def test_aplicar_dos_veces_no_duplica(self):
        _, aplicar = aplicador(self.esc)
        aplicar.aplicar(self.propuesta)
        antes = instantanea(self.esc)
        with self.assertRaises(PropuestaNoAplicable):
            aplicar.aplicar(self.propuesta)
        despues = instantanea(self.esc)
        despues["ids"] = antes["ids"]
        self.assertEqual(despues, antes)

    def test_rechaza_propuestas_vacias_o_con_referencias_inexistentes(self):
        _, aplicar = aplicador(self.esc)
        with self.assertRaises(PropuestaNoAplicable):
            aplicar.aplicar(PropuestaHorario(()))
        with self.assertRaises(PropuestaNoAplicable):
            aplicar.aplicar(None)
        fantasma = PropuestaHorario((BloquePropuesto(
            "Z", "POO-101", 1, "LUNES", T(7), T(9), "T-101", "TEORIA"),))
        with self.assertRaises(PropuestaNoAplicable):
            aplicar.aplicar(fantasma)
        sin_aula = PropuestaHorario((BloquePropuesto(
            "A", "POO-101", 1, "LUNES", T(7), T(9), "NO-EXISTE", "TEORIA"),))
        with self.assertRaises(PropuestaNoAplicable):
            aplicar.aplicar(sin_aula)

    def test_gestor_elimina_asignacion_sin_bloques(self):
        gestor, _ = aplicador(self.esc)
        asignacion = gestor.crear_asignacion(
            self.esc.sistema.nuevo_id("asignacion"), self.esc.docentes[2],
            self.esc.paralelos["A"].nivel.buscar_asignatura("BD-101"), self.esc.paralelos["A"])
        gestor.eliminar_asignacion(asignacion)
        self.assertEqual(self.esc.paralelos["A"].asignaciones, [])
        self.assertEqual(self.esc.docentes[2].asignaciones, [])
        with self.assertRaises(ValueError):
            gestor.eliminar_asignacion(asignacion)

class TestServicioGeneracion(unittest.TestCase):
    def setUp(self):
        self.esc = crear_escenario_generador()
        self.servicio = ServicioGeneracion(self.esc.sistema, self.esc.candidatos_docente)

    def test_generar_deja_pendiente_sin_cambiar_el_sistema(self):
        antes = instantanea(self.esc)
        resultado = self.servicio.generar()
        self.assertTrue(resultado.exito)
        self.assertIs(self.servicio.pendiente, resultado.propuesta)
        self.assertEqual(instantanea(self.esc), antes)

    def test_aceptar_aplica_y_limpia_lo_pendiente(self):
        self.servicio.generar()
        creadas = self.servicio.aceptar()
        self.assertEqual(len(creadas), 4)
        self.assertIsNone(self.servicio.pendiente)
        self.assertTrue(all(len(p.asignaciones) == 2 for p in self.esc.periodo.paralelos))

    def test_descartar_no_cambia_nada(self):
        antes = instantanea(self.esc)
        self.servicio.generar()
        self.servicio.descartar()
        self.assertIsNone(self.servicio.pendiente)
        self.assertEqual(instantanea(self.esc), antes)
        with self.assertRaises(PropuestaNoAplicable):
            self.servicio.aceptar()

    def test_un_fallo_de_generacion_no_deja_propuesta_pendiente(self):
        self.servicio.generar()
        self.esc.docentes[1]._disponibilidades.clear()
        resultado = self.servicio.generar()
        self.assertFalse(resultado.exito)
        self.assertIsNone(self.servicio.pendiente)

    def test_requiere_periodo(self):
        from aplicacion import SistemaSCHOS
        with self.assertRaises(ValueError):
            ServicioGeneracion(SistemaSCHOS(), {})


class TestRecorridoIntegrado(unittest.TestCase):
    """Generar, aceptar, matricular, guardar, cargar, consultar y exportar."""

    def test_recorrido_completo_no_pierde_ni_duplica_relaciones(self):
        esc = crear_escenario_generador()
        sistema = esc.sistema
        servicio = ServicioGeneracion(sistema, esc.candidatos_docente)
        self.assertTrue(servicio.generar().exito)
        servicio.aceptar()

        ana = Estudiante(sistema.nuevo_id("usuario"), "Ana Pérez", "ana@uleam.edu.ec", "1311111111", "Software")
        sistema.registrar_usuario(ana)
        FachadaMatricula(sistema).matricular(ana.id, "A")
        antes = ConstructorHorarioExportable(esc.periodo).construir()

        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "schos.json"
            AlmacenJSON(ruta).guardar(sistema)
            recuperado = AlmacenJSON(ruta).cargar()

            periodo = recuperado.periodo
            despues = ConstructorHorarioExportable(periodo).construir()
            self.assertEqual(despues.total_bloques, antes.total_bloques)
            self.assertEqual(
                [(p.codigo, p.bloques) for p in despues.paralelos],
                [(p.codigo, p.bloques) for p in antes.paralelos],
            )
            self.assertEqual(
                GestorHorarios(periodo, recuperado.aulas).validar_planificacion(), [])

            paralelo_a = periodo.buscar_paralelo("A")
            self.assertEqual(paralelo_a.numero_estudiantes, 1)
            ana_recuperada = recuperado.usuarios[ana.id]
            self.assertEqual(len(ana_recuperada.matriculas), 1)
            self.assertEqual(ConsultaHorarios(periodo).por_estudiante(ana_recuperada).contar_bloques(), 3)
            for docente_id in (1, 2):
                self.assertEqual(len(recuperado.usuarios[docente_id].asignaciones), 2)

            servicio_exportacion = ServicioExportacion(
                _Proveedor(periodo), exportadores_por_defecto())
            for formato in ("pdf", "png"):
                archivo = servicio_exportacion.exportar(formato, Path(carpeta) / "horario")
                self.assertTrue(archivo.exists() and archivo.stat().st_size > 0, formato)

    def test_un_fallo_de_generacion_conserva_el_plan_aceptado_antes(self):
        esc = crear_escenario_generador()
        servicio = ServicioGeneracion(esc.sistema, esc.candidatos_docente)
        servicio.generar()
        servicio.aceptar()
        antes = instantanea(esc)
        resultado = servicio.generar()
        self.assertFalse(resultado.exito)           # todos los paralelos ya están planificados
        self.assertEqual(resultado.paralelos_omitidos, ("A", "B"))
        self.assertEqual(instantanea(esc), antes)


class _Proveedor:
    def __init__(self, periodo):
        self._periodo = periodo

    def obtener(self):
        return ConstructorHorarioExportable(self._periodo).construir()


if __name__ == "__main__":
    unittest.main()