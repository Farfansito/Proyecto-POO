"""Restricciones físicas de aulas y rechazos sin efectos (responsabilidad de Aníbal)."""
import unittest
from datetime import time as T
from unittest.mock import patch

from modelos.academico.asignatura import Asignatura
from modelos.aulas.auditorio import Auditorio
from modelos.aulas.equipos import equipos_faltantes, normalizar_equipo, separar_descripcion
from modelos.aulas.sala_sustentacion import SalaSustentacion
from modelos.horarios.horario import Horario
from pruebas.escenarios import Escenario
from servicios.reglas_bloque import ReglaBloque, reglas_estandar
from servicios.validador_bloques import ValidadorBloques


class BaseRestricciones(unittest.TestCase):
    def setUp(self):
        self.e = Escenario()

    def crear(self, id_, asignacion, dia, ini, fin, aula, tipo):
        return self.e.gestor.crear_horario(id_, asignacion, dia, ini, fin, aula, tipo)

    def assertRechazo(self, patron, id_, asignacion, dia, ini, fin, aula, tipo):
        """El intento falla con el motivo esperado y el sistema queda exactamente igual."""
        antes = self.e.instantanea()
        with self.assertRaisesRegex(ValueError, patron):
            self.crear(id_, asignacion, dia, ini, fin, aula, tipo)
        self.assertEqual(self.e.instantanea(), antes)


class TestAsignacionesValidas(BaseRestricciones):
    def test_bloque_valido_se_reserva_y_se_agrega(self):
        h = self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.teorica, "TEORIA")
        self.assertEqual(self.e.teorica.reservas, [h])
        self.assertEqual(self.e.asig_poo_a.horarios, [h])

    def test_practica_en_laboratorio_con_equipos(self):
        h = self.crear(1, self.e.asig_poo_a, "MARTES", T(8), T(10), self.e.lab, "PRACTICA")
        self.assertEqual(self.e.lab.reservas, [h])

    def test_aforo_justo_se_acepta(self):
        # el cupo es 30 y el laboratorio tiene capacidad 30
        self.crear(1, self.e.asig_poo_a, "MARTES", T(8), T(10), self.e.lab, "PRACTICA")

    def test_aula_habilitada_en_la_jornada(self):
        self.e.teorica.habilitar_jornadas("matutina", "VESPERTINA")
        self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.teorica, "TEORIA")

    def test_bloques_contiguos_en_la_misma_aula_se_aceptan(self):
        self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(9), self.e.teorica, "TEORIA")
        self.crear(2, self.e.asig_poo_a, "LUNES", T(9), T(10), self.e.teorica, "TEORIA")


class TestRechazosFisicos(BaseRestricciones):
    def test_1_aforo_insuficiente(self):
        self.assertRechazo("capacidad 20.*cupo del paralelo \\(30\\)", 1, self.e.asig_poo_a,
                           "LUNES", T(8), T(10), self.e.pequena, "TEORIA")

    def test_2_tipo_de_aula_inadecuado(self):
        # práctica en aula teórica, teoría en laboratorio y en auditorio/sala
        self.assertRechazo("no admite sesiones de PRACTICA", 1, self.e.asig_poo_a,
                           "LUNES", T(8), T(10), self.e.teorica, "PRACTICA")
        self.assertRechazo("no admite sesiones de TEORIA", 2, self.e.asig_poo_a,
                           "LUNES", T(8), T(10), self.e.lab, "TEORIA")
        self.assertRechazo("no admite", 3, self.e.asig_poo_a,
                           "LUNES", T(8), T(10), self.e.auditorio, "TEORIA")
        self.assertRechazo("no admite", 4, self.e.asig_poo_a,
                           "LUNES", T(8), T(10), self.e.sala, "TEORIA")

    def test_3_equipos_requeridos_ausentes(self):
        # la teoría de POO exige PROYECTOR
        self.assertRechazo("no dispone de los equipos requeridos.*PROYECTOR", 1, self.e.asig_poo_a,
                           "LUNES", T(8), T(10), self.e.sin_proyector, "TEORIA")
        # la práctica de POO exige PC y el laboratorio solo tiene impresoras 3D
        self.assertRechazo("equipos requeridos.*PC", 2, self.e.asig_poo_a,
                           "MARTES", T(8), T(10), self.e.lab_sin_pc, "PRACTICA")

    def test_3_laboratorio_sin_equipamiento_registrado(self):
        self.e.lab.equipamiento = ""
        self.assertRechazo("equipamiento", 1, self.e.asig_poo_a,
                           "MARTES", T(8), T(10), self.e.lab, "PRACTICA")

    def test_4_fuera_de_la_jornada_del_paralelo(self):
        # el paralelo A es matutino (07:00-13:00)
        self.assertRechazo("fuera de la jornada MATUTINA", 1, self.e.asig_poo_a,
                           "LUNES", T(13), T(15), self.e.teorica, "TEORIA")
        self.assertRechazo("fuera de la jornada MATUTINA", 2, self.e.asig_poo_a,
                           "LUNES", T(6), T(8), self.e.teorica, "TEORIA")

    def test_4_aula_no_habilitada_para_la_jornada(self):
        self.e.teorica.habilitar_jornadas("VESPERTINA")
        self.assertRechazo("no está habilitada para la jornada MATUTINA", 1, self.e.asig_poo_a,
                           "LUNES", T(8), T(10), self.e.teorica, "TEORIA")

    def test_5_docente_no_disponible(self):
        # el docente no tiene disponibilidad el miércoles
        self.assertRechazo("docente no está disponible", 1, self.e.asig_poo_a,
                           "MIERCOLES", T(8), T(10), self.e.teorica, "TEORIA")
        # ni fuera de su franja del lunes (07:00-18:00 cubre; el bloque debe caber completo)
        self.e.docente.agregar_disponibilidad("JUEVES", T(8), T(9))
        self.assertRechazo("docente no está disponible", 2, self.e.asig_poo_a,
                           "JUEVES", T(8), T(10), self.e.teorica, "TEORIA")

    def test_6_aula_ocupada_en_ese_horario(self):
        self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.teorica, "TEORIA")
        # otro paralelo y otro docente (sin cruces propios) piden la misma aula, solapado
        self.assertRechazo("aula T-101 está ocupada", 2, self.e.asig_bd_b,
                           "LUNES", T(9), T(11), self.e.teorica, "TEORIA")
        self.assertRechazo("aula T-101 está ocupada", 3, self.e.asig_bd_b,
                           "LUNES", T(8), T(10), self.e.teorica, "TEORIA")

    def test_6_aula_ocupada_no_impide_usar_otra_aula_ni_otra_franja(self):
        self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.teorica, "TEORIA")
        self.crear(2, self.e.asig_bd_b, "LUNES", T(8), T(9), self.e.sin_proyector, "TEORIA")   # otra aula
        self.crear(3, self.e.asig_bd_b, "LUNES", T(10), T(11), self.e.teorica, "TEORIA")       # contiguo

    def test_6_el_rechazo_por_ocupacion_no_altera_la_reserva_existente(self):
        h = self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.teorica, "TEORIA")
        with self.assertRaises(ValueError):
            self.crear(2, self.e.asig_bd_b, "LUNES", T(9), T(11), self.e.teorica, "TEORIA")
        self.assertEqual(self.e.teorica.reservas, [h])
        self.assertEqual(self.e.asig_bd_b.horarios, [])


class TestIntegridadAnteRechazos(BaseRestricciones):
    def test_rechazo_conserva_un_plan_ya_generado(self):
        self.e.poblar_horario_valido()
        antes = self.e.instantanea()
        intentos = [
            (self.e.pequena, "TEORIA", "LUNES", T(10), T(11)),         # aforo
            (self.e.teorica, "PRACTICA", "LUNES", T(10), T(11)),       # tipo
            (self.e.sin_proyector, "TEORIA", "LUNES", T(10), T(11)),   # equipo
            (self.e.teorica, "TEORIA", "LUNES", T(13), T(14)),         # jornada
            (self.e.teorica, "TEORIA", "VIERNES", T(8), T(9)),         # docente
        ]
        for n, (aula, tipo, dia, ini, fin) in enumerate(intentos, start=50):
            with self.subTest(aula=aula.codigo_aula, tipo=tipo, dia=dia):
                with self.assertRaises(ValueError):
                    self.crear(n, self.e.asig_poo_a, dia, ini, fin, aula, tipo)
                self.assertEqual(self.e.instantanea(), antes)

    def test_la_validacion_ocurre_antes_de_reservar(self):
        with patch.object(type(self.e.sin_proyector), "reservar") as reservar:
            with self.assertRaises(ValueError):
                self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.sin_proyector, "TEORIA")
            reservar.assert_not_called()

    def test_rechazo_no_toca_la_disponibilidad_del_docente(self):
        antes = [(x.dia, x.hora_inicio, x.hora_fin) for x in self.e.docente.disponibilidades]
        with self.assertRaises(ValueError):
            self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.pequena, "TEORIA")
        despues = [(x.dia, x.hora_inicio, x.hora_fin) for x in self.e.docente.disponibilidades]
        self.assertEqual(antes, despues)
        # y el docente sigue pudiendo recibir esa misma franja en un aula válida
        self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.teorica, "TEORIA")

    def test_modificacion_invalida_conserva_el_bloque_original(self):
        h = self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.teorica, "TEORIA")
        antes = self.e.instantanea()
        for aula, tipo in ((self.e.pequena, "TEORIA"), (self.e.sin_proyector, "TEORIA"),
                           (self.e.lab, "TEORIA")):
            with self.subTest(aula=aula.codigo_aula):
                with self.assertRaises(ValueError):
                    self.e.gestor.modificar_horario(self.e.asig_poo_a, h, "LUNES", T(8), T(10), aula, tipo)
                self.assertEqual(self.e.instantanea(), antes)
        self.assertEqual(self.e.teorica.reservas, [h])

    def test_rechazo_por_datos_invalidos_del_bloque_no_deja_rastro(self):
        antes = self.e.instantanea()
        with self.assertRaises(ValueError):
            self.crear(1, self.e.asig_poo_a, "LUNES", T(10), T(8), self.e.teorica, "TEORIA")
        with self.assertRaises(ValueError):
            self.crear(1, self.e.asig_poo_a, "DOMINGO", T(8), T(10), self.e.teorica, "TEORIA")
        self.assertEqual(self.e.instantanea(), antes)

    def test_la_validacion_previa_detecta_el_aula_ocupada_sin_reservar(self):
        """La regla AulaLibre rechaza antes de reservar (Aula.reservar es solo la segunda barrera)."""
        h = self.crear(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.teorica, "TEORIA")
        validador = ValidadorBloques(reglas_estandar(self.e.aulas))
        candidato = Horario(9, "LUNES", T(9), T(11), self.e.teorica, "TEORIA")
        antes = self.e.instantanea()
        with self.assertRaisesRegex(ValueError, "El aula T-101 está ocupada en ese intervalo"):
            validador.validar(self.e.asig_bd_b, candidato, [self.e.asig_poo_a, self.e.asig_bd_b])
        self.assertEqual(self.e.instantanea(), antes)
        self.assertEqual(self.e.teorica.reservas, [h])

    def test_el_validador_solo_comprueba_no_modifica(self):
        validador = ValidadorBloques(reglas_estandar(self.e.aulas))
        candidato = Horario(9, "LUNES", T(8), T(10), self.e.teorica, "TEORIA")
        antes = self.e.instantanea()
        validador.validar(self.e.asig_poo_a, candidato, [self.e.asig_poo_a])
        self.assertEqual(self.e.instantanea(), antes)


class TestModeloDeEquipos(unittest.TestCase):
    def test_equipos_por_tipo_de_aula(self):
        e = Escenario()
        self.assertEqual(e.teorica.equipos_disponibles(), {"PROYECTOR"})
        self.assertEqual(e.sin_proyector.equipos_disponibles(), frozenset())
        self.assertEqual(e.auditorio.equipos_disponibles(), {"PROYECTOR", "SONIDO"})
        self.assertEqual(e.sala.equipos_disponibles(), {"PROYECTOR"})
        con_grabacion = SalaSustentacion("S-2", 10, 0, True, True)
        self.assertEqual(con_grabacion.equipos_disponibles(), {"PROYECTOR", "GRABACION"})
        self.assertEqual(e.lab.equipos_disponibles(), {"PROYECTOR", "30 PCS", "OSCILOSCOPIOS"})

    def test_normalizacion_y_cobertura(self):
        self.assertEqual(normalizar_equipo("  Grabación "), "GRABACION")
        self.assertEqual(separar_descripcion("PCs; Proyector\nRouters"), {"PCS", "PROYECTOR", "ROUTERS"})
        self.assertEqual(equipos_faltantes(["PC", "SONIDO"], ["30 PCS", "PROYECTOR"]), ["SONIDO"])
        self.assertEqual(equipos_faltantes([], []), [])
        with self.assertRaises(ValueError):
            normalizar_equipo("   ")
        with self.assertRaises(TypeError):
            normalizar_equipo(3)

    def test_asignatura_equipos_requeridos(self):
        a = Asignatura("X-1", "X", 1, 1, 1, equipos_requeridos={"teoria": [" proyector ", "Proyector"]})
        self.assertEqual(a.equipos_para("TEORIA"), ("PROYECTOR",))
        self.assertEqual(a.equipos_para("PRACTICA"), ())
        self.assertEqual(Asignatura("X-2", "X", 1, 1, 1).equipos_para("TEORIA"), ())
        with self.assertRaises(ValueError):
            Asignatura("X-3", "X", 1, 1, 1, equipos_requeridos={"LABORATORIO": ["PC"]})
        with self.assertRaises(ValueError):
            Asignatura("X-4", "X", 1, 1, 1, equipos_requeridos=["PC"])
        with self.assertRaises(TypeError):
            Asignatura("X-5", "X", 1, 1, 1, equipos_requeridos={"TEORIA": "PC"})

    def test_jornadas_habilitadas_del_aula(self):
        e = Escenario()
        self.assertEqual(e.teorica.jornadas_habilitadas, {"MATUTINA", "VESPERTINA", "NOCTURNA"})
        e.teorica.habilitar_jornadas("nocturna")
        self.assertTrue(e.teorica.habilitada_para("NOCTURNA"))
        self.assertFalse(e.teorica.habilitada_para("MATUTINA"))
        with self.assertRaises(ValueError):
            e.teorica.habilitar_jornadas("MADRUGADA")
        with self.assertRaises(ValueError):
            e.teorica.habilitar_jornadas()
        self.assertTrue(e.teorica.habilitada_para("NOCTURNA"))  # el intento fallido no cambió nada


class TestExtensibilidad(BaseRestricciones):
    def test_una_regla_nueva_se_agrega_sin_modificar_el_validador(self):
        class SinPiso2(ReglaBloque):
            def verificar(self, contexto):
                if contexto.candidato.aula.piso == 2:
                    raise ValueError("No se usan aulas del piso 2.")

        validador = ValidadorBloques(reglas_estandar(self.e.aulas) + [SinPiso2()])
        sala = Horario(9, "LUNES", T(8), T(10), self.e.sala, "TEORIA")
        with self.assertRaisesRegex(ValueError, "no admite|piso 2"):
            validador.validar(self.e.asig_poo_a, sala, [self.e.asig_poo_a])

    def test_aula_de_tipo_nuevo_aporta_sus_propios_equipos(self):
        from modelos.aulas.aula import Aula

        class Taller(Aula):
            def tipo(self):
                return "TALLER"

            def admite(self, tipo_sesion):
                return tipo_sesion == "PRACTICA"

            def equipos_disponibles(self):
                return super().equipos_disponibles() | {"PC"}

        taller = Taller("TAL-1", 30, 0, True)
        self.e.sistema.registrar_aula(taller)
        gestor = type(self.e.gestor)(self.e.periodo, self.e.sistema.aulas)
        gestor.crear_horario(1, self.e.asig_poo_a, "MARTES", T(8), T(10), taller, "PRACTICA")
        self.assertEqual(len(taller.reservas), 1)


if __name__ == "__main__":
    unittest.main()
