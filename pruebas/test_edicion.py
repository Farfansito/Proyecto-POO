"""Pruebas de la edición de datos registrados (ServicioEdicion)."""
import tempfile
import unittest
from datetime import date, time as T
from pathlib import Path

from modelos.academico.asignatura import Asignatura
from modelos.aulas.creadores.catalogo_creadores import crear_catalogo_por_defecto
from modelos.usuarios.docente import Docente
from modelos.usuarios.estudiante import Estudiante
from persistencia import AlmacenJSON
from pruebas.escenarios import Escenario
from servicios.servicio_edicion import ServicioEdicion


class TestServicioEdicion(unittest.TestCase):
    def setUp(self):
        self.e = Escenario()
        self.e.poblar_horario_valido()
        self.sistema = self.e.sistema
        # La aplicación real registra asignaturas y niveles en el sistema; Escenario no.
        self.sistema.registrar_asignatura(self.e.poo)
        self.sistema.registrar_asignatura(self.e.bd)
        self.sistema.registrar_nivel(self.e.nivel)
        self.servicio = ServicioEdicion(self.sistema, crear_catalogo_por_defecto())

    def assertRechaza(self, fragmento, funcion, *args, **kwargs):
        """El cambio debe rechazarse con un ValueError que mencione ``fragmento``."""
        with self.assertRaises(ValueError) as ctx:
            funcion(*args, **kwargs)
        self.assertIn(fragmento, str(ctx.exception))

    # ------------------------------------------------------------- docentes
    def test_editar_docente(self):
        self.servicio.editar_docente(1, "Dra. Mora Vera", "mora.vera@uleam.edu.ec", "Sistemas", 18)
        d = self.e.docente
        self.assertEqual((d.nombre, d.correo, d.especialidad, d.max_horas_semanales),
                         ("Dra. Mora Vera", "mora.vera@uleam.edu.ec", "Sistemas", 18))

    def test_correo_duplicado_no_cambia_nada(self):
        with self.assertRaises(ValueError):
            self.servicio.editar_docente(1, "Otro", "ruiz@uleam.edu.ec", "POO", 20)
        self.assertEqual(self.e.docente.nombre, "Dra. Mora")

    def test_puede_conservar_su_propio_correo(self):
        self.servicio.editar_docente(1, "Otro nombre", "mora@uleam.edu.ec", "POO", 20)
        self.assertEqual(self.e.docente.nombre, "Otro nombre")

    def test_maximo_por_debajo_de_la_carga_se_revierte(self):
        # La Dra. Mora tiene POO (4 h) en el paralelo A.
        self.assertRechaza("máximo", self.servicio.editar_docente,
                           1, "Dra. Mora", "mora@uleam.edu.ec", "POO", 3)
        self.assertEqual(self.e.docente.max_horas_semanales, 20)

    def test_datos_invalidos_de_docente(self):
        for correo, especialidad, maximo in (("sinarroba", "POO", 20), ("a@b.com", "  ", 20), ("a@b.com", "POO", 0)):
            with self.assertRaises(ValueError):
                self.servicio.editar_docente(1, "Dra. Mora", correo, especialidad, maximo)
        self.assertEqual(self.e.docente.correo, "mora@uleam.edu.ec")

    def test_docente_inexistente(self):
        with self.assertRaises(ValueError):
            self.servicio.editar_docente(999, "X", "x@x.com", "Y", 5)

    # ---------------------------------------------------------- estudiantes
    def test_editar_estudiante(self):
        est = Estudiante(10, "Ana", "ana@uleam.edu.ec", "1313131313", "Software")
        self.sistema.registrar_usuario(est)
        self.servicio.editar_estudiante(10, "Ana Mora", "ana.mora@uleam.edu.ec", "1414141414", "TI")
        self.assertEqual((est.nombre, est.correo, est.cedula, est.carrera),
                         ("Ana Mora", "ana.mora@uleam.edu.ec", "1414141414", "TI"))
        with self.assertRaises(ValueError):
            self.servicio.editar_estudiante(10, "Ana", "ana@uleam.edu.ec", "123", "TI")
        self.assertEqual(est.cedula, "1414141414")

    # ---------------------------------------------------------------- aulas
    def test_editar_aula_libre(self):
        self.servicio.editar_aula("T-102", 25, 3, False)
        aula = self.e.pequena
        self.assertEqual((aula.capacidad, aula.piso, aula.tiene_proyector), (25, 3, False))

    def test_capacidad_menor_al_cupo_se_revierte(self):
        with self.assertRaises(ValueError) as ctx:
            self.servicio.editar_aula("T-101", 20, 1, True)  # el paralelo A tiene cupo 30
        self.assertIn("cupo", str(ctx.exception))
        self.assertEqual(self.e.teorica.capacidad, 40)

    def test_quitar_proyector_requerido_se_revierte(self):
        with self.assertRaises(ValueError):
            self.servicio.editar_aula("T-101", 40, 1, False)  # POO exige proyector en teoría
        self.assertTrue(self.e.teorica.tiene_proyector)

    def test_equipamiento_de_laboratorio(self):
        with self.assertRaises(ValueError):
            self.servicio.editar_aula("LAB-1", 30, 0, True, equipamiento="Impresoras 3D")  # POO exige PC
        self.assertEqual(self.e.lab.equipamiento, "30 PCs, Osciloscopios")
        self.servicio.editar_aula("LAB-1", 30, 0, True, equipamiento="40 PCs")
        self.assertEqual(self.e.lab.equipamiento, "40 PCs")

    def test_auditorio_y_sala(self):
        self.servicio.editar_aula("AUD-1", 150, 0, True, tiene_sonido=False)
        self.assertEqual((self.e.auditorio.capacidad, self.e.auditorio.tiene_sonido), (150, False))
        self.servicio.editar_aula("SUS-1", 40, 2, True, tiene_grabacion=True)
        self.assertTrue(self.e.sala.tiene_grabacion)

    def test_aula_con_datos_invalidos_o_incompletos(self):
        with self.assertRaises(ValueError):
            self.servicio.editar_aula("LAB-1", 30, 0, True)  # faltan los extras del laboratorio
        with self.assertRaises(ValueError):
            self.servicio.editar_aula("T-102", -5, 1, True)
        with self.assertRaises(ValueError):
            self.servicio.editar_aula("NOEXISTE", 10, 1, True)
        self.assertEqual(self.e.pequena.capacidad, 20)

    # ------------------------------------------------------- disponibilidad
    def test_editar_y_quitar_disponibilidad(self):
        d = self.e.docente_noche  # sin bloques en MARTES
        self.servicio.editar_disponibilidad(3, 0, "LUNES", T(18), T(21))
        franja = d.disponibilidades[0]
        self.assertEqual((franja.dia, franja.hora_inicio, franja.hora_fin), ("LUNES", T(18), T(21)))

    def test_no_se_puede_quitar_la_franja_que_cubre_un_bloque(self):
        antes = self.e.instantanea()
        self.assertRechaza("no está disponible", self.servicio.quitar_disponibilidad, 3, 0)  # LUNES 18-22 cubre el bloque nocturno
        self.assertEqual(self.e.instantanea(), antes)

    def test_quitar_franja_sin_clases(self):
        franjas = len(self.e.docente.disponibilidades)
        self.sistema.usuarios[1].agregar_disponibilidad("VIERNES", T(7), T(9))
        self.servicio.quitar_disponibilidad(1, franjas)
        self.assertEqual(len(self.e.docente.disponibilidades), franjas)

    def test_editar_franja_que_deja_un_bloque_fuera_se_revierte(self):
        antes = self.e.instantanea()
        self.assertRechaza("no está disponible", self.servicio.editar_disponibilidad,
                           1, 1, "MARTES", T(7), T(8))  # el bloque es 8-10
        self.assertEqual(self.e.instantanea(), antes)

    def test_franja_invalida_o_inexistente(self):
        with self.assertRaises(ValueError):
            self.servicio.editar_disponibilidad(1, 0, "LUNES", T(10), T(9))
        with self.assertRaises(ValueError):
            self.servicio.editar_disponibilidad(1, 50, "LUNES", T(8), T(9))
        with self.assertRaises(ValueError):
            self.servicio.quitar_disponibilidad(1, 50)

    # ----------------------------------------------------------- asignaturas
    def test_editar_asignatura(self):
        self.servicio.editar_asignatura("BD-101", "Bases de Datos I", 4, 2, 1, "Intro")
        a = self.e.bd
        self.assertEqual((a.nombre, a.creditos, a.horas_teoricas, a.horas_practicas, a.descripcion),
                         ("Bases de Datos I", 4, 2, 1, "Intro"))

    def test_reducir_horas_por_debajo_de_lo_programado_se_revierte(self):
        self.assertRechaza("Se superan las horas", self.servicio.editar_asignatura,
                           "POO-101", "POO", 4, 1, 2, "")  # hay 2 h de teoría programadas
        self.assertEqual(self.e.poo.horas_teoricas, 2)

    def test_horas_que_superan_el_maximo_del_docente(self):
        self.assertRechaza("su máximo es", self.servicio.editar_asignatura,
                           "BD-101", "BD", 3, 40, 0, "")  # Ruiz (max 20) tiene 2 asignaciones de BD
        self.assertEqual(self.e.bd.horas_teoricas, 2)

    def test_asignatura_invalida(self):
        self.assertRechaza("suma de horas", self.servicio.editar_asignatura, "BD-101", "BD", 3, 0, 0, "")

    # ------------------------------------------------------ niveles/paralelos
    def test_editar_nivel_y_quitar_asignatura(self):
        self.servicio.editar_nivel(1, "Nivel inicial")
        self.assertEqual(self.e.nivel.nombre, "Nivel inicial")
        with self.assertRaises(ValueError):
            self.servicio.editar_nivel(1, "   ")
        self.assertRechaza("ya tiene una asignación", self.servicio.quitar_asignatura_de_nivel, 1, "POO-101")
        extra = Asignatura("EXT-1", "Extra", 1, 1, 0)
        self.e.nivel.agregar_asignatura(extra)
        self.servicio.quitar_asignatura_de_nivel(1, "EXT-1")
        self.assertIsNone(self.e.nivel.buscar_asignatura("EXT-1"))

    def test_editar_paralelo(self):
        self.servicio.editar_paralelo("A", "MATUTINA", 25)
        self.assertEqual(self.e.par_a.cupo_maximo, 25)

    def test_paralelo_cupo_mayor_que_el_aula_se_revierte(self):
        self.assertRechaza("no cubre el cupo", self.servicio.editar_paralelo, "A", "MATUTINA", 35)  # LAB-1 solo admite 30
        self.assertEqual(self.e.par_a.cupo_maximo, 30)

    def test_paralelo_cambio_de_jornada_con_bloques_se_revierte(self):
        self.assertRechaza("fuera de la jornada", self.servicio.editar_paralelo, "A", "NOCTURNA", 30)
        self.assertEqual(self.e.par_a.jornada, "MATUTINA")

    def test_paralelo_cupo_menor_a_inscritos(self):
        for i in range(3):
            est = Estudiante(20 + i, f"E{i}", f"e{i}@uleam.edu.ec", f"10000000{i:02d}", "TI")
            self.sistema.registrar_usuario(est)
            self.e.par_a.agregar_estudiante(est)
        self.assertRechaza("estudiantes ya inscritos", self.servicio.editar_paralelo, "A", "MATUTINA", 2)
        self.assertEqual(self.e.par_a.cupo_maximo, 30)

    # --------------------------------------------------------------- periodo
    def test_editar_periodo(self):
        self.servicio.editar_periodo("Periodo editado", date(2026, 12, 1), date(2027, 4, 30))
        p = self.e.periodo
        self.assertEqual((p.nombre, p.fecha_inicio, p.fecha_fin, p.codigo),
                         ("Periodo editado", date(2026, 12, 1), date(2027, 4, 30), "2026-2"))
        with self.assertRaises(ValueError):
            self.servicio.editar_periodo("X", date(2028, 1, 1), date(2027, 1, 1))
        self.assertEqual(p.nombre, "Periodo editado")

    # ---------------------------------------------------------- asignaciones
    def test_cambiar_docente_de_asignacion(self):
        asig = self.e.asig_bd_a  # Ruiz, LUNES 10-12
        self.servicio.cambiar_docente(asig, self.e.docente)
        self.assertIs(asig.docente, self.e.docente)
        self.assertIn(asig, self.e.docente.asignaciones)
        self.assertNotIn(asig, self.e.otro_docente.asignaciones)

    def test_cambiar_docente_sin_disponibilidad_se_revierte(self):
        antes = self.e.instantanea()
        self.assertRechaza("no está disponible", self.servicio.cambiar_docente,
                           self.e.asig_poo_a, self.e.docente_noche)
        self.assertIs(self.e.asig_poo_a.docente, self.e.docente)
        self.assertEqual(self.e.instantanea(), antes)

    def test_cambiar_docente_que_superaria_su_maximo(self):
        saturado = Docente(4, "Ing. Cruz", "cruz@uleam.edu.ec", "BD", 1)
        self.sistema.registrar_usuario(saturado)
        saturado.agregar_disponibilidad("LUNES", T(7), T(18))
        antes = self.e.instantanea()
        self.assertRechaza("máximo", self.servicio.cambiar_docente, self.e.asig_bd_a, saturado)
        self.assertIs(self.e.asig_bd_a.docente, self.e.otro_docente)
        self.assertEqual(self.e.instantanea(), antes)

    def test_cambiar_al_mismo_docente_no_hace_nada(self):
        self.servicio.cambiar_docente(self.e.asig_bd_a, self.e.otro_docente)
        self.assertIs(self.e.asig_bd_a.docente, self.e.otro_docente)

    # ----------------------------------------------------- problemas previos
    def test_un_problema_que_ya_existia_no_bloquea_otras_ediciones(self):
        self.e.teorica.capacidad = 10  # inconsistencia preexistente (cupo 30 > 10)
        self.servicio.editar_docente(1, "Nombre sin relación", "mora@uleam.edu.ec", "POO", 20)
        self.assertEqual(self.e.docente.nombre, "Nombre sin relación")
        with self.assertRaises(ValueError):  # pero no se puede empeorar
            self.servicio.editar_aula("T-101", 5, 1, True)

    # ----------------------------------------------------------- persistencia
    def test_los_cambios_se_guardan_y_se_recargan(self):
        self.servicio.editar_docente(1, "Dra. Mora Vera", "mora@uleam.edu.ec", "POO", 20)
        self.servicio.editar_aula("T-102", 25, 4, False)
        self.servicio.editar_asignatura("BD-101", "Bases de Datos I", 3, 2, 0, "Nueva descripción")
        self.servicio.editar_periodo("Periodo editado", date(2026, 12, 1), date(2027, 4, 30))
        with tempfile.TemporaryDirectory() as carpeta:
            almacen = AlmacenJSON(Path(carpeta) / "schos.json")
            almacen.guardar(self.sistema)
            recuperado = almacen.cargar()
        self.assertEqual(recuperado.usuarios[1].nombre, "Dra. Mora Vera")
        self.assertEqual((recuperado.aulas["T-102"].capacidad, recuperado.aulas["T-102"].piso), (25, 4))
        self.assertEqual(recuperado.asignaturas["BD-101"].nombre, "Bases de Datos I")
        self.assertEqual(recuperado.asignaturas["BD-101"].descripcion, "Nueva descripción")
        self.assertEqual(recuperado.periodo.nombre, "Periodo editado")


if __name__ == "__main__":
    unittest.main()