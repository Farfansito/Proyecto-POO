"""Pruebas del generador automático de horarios)."""
import unittest
from datetime import time as T
from datos.escenario_generador_demo import crear_escenario_generador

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


if __name__ == "__main__":
    unittest.main()