"""Pruebas del generador automático de horarios)."""
import unittest
from datetime import time as T
from datos.escenario_generador_demo import crear_escenario_generador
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


if __name__ == "__main__":
    unittest.main()