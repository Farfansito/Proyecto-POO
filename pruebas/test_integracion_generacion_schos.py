"""Pruebas de la matriz persistente y del flujo completo del generador."""

import json
import tempfile
import unittest
from pathlib import Path

from datos.escenario_generador_demo import crear_escenario_generador
from persistencia import AlmacenJSON
from servicios.gestor_horarios import GestorHorarios
from servicios.servicio_generacion import ServicioGeneracion


class TestIntegracionGeneracionSCHOS(unittest.TestCase):
    def setUp(self):
        self.escenario = crear_escenario_generador()
        self.sistema = self.escenario.sistema
        for codigo, docentes in self.escenario.candidatos_docente.items():
            self.sistema.establecer_candidatos_docente(
                codigo, [docente.id for docente in docentes]
            )

    def test_matriz_de_candidatos_se_guarda_y_se_recupera(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "schos.json"
            almacen = AlmacenJSON(ruta)
            almacen.guardar(self.sistema)
            recuperado = almacen.cargar()

        self.assertEqual(
            recuperado.candidatos_docente,
            self.sistema.candidatos_docente,
        )

    def test_generar_previsualizar_aceptar_y_recargar(self):
        candidatos = {
            codigo: tuple(self.sistema.usuarios[identificador] for identificador in ids)
            for codigo, ids in self.sistema.candidatos_docente.items()
        }
        servicio = ServicioGeneracion(self.sistema, candidatos)
        resultado = servicio.generar()

        self.assertTrue(resultado.exito, resultado.motivo)
        self.assertEqual(sum(len(p.asignaciones) for p in self.sistema.periodo.paralelos), 0)
        self.assertGreater(len(resultado.propuesta.bloques), 0)
        self.assertIsNotNone(servicio.pendiente)

        creadas = servicio.aceptar()
        self.assertGreater(len(creadas), 0)
        self.assertIsNone(servicio.pendiente)
        self.assertEqual(
            GestorHorarios(self.sistema.periodo, self.sistema.aulas).validar_planificacion(),
            [],
        )

        with tempfile.TemporaryDirectory() as carpeta:
            almacen = AlmacenJSON(Path(carpeta) / "schos.json")
            almacen.guardar(self.sistema)
            recuperado = almacen.cargar()

        self.assertEqual(
            recuperado.candidatos_docente,
            self.sistema.candidatos_docente,
        )
        self.assertEqual(
            sum(len(a.horarios) for p in recuperado.periodo.paralelos for a in p.asignaciones),
            len(resultado.propuesta.bloques),
        )
        self.assertEqual(
            GestorHorarios(recuperado.periodo, recuperado.aulas).validar_planificacion(),
            [],
        )

    def test_datos_json_anteriores_sin_matriz_se_cargan(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "schos.json"
            almacen = AlmacenJSON(ruta)
            # Formato anterior: un único schos.json (sin matriz de candidatos),
            # que la persistencia migra a los archivos divididos al cargar.
            datos = AlmacenJSON._serializar(self.sistema)
            datos.pop("candidatos_docente")
            ruta.write_text(json.dumps(datos), encoding="utf-8")
            recuperado = almacen.cargar()

        self.assertEqual(recuperado.candidatos_docente, {})

    def test_matriz_rechaza_asignatura_desconocida_o_docente_inexistente(self):
        with self.assertRaises(ValueError):
            self.sistema.establecer_candidatos_docente("NO-EXISTE", [])
        with self.assertRaises(ValueError):
            self.sistema.establecer_candidatos_docente("POO-101", [9999])


if __name__ == "__main__":
    unittest.main()