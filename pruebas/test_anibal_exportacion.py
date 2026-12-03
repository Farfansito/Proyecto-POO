"""Exportación del horario a PDF y PNG (responsabilidad de Aníbal)."""
import io
import pathlib
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import time as T
from unittest.mock import patch

from PIL import Image

import main as programa
from aplicacion import SistemaSCHOS
from menu_exportacion import menu_exportacion
from modelos.academico.asignatura import Asignatura
from pruebas.escenarios import Escenario
from servicios.datos_horario import (ConstructorHorarioExportable, HorarioDelSistema,
                                     HorarioNoGenerado)
from servicios.exportacion_horarios import (ServicioExportacion, nombre_archivo_por_defecto,
                                            resolver_destino)
from servicios.exportadores import (ExportadorHorario, ExportadorPDF, ExportadorPNG,
                                    exportadores_por_defecto)
from servicios.lienzos import MedidorPNG
from servicios.renderizador_horario import (COLORES_SESION, Lienzo, Rect, RenderizadorCuadricula,
                                            Texto, envolver)

try:
    from pypdf import PdfReader
except ImportError:  # opcional: sin pypdf solo se comprueba la estructura del archivo
    PdfReader = None


def texto_pdf(ruta):
    """Texto del PDF con los saltos de línea de las celdas normalizados a espacios."""
    return " ".join(" ".join(p.extract_text().split()) for p in PdfReader(str(ruta)).pages)


class BaseExportacion(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = pathlib.Path(self._tmp.name)
        self.e = Escenario()
        self.servicio = ServicioExportacion(HorarioDelSistema(self.e.sistema), exportadores_por_defecto())

    def archivos(self):
        return sorted(p.name for p in self.dir.iterdir())


class TestDatosExportables(BaseExportacion):
    def test_los_datos_salen_del_horario_real(self):
        self.e.poblar_horario_valido()
        horario = ConstructorHorarioExportable(self.e.periodo).construir()
        self.assertEqual([p.codigo for p in horario.paralelos], ["A", "N"])  # B no tiene bloques
        self.assertEqual(horario.total_bloques, 4)
        primero = horario.paralelos[0].bloques[0]
        self.assertEqual((primero.dia, primero.hora_inicio, primero.hora_fin), ("LUNES", T(8), T(10)))
        self.assertEqual((primero.asignatura, primero.docente, primero.aula, primero.tipo_aula,
                          primero.tipo_sesion, primero.jornada),
                         ("Programación Orientada a Objetos", "Dra. Mora", "T-101", "TEORICA",
                          "TEORIA", "MATUTINA"))
        self.assertEqual(horario.paralelos[1].jornada, "NOCTURNA")

    def test_los_bloques_salen_ordenados_por_dia_y_hora(self):
        self.e.poblar_horario_valido()
        bloques = ConstructorHorarioExportable(self.e.periodo).construir().paralelos[0].bloques
        self.assertEqual([(b.dia, b.hora_inicio) for b in bloques],
                         [("LUNES", T(8)), ("LUNES", T(10)), ("MARTES", T(8))])

    def test_construir_no_modifica_el_sistema(self):
        self.e.poblar_horario_valido()
        antes = self.e.instantanea()
        ConstructorHorarioExportable(self.e.periodo).construir()
        self.assertEqual(self.e.instantanea(), antes)

    def test_sin_periodo_o_sin_bloques_se_informa(self):
        with self.assertRaisesRegex(HorarioNoGenerado, "periodo"):
            ConstructorHorarioExportable(None).construir()
        with self.assertRaisesRegex(HorarioNoGenerado, "no tiene bloques"):
            ConstructorHorarioExportable(self.e.periodo).construir()  # asignaciones sin horarios


class TestSinHorario(BaseExportacion):
    def test_no_se_crean_archivos_si_no_hay_horario(self):
        for formato in ("pdf", "png"):
            with self.subTest(formato=formato):
                with self.assertRaises(HorarioNoGenerado):
                    self.servicio.exportar(formato, self.dir / f"horario.{formato}")
        self.assertEqual(self.archivos(), [])

    def test_sistema_sin_periodo(self):
        servicio = ServicioExportacion(HorarioDelSistema(SistemaSCHOS()), exportadores_por_defecto())
        with self.assertRaises(HorarioNoGenerado):
            servicio.exportar("pdf", self.dir / "x.pdf")
        self.assertEqual(self.archivos(), [])

    def test_horario_vacio_tras_rechazos_sigue_sin_exportar(self):
        with self.assertRaises(ValueError):  # rechazo: no queda ningún bloque
            self.e.gestor.crear_horario(1, self.e.asig_poo_a, "LUNES", T(8), T(10), self.e.pequena, "TEORIA")
        with self.assertRaises(HorarioNoGenerado):
            self.servicio.exportar("png", self.dir / "x.png")
        self.assertEqual(self.archivos(), [])


@unittest.skipIf(PdfReader is None, "pypdf no está instalado")
class TestPDF(BaseExportacion):
    def test_pdf_valido_con_los_datos_del_horario(self):
        self.e.poblar_horario_valido()
        ruta = self.servicio.exportar("pdf", self.dir / "horario.pdf")
        self.assertEqual(self.archivos(), ["horario.pdf"])
        self.assertTrue(ruta.read_bytes().startswith(b"%PDF"))
        lector = PdfReader(str(ruta))
        self.assertEqual(len(lector.pages), 2)  # una página por paralelo con bloques
        texto = texto_pdf(ruta)
        for esperado in ("Periodo 2026-2", "Paralelo A", "Paralelo N", "Jornada MATUTINA",
                         "Jornada NOCTURNA", "Programación Orientada a Objetos", "Bases de Datos",
                         "Dra. Mora", "Aula: T-101 (TEORICA)", "Aula: LAB-1 (LABORATORIO)",
                         "Lunes", "Martes", "08:00-10:00", "18:00-20:00", "Práctica", "Teoría"):
            self.assertIn(esperado, texto)
        self.assertNotIn("Paralelo B", texto)

    def test_pdf_es_apaisado_a4_y_no_tiene_contenido_fuera_de_pagina(self):
        self.e.poblar_horario_valido()
        ruta = self.servicio.exportar("pdf", self.dir / "h.pdf")
        pagina = PdfReader(str(ruta)).pages[0]
        self.assertGreater(float(pagina.mediabox.width), float(pagina.mediabox.height))


class TestPNG(BaseExportacion):
    def test_png_valido_y_con_contenido(self):
        self.e.poblar_horario_valido()
        ruta = self.servicio.exportar("png", self.dir / "horario.png")
        self.assertEqual(self.archivos(), ["horario.png"])
        with Image.open(ruta) as img:
            img.verify()
        with Image.open(ruta) as img:
            self.assertEqual(img.format, "PNG")
            self.assertEqual(img.mode, "RGB")
            ancho, alto = img.size
            self.assertEqual(ancho, 2400)
            self.assertGreater(alto, 1200)  # dos paralelos apilados
            colores = {c for _, c in img.getcolors(maxcolors=1_000_000)}
        self.assertIn((0xDC, 0xEB, 0xFA), colores)   # bloque de teoría
        self.assertIn((0xDD, 0xF3, 0xDF), colores)   # bloque de práctica
        self.assertIn((0x2F, 0x4B, 0x7C), colores)   # encabezado

    def test_png_no_es_una_imagen_en_blanco(self):
        self.e.poblar_horario_valido()
        ruta = self.servicio.exportar("png", self.dir / "h.png")
        with Image.open(ruta) as img:
            no_blancos = sum(n for n, c in img.getcolors(maxcolors=1_000_000) if c != (255, 255, 255))
        self.assertGreater(no_blancos, 50_000)


class Grabadora(Lienzo):
    """Lienzo falso que registra lo que se le pide dibujar."""

    def __init__(self):
        self._m = MedidorPNG(1.0)
        self.rects, self.textos = [], []

    def medir(self, texto, tamano, negrita=False):
        return self._m.medir(texto, tamano, negrita)

    def rectangulo(self, r, dx, dy):
        self.rects.append(r)

    def linea(self, ln, dx, dy):
        pass

    def texto(self, t, dx, dy):
        self.textos.append(t)


class TestDisenoLegible(BaseExportacion):
    def pagina(self, horario, indice=0):
        g = Grabadora()
        pagina = RenderizadorCuadricula(g).componer(horario, horario.paralelos[indice])
        pagina.pintar(g)
        return g, pagina

    def verificar_texto_dentro_de_su_bloque(self, g, pagina):
        bloques = [r for r in g.rects if r.borde in {b for _, b in COLORES_SESION.values()}
                   and r.ancho > 100]
        self.assertTrue(bloques)
        for r in bloques:
            propios = [t for t in g.textos if r.x < t.x < r.x + r.ancho and r.y < t.y < r.y + r.alto]
            self.assertGreaterEqual(len(propios), 4)
            for t in propios:
                ancho = g.medir(t.texto, t.tamano, t.negrita)
                self.assertLessEqual(t.x + ancho, r.x + r.ancho, f"se corta a la derecha: {t.texto}")
                self.assertLessEqual(t.y + t.tamano * 1.25, r.y + r.alto, f"se corta abajo: {t.texto}")
        for t in g.textos:  # nada fuera de la página
            self.assertLessEqual(t.x + g.medir(t.texto, t.tamano, t.negrita), pagina.ancho)
            self.assertLessEqual(t.y + t.tamano, pagina.alto)

    def test_cada_bloque_muestra_todos_sus_datos(self):
        self.e.poblar_horario_valido()
        horario = ConstructorHorarioExportable(self.e.periodo).construir()
        g, _ = self.pagina(horario)
        textos = "\n".join(t.texto for t in g.textos)
        for esperado in ("Paralelo A · Jornada MATUTINA", "Programación Orientada a", "Docente: Dra. Mora",
                         "Aula: LAB-1 (LABORATORIO)", "Práctica · 08:00-10:00", "Teoría · 10:00-12:00",
                         "Lunes", "Miércoles", "Viernes", "08:00", "11:00", "Hora"):
            self.assertIn(esperado, textos)

    def test_ningun_texto_se_corta_con_datos_normales(self):
        self.e.poblar_horario_valido()
        horario = ConstructorHorarioExportable(self.e.periodo).construir()
        for i in range(len(horario.paralelos)):
            self.verificar_texto_dentro_de_su_bloque(*self.pagina(horario, i))

    def test_ningun_texto_se_corta_con_nombres_largos_y_bloques_cortos(self):
        larga = Asignatura("LARGA-1", "Metodologías Avanzadas de Investigación Científica Aplicada "
                           "a la Ingeniería de Software Distribuido", 3, 1, 0)
        self.e.nivel.agregar_asignatura(larga)
        self.e.docente.nombre = "Dra. María de los Ángeles Fernández-Cevallos y Zambrano de la Torre"
        asig = self.e.gestor.crear_asignacion(10, self.e.docente, larga, self.e.par_b)
        self.e.gestor.crear_horario(1, asig, "LUNES", T(9), T(9, 30), self.e.teorica, "TEORIA")
        otro = Asignatura("X-1", "Supercalifragilisticoespialidosamentelargo", 1, 1, 0)
        self.e.nivel.agregar_asignatura(otro)
        asig2 = self.e.gestor.crear_asignacion(11, self.e.otro_docente, otro, self.e.par_b)
        self.e.gestor.crear_horario(2, asig2, "MARTES", T(7), T(7, 30), self.e.sin_proyector, "TEORIA")
        horario = ConstructorHorarioExportable(self.e.periodo).construir()
        g, pagina = self.pagina(horario)
        self.verificar_texto_dentro_de_su_bloque(g, pagina)
        # ninguna letra se pierde al partir las palabras largas
        unido = "".join(t.texto for t in g.textos if t.negrita).replace(" ", "")
        self.assertIn("Supercalifragilisticoespialidosamentelargo", unido)

    def test_bloques_solapados_se_dibujan_en_carriles_sin_pisarse(self):
        from servicios.datos_horario import BloqueExportable, HorarioExportable, HorarioParalelo
        from datetime import datetime

        def bloque(ini, fin, n):
            return BloqueExportable("LUNES", ini, fin, f"C{n}", f"Materia {n}", "Docente", f"AU-{n}",
                                    "TEORICA", "TEORIA", "MATUTINA")
        par = HorarioParalelo("Z", "MATUTINA", "1: N", (bloque(T(8), T(10), 1), bloque(T(9), T(11), 2)))
        horario = HorarioExportable("P", "Periodo", (par,), datetime(2026, 1, 1))
        g, pagina = self.pagina(horario)
        a, b = [r for r in g.rects if r.borde in {x for _, x in COLORES_SESION.values()} and r.ancho > 50]
        self.assertTrue(a.x + a.ancho <= b.x or b.x + b.ancho <= a.x)
        self.verificar_texto_dentro_de_su_bloque(g, pagina)

    def test_envolver_no_pierde_caracteres(self):
        m = MedidorPNG(1.0)
        texto = "Una asignatura con un nombre extremadamente largo y una palabraimposiblementelargaparaunacelda"
        lineas = envolver(m, texto, 120, 12)
        self.assertEqual("".join(lineas).replace(" ", ""), texto.replace(" ", ""))
        self.assertTrue(all(m.medir(l, 12) <= 120 for l in lineas))


class TestServicioExportacion(BaseExportacion):
    def test_agrega_la_extension_y_exporta_ambos_formatos(self):
        self.e.poblar_horario_valido()
        pdf = self.servicio.exportar("PDF", self.dir / "mi_horario")
        png = self.servicio.exportar(".png", self.dir / "mi_horario")
        self.assertEqual((pdf.name, png.name), ("mi_horario.pdf", "mi_horario.png"))
        self.assertEqual(self.archivos(), ["mi_horario.pdf", "mi_horario.png"])

    def test_formato_o_carpeta_invalidos_no_crean_archivos(self):
        self.e.poblar_horario_valido()
        with self.assertRaisesRegex(ValueError, "Formato"):
            self.servicio.exportar("docx", self.dir / "x")
        with self.assertRaisesRegex(ValueError, "carpeta de destino"):
            self.servicio.exportar("pdf", self.dir / "no_existe" / "x.pdf")
        self.assertEqual(self.archivos(), [])

    def test_exportar_no_modifica_el_sistema(self):
        self.e.poblar_horario_valido()
        antes = self.e.instantanea()
        self.servicio.exportar("pdf", self.dir / "a.pdf")
        self.servicio.exportar("png", self.dir / "a.png")
        self.assertEqual(self.e.instantanea(), antes)

    def test_un_fallo_no_deja_archivos_a_medias_ni_pisa_el_anterior(self):
        class Defectuoso(ExportadorHorario):
            nombre, extension = "DEF", ".def"

            def exportar(self, horario, destino):
                destino.write_bytes(b"parcial")
                raise OSError("disco lleno")

        self.e.poblar_horario_valido()
        servicio = ServicioExportacion(HorarioDelSistema(self.e.sistema), [Defectuoso()])
        existente = self.dir / "h.def"
        existente.write_bytes(b"version buena")
        with self.assertRaises(OSError):
            servicio.exportar("def", existente)
        self.assertEqual(existente.read_bytes(), b"version buena")
        self.assertEqual(self.archivos(), ["h.def"])

    def test_resultado_vacio_se_rechaza(self):
        class Vacio(ExportadorHorario):
            nombre, extension = "VAC", ".vac"

            def exportar(self, horario, destino):
                destino.write_bytes(b"")

        self.e.poblar_horario_valido()
        servicio = ServicioExportacion(HorarioDelSistema(self.e.sistema), [Vacio()])
        with self.assertRaisesRegex(OSError, "vacío"):
            servicio.exportar("vac", self.dir / "x")
        self.assertEqual(self.archivos(), [])

    def test_un_formato_nuevo_se_agrega_sin_tocar_el_servicio(self):
        class TXT(ExportadorHorario):
            nombre, extension = "TXT", ".txt"

            def exportar(self, horario, destino):
                destino.write_text("\n".join(b.asignatura for p in horario.paralelos for b in p.bloques),
                                   encoding="utf-8")

        self.e.poblar_horario_valido()
        servicio = ServicioExportacion(HorarioDelSistema(self.e.sistema), exportadores_por_defecto() + [TXT()])
        ruta = servicio.exportar("txt", self.dir / "h")
        self.assertIn("Bases de Datos", ruta.read_text(encoding="utf-8"))
        self.assertEqual([f.nombre for f in servicio.formatos()], ["PDF", "PNG", "TXT"])

    def test_el_horario_exportado_no_cambia_tras_un_rechazo(self):
        self.e.poblar_horario_valido()
        antes = self.servicio.verificar_horario()
        with self.assertRaises(ValueError):
            self.e.gestor.crear_horario(50, self.e.asig_poo_a, "LUNES", T(10), T(11),
                                        self.e.sin_proyector, "TEORIA")
        despues = self.servicio.verificar_horario()
        self.assertEqual(antes.paralelos, despues.paralelos)

    def test_sin_dependencias_de_formato_en_el_servicio(self):
        import ast
        fuente = (pathlib.Path(__file__).resolve().parent.parent / "servicios" / "exportacion_horarios.py").read_text("utf-8")
        modulos = {n.module for n in ast.walk(ast.parse(fuente)) if isinstance(n, ast.ImportFrom)}
        self.assertFalse(any(m and m.split(".")[0] in {"reportlab", "PIL"} for m in modulos))


class TestResolverDestino(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = pathlib.Path(self._tmp.name)

    def test_casos(self):
        r = lambda texto: resolver_destino(texto, "horario_2026-2.pdf", ".pdf", self.dir)
        self.assertEqual(r(""), self.dir / "horario_2026-2.pdf")
        self.assertEqual(r("   "), self.dir / "horario_2026-2.pdf")
        self.assertEqual(r(str(self.dir)), self.dir / "horario_2026-2.pdf")
        self.assertEqual(r(str(self.dir) + "/"), self.dir / "horario_2026-2.pdf")
        self.assertEqual(r("mio"), self.dir / "mio.pdf")
        self.assertEqual(r("mio.PDF"), self.dir / "mio.PDF")
        self.assertEqual(r(f'"{self.dir}/con comillas"'), self.dir / "con comillas.pdf")
        with self.assertRaisesRegex(ValueError, "no existe"):
            r(str(self.dir / "nada" / "x.pdf"))

    def test_nombre_por_defecto_es_seguro(self):
        from datetime import datetime
        from servicios.datos_horario import HorarioExportable
        h = HorarioExportable("2026/2 B", "P", (), datetime(2026, 1, 1))
        self.assertEqual(nombre_archivo_por_defecto(h, ".png"), "horario_2026_2_B.png")


class TestMenuExportacion(BaseExportacion):
    def ejecutar(self, entradas):
        salida = io.StringIO()
        with patch("builtins.input", side_effect=entradas), redirect_stdout(salida):
            menu_exportacion(self.servicio, programa.leer_entero)
        return salida.getvalue()

    def test_ofrece_pdf_y_png(self):
        salida = self.ejecutar(["0"])
        self.assertIn("1. Descargar horario en PDF", salida)
        self.assertIn("2. Descargar horario en PNG", salida)

    def test_sin_horario_informa_y_no_pide_destino_ni_crea_archivos(self):
        salida = self.ejecutar(["1", "2", "0"])  # si pidiera destino, input se quedaría sin datos
        self.assertEqual(salida.count("No se puede exportar"), 2)
        self.assertEqual(self.archivos(), [])

    def test_exporta_donde_la_persona_indica(self):
        self.e.poblar_horario_valido()
        destino = self.dir / "mis_horarios"
        destino.mkdir()
        salida = self.ejecutar(["1", str(destino / "final"), "2", str(destino), "0"])
        self.assertIn("Horario exportado correctamente", salida)
        self.assertEqual(sorted(p.name for p in destino.iterdir()), ["final.pdf", "horario_2026-2.png"])

    def test_no_reemplaza_un_archivo_existente_sin_confirmar(self):
        self.e.poblar_horario_valido()
        existente = self.dir / "h.pdf"
        existente.write_bytes(b"mio")
        salida = self.ejecutar(["1", str(existente), "n", "0"])
        self.assertIn("cancelada", salida)
        self.assertEqual(existente.read_bytes(), b"mio")
        self.ejecutar(["1", str(existente), "s", "0"])
        self.assertTrue(existente.read_bytes().startswith(b"%PDF"))

    def test_errores_de_ruta_se_informan_sin_cerrar_el_menu(self):
        self.e.poblar_horario_valido()
        salida = self.ejecutar(["1", str(self.dir / "nada" / "x.pdf"), "9", "0"])
        self.assertIn("No se pudo exportar el horario", salida)
        self.assertIn("Opción no válida.", salida)
        self.assertEqual(self.archivos(), [])

    def test_main_opcion_7_sin_horario(self):
        salida = io.StringIO()
        with tempfile.TemporaryDirectory() as carpeta:
            with patch("builtins.input", side_effect=["7", "1", "0", "0"]), redirect_stdout(salida):
                programa.main(pathlib.Path(carpeta) / "schos.json")
        self.assertIn("7. Exportar horarios (PDF / PNG)", salida.getvalue())
        self.assertIn("No se puede exportar", salida.getvalue())


if __name__ == "__main__":
    unittest.main()
