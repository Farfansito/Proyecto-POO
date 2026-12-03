import unittest
from datetime import date, datetime
from types import SimpleNamespace

from aplicacion import SistemaSCHOS
from datos.catalogo_generador_demo import crear_catalogo_generador_demo
from modelos.academico.asignatura import Asignatura
from modelos.academico.nivel import Nivel
from modelos.academico.paralelo import Paralelo
from modelos.academico.periodo_academico import PeriodoAcademico
from modelos.usuarios.docente import Docente
from servicios.gestor_horarios import GestorHorarios


class TestCatalogoAcademico(unittest.TestCase):
    def setUp(self):
        self.asignatura = Asignatura("POO", "Programación", 3, 2, 2)
        self.nivel = Nivel(1, "Primero")
        self.periodo = PeriodoAcademico(
            "2026A", "Periodo 2026", date(2026, 1, 1), date(2026, 6, 30)
        )

    @staticmethod
    def _docentes_generador_demo(ids=(1, 2, 3)):
        return {
            id_docente: Docente(
                id_docente,
                f"Docente {id_docente}",
                f"docente{id_docente}@example.test",
                "Especialidad no usada por la matriz",
                20,
            )
            for id_docente in ids
        }

    def test_escenario_integrado_conserva_referencias_del_catalogo(self):
        sistema = SistemaSCHOS()
        periodo = PeriodoAcademico(
            "2027A", "Periodo 2027", date(2027, 1, 1), date(2027, 6, 30)
        )
        nivel = self.nivel
        asignatura = self.asignatura

        sistema.establecer_periodo(periodo)
        sistema.registrar_nivel(nivel)
        sistema.registrar_asignatura(asignatura)
        nivel.agregar_asignatura(sistema.asignaturas["POO"])

        periodo.abrir_periodo()
        paralelo = Paralelo(
            "A", "MATUTINA", 30, sistema.niveles[1], sistema.periodo
        )
        periodo.agregar_paralelo(paralelo)

        self.assertIs(sistema.periodo, periodo)
        self.assertIs(sistema.niveles[1], nivel)
        self.assertIs(sistema.asignaturas["POO"], asignatura)
        self.assertIs(nivel.obtener_asignaturas()[0], asignatura)
        self.assertIs(paralelo.nivel, nivel)
        self.assertIs(paralelo.periodo, periodo)
        self.assertIs(periodo.paralelos[0], paralelo)

    def test_catalogo_generador_expone_demandas_y_candidatos_explicitos(self):
        docentes = self._docentes_generador_demo()

        catalogo = crear_catalogo_generador_demo(docentes)
        nivel = catalogo["niveles"][1]
        poo = catalogo["asignaturas"]["POO-101"]
        bases_datos = catalogo["asignaturas"]["BD-101"]

        self.assertIs(nivel.buscar_asignatura("poo-101"), poo)
        self.assertEqual(poo.demanda_semanal, {"TEORIA": 2, "PRACTICA": 2})
        self.assertEqual(bases_datos.demanda_semanal, {"TEORIA": 2, "PRACTICA": 0})
        self.assertEqual(
            {
                codigo: tuple(docente.id for docente in candidatos)
                for codigo, candidatos in catalogo["candidatos_docente"].items()
            },
            {"POO-101": (1, 3), "BD-101": (2,)},
        )
        self.assertIs(catalogo["candidatos_docente"]["POO-101"][0], docentes[1])

    def test_catalogo_generador_rechaza_candidato_inexistente(self):
        docentes = self._docentes_generador_demo((1, 2))

        with self.assertRaisesRegex(ValueError, "ID 3"):
            crear_catalogo_generador_demo(docentes)

    def test_catalogo_generador_acepta_matriz_configurable_y_sin_candidatos(self):
        docentes = self._docentes_generador_demo()
        matriz = {" poo-101 ": (3, 1), "bd-101": ()}

        catalogo = crear_catalogo_generador_demo(docentes, matriz)

        self.assertEqual(
            tuple(d.id for d in catalogo["candidatos_docente"]["POO-101"]),
            (3, 1),
        )
        self.assertEqual(catalogo["candidatos_docente"]["BD-101"], ())

    def test_catalogo_generador_rechaza_matriz_incompleta_o_invalida(self):
        docentes = self._docentes_generador_demo()
        matrices_invalidas = (
            {"POO-101": (1,)},
            {"POO-101": (1,), "BD-101": (), "OTRA": (2,)},
            {"POO-101": (1, 1), "BD-101": ()},
            {"POO-101": (True,), "BD-101": ()},
        )

        for matriz in matrices_invalidas:
            with self.subTest(matriz=matriz), self.assertRaises(ValueError):
                crear_catalogo_generador_demo(docentes, matriz)

    def test_rechaza_nivel_fuera_de_rango(self):
        for numero in (0, 10):
            with self.subTest(numero=numero), self.assertRaises(ValueError):
                Nivel(numero, "Nivel")

    def test_rechaza_horas_negativas_sin_cambiar_datos(self):
        with self.assertRaises(ValueError):
            self.asignatura.actualizar_datos("Nuevo", 4, -1, 2, "desc")
        self.assertEqual(self.asignatura.nombre, "Programación")
        self.assertEqual(self.asignatura.creditos, 3)

    def test_normaliza_codigos_de_asignatura_y_paralelo(self):
        asignatura = Asignatura(" poo ", "Programación", 3, 2, 2)
        paralelo = Paralelo(" a ", "MATUTINA", 2, self.nivel, self.periodo)
        self.assertEqual(asignatura.codigo, "POO")
        self.assertEqual(paralelo.codigo, "A")

    def test_rechaza_fechas_invertidas(self):
        with self.assertRaises(ValueError):
            PeriodoAcademico("X", "Inválido", date(2026, 2, 1), date(2026, 1, 1))

    def test_rechaza_datetime_como_fecha_del_periodo(self):
        inicio = datetime(2026, 1, 1, 8, 0)
        fin = date(2026, 6, 30)
        with self.assertRaises(ValueError):
            PeriodoAcademico("X", "Fecha con hora", inicio, fin)
        with self.assertRaises(ValueError):
            PeriodoAcademico("X", "Fecha con hora", fin, inicio)

    def test_vigencia_depende_de_fechas_y_no_del_estado(self):
        hoy = date.today()
        periodo = PeriodoAcademico("HOY", "Periodo actual", hoy, hoy)
        self.assertTrue(periodo.esta_vigente())
        periodo.abrir_periodo()
        periodo.cerrar_periodo()
        self.assertTrue(periodo.esta_vigente())

    def test_periodo_abierto_futuro_aun_no_esta_vigente(self):
        hoy = date.today()
        periodo = PeriodoAcademico(
            "FUTURO", "Periodo futuro", date(hoy.year + 1, 1, 1),
            date(hoy.year + 1, 6, 30)
        )
        periodo.abrir_periodo()
        self.assertFalse(periodo.esta_vigente())

    def test_rechaza_asignatura_duplicada_y_devuelve_copia(self):
        self.nivel.agregar_asignatura(self.asignatura)
        with self.assertRaises(ValueError):
            self.nivel.agregar_asignatura(Asignatura(" poo ", "Otra", 2, 1, 1))
        lista = self.nivel.obtener_asignaturas()
        lista.clear()
        self.assertEqual(len(self.nivel.obtener_asignaturas()), 1)

    def test_buscar_asignatura_normaliza_codigo_y_devuelve_instancia(self):
        self.nivel.agregar_asignatura(self.asignatura)

        self.assertIs(self.nivel.buscar_asignatura(" poo "), self.asignatura)
        self.assertIsNone(self.nivel.buscar_asignatura("MAT"))
        for codigo in (None, " "):
            with self.subTest(codigo=codigo), self.assertRaises(ValueError):
                self.nivel.buscar_asignatura(codigo)

    def test_cupo_uno_rechaza_el_segundo_y_al_borrar_libera_cupo(self):
        paralelo = Paralelo("A", "Matutina", 1, self.nivel, self.periodo)
        paralelo.agregar_estudiante("Kevin")
        self.assertFalse(paralelo.verificar_cupo())
        with self.assertRaises(ValueError):
            paralelo.agregar_estudiante("Ana")
        paralelo.quitar_estudiante("Kevin")
        self.assertTrue(paralelo.verificar_cupo())
        paralelo.agregar_estudiante("Ana")
        self.assertEqual(paralelo.numero_estudiantes, 1)

    def test_jornada_se_valida_y_normaliza(self):
        paralelo = Paralelo("A", " matutina ", 1, self.nivel, self.periodo)
        self.assertEqual(paralelo.jornada, "MATUTINA")
        with self.assertRaises(ValueError):
            Paralelo("B", "FIN_DE_SEMANA", 1, self.nivel, self.periodo)

    def test_cupo_debe_ser_entero_positivo(self):
        for cupo in (0, -1, 1.5, True):
            with self.subTest(cupo=cupo), self.assertRaises(ValueError):
                Paralelo("A", "MATUTINA", cupo, self.nivel, self.periodo)

    def test_rechaza_estudiante_duplicado_y_quitar_no_inscrito(self):
        paralelo = Paralelo("A", "Matutina", 2, self.nivel, self.periodo)
        paralelo.agregar_estudiante("Kevin")
        with self.assertRaises(ValueError):
            paralelo.agregar_estudiante("Kevin")
        with self.assertRaises(ValueError):
            paralelo.quitar_estudiante("Ana")

    def test_rechaza_estudiante_duplicado_por_id_y_permite_quitarlo(self):
        paralelo = Paralelo("A", "Matutina", 2, self.nivel, self.periodo)
        inscrito = SimpleNamespace(id=42, nombre="Kevin")
        misma_persona = SimpleNamespace(id=42, nombre="Kevin Corral")
        paralelo.agregar_estudiante(inscrito)

        with self.assertRaises(ValueError):
            paralelo.agregar_estudiante(misma_persona)

        paralelo.quitar_estudiante(misma_persona)
        self.assertEqual(paralelo.numero_estudiantes, 0)
        self.assertTrue(paralelo.verificar_cupo())

    def test_agrega_paralelo_solo_al_periodo_que_le_corresponde(self):
        paralelo = Paralelo("A", "Matutina", 2, self.nivel, self.periodo)
        with self.assertRaises(ValueError):
            self.periodo.agregar_paralelo(paralelo)
        self.assertEqual(self.periodo.paralelos, [])

        self.periodo.abrir_periodo()
        self.periodo.agregar_paralelo(paralelo)
        self.assertEqual(self.periodo.paralelos, [paralelo])

        self.periodo.cerrar_periodo()
        with self.assertRaises(ValueError):
            self.periodo.agregar_paralelo(
                Paralelo("B", "Matutina", 2, self.nivel, self.periodo)
            )
        self.assertEqual(self.periodo.paralelos, [paralelo])

    def test_rechaza_paralelo_de_otro_periodo_sin_cambiar_lista(self):
        otro_periodo = PeriodoAcademico(
            "2026B", "Otro periodo", date(2026, 7, 1), date(2026, 12, 31)
        )
        paralelo_ajeno = Paralelo("B", "MATUTINA", 2, self.nivel, otro_periodo)
        self.periodo.abrir_periodo()

        with self.assertRaises(ValueError):
            self.periodo.agregar_paralelo(paralelo_ajeno)

        self.assertEqual(self.periodo.paralelos, [])

    def test_paralelos_devuelve_una_copia(self):
        paralelo = Paralelo("A", "Matutina", 2, self.nivel, self.periodo)
        self.periodo.abrir_periodo()
        self.periodo.agregar_paralelo(paralelo)

        copia = self.periodo.paralelos
        copia.clear()

        self.assertEqual(self.periodo.paralelos, [paralelo])

    def test_buscar_paralelo_normaliza_codigo_y_devuelve_instancia(self):
        paralelo = Paralelo("A", "MATUTINA", 2, self.nivel, self.periodo)
        self.periodo.abrir_periodo()
        self.periodo.agregar_paralelo(paralelo)

        self.assertIs(self.periodo.buscar_paralelo(" a "), paralelo)
        self.assertIsNone(self.periodo.buscar_paralelo("B"))
        for codigo in (None, " "):
            with self.subTest(codigo=codigo), self.assertRaises(ValueError):
                self.periodo.buscar_paralelo(codigo)

    def test_periodo_rechaza_codigo_de_paralelo_duplicado(self):
        primero = Paralelo("A", "MATUTINA", 2, self.nivel, self.periodo)
        repetido = Paralelo(" a ", "VESPERTINA", 2, self.nivel, self.periodo)
        self.periodo.abrir_periodo()
        self.periodo.agregar_paralelo(primero)

        with self.assertRaises(ValueError):
            self.periodo.agregar_paralelo(repetido)

        self.assertEqual(self.periodo.paralelos, [primero])

    def test_gestor_recorre_paralelos_y_reporta_plan_incompleto(self):
        hoy = date.today()
        futuro = PeriodoAcademico(
            "FUTURO", "Periodo futuro", date(hoy.year + 1, 1, 1),
            date(hoy.year + 1, 6, 30)
        )
        nivel = Nivel(1, "Primero")
        paralelo = Paralelo("A", "MATUTINA", 2, nivel, futuro)
        futuro.abrir_periodo()
        futuro.agregar_paralelo(paralelo)

        gestor = GestorHorarios(futuro, [])
        problemas = gestor.validar_planificacion()

        self.assertTrue(problemas)
        self.assertTrue(any("no tiene asignaciones" in p for p in problemas))

    def test_asignacion_debe_pertenecer_al_nivel_y_no_repetirse(self):
        paralelo = Paralelo("A", "Matutina", 2, self.nivel, self.periodo)
        with self.assertRaises(ValueError):
            paralelo.agregar_asignacion(SimpleNamespace(
                asignatura=self.asignatura, paralelo=paralelo
            ))
        self.nivel.agregar_asignatura(self.asignatura)
        misma_clave_otra_instancia = Asignatura("POO", "Otra instancia", 3, 2, 2)
        with self.assertRaises(ValueError):
            paralelo.agregar_asignacion(SimpleNamespace(
                asignatura=misma_clave_otra_instancia, paralelo=paralelo
            ))
        self.assertEqual(paralelo.asignaciones, [])

        asignacion = SimpleNamespace(asignatura=self.asignatura, paralelo=paralelo)
        paralelo.agregar_asignacion(asignacion)
        with self.assertRaises(ValueError):
            paralelo.agregar_asignacion(asignacion)
        copia = paralelo.asignaciones
        copia.clear()
        self.assertEqual(paralelo.asignaciones, [asignacion])

    def test_rechaza_asignacion_de_otro_paralelo(self):
        self.nivel.agregar_asignatura(self.asignatura)
        paralelo = Paralelo("A", "Matutina", 2, self.nivel, self.periodo)
        otro = Paralelo("B", "Vespertina", 2, self.nivel, self.periodo)
        with self.assertRaises(ValueError):
            paralelo.agregar_asignacion(SimpleNamespace(
                asignatura=self.asignatura, paralelo=otro
            ))

    def test_transiciones_del_periodo(self):
        with self.assertRaises(ValueError):
            self.periodo.cerrar_periodo()
        self.periodo.abrir_periodo()
        self.assertEqual(self.periodo.estado, PeriodoAcademico.ABIERTO)
        self.periodo.cerrar_periodo()
        self.assertEqual(self.periodo.estado, PeriodoAcademico.CERRADO)


if __name__ == "__main__":
    unittest.main()
