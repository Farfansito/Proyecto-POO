# Historial de cambios

Este archivo registra los cambios relevantes del proyecto.

## [Unreleased]

### Added

- Rediseño visual completo de la interfaz: barra lateral con logotipo, iconos propios,
  tarjetas estadísticas, tablas con filas alternadas, formularios en rejilla y
  ventanas emergentes con el estilo de SCHOS (`ui/componentes_schos.py`,
  `ui/iconos_schos.py`, `ui/dialogos_schos.py`). Sin cambios en modelos, servicios ni persistencia.
- Se agregó el generador automático de horarios (`servicios/generador_horarios.py`),
  la propuesta inmutable (`servicios/propuesta_horario.py`), el aplicador atómico
  (`servicios/aplicador_propuesta.py`) y el servicio para la interfaz
  (`servicios/servicio_generacion.py`).
- Se agregaron `Paralelo.quitar_asignacion` y `GestorHorarios.eliminar_asignacion`,
  necesarios para revertir una propuesta que no se pudo aplicar completa.
- Se agregó `datos/escenario_generador_demo.py`, `demo_generador.py` y
  `docs/contrato_generador.md`.
- Se agregaron las pruebas de `pruebas/test_generador.py`.
- Se agregó una prueba de integración del catálogo académico que comprueba que
  el sistema, el periodo, el nivel, la asignatura y el paralelo conservan las
  mismas instancias durante el registro.
- Se documentó el escenario de integración y los contratos académicos en
  `docs/aporte_kevin.md`.
