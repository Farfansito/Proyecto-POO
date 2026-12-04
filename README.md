# SCHOS — Sistema de Organización de Horarios Académicos

Aplicación de escritorio con CustomTkinter, basada en Tkinter, y alternativa de consola para gestionar periodos, recursos académicos, personas, aulas, horarios y matrículas.

## Requisitos

- Python 3.10 o superior.
- CustomTkinter 6.0.0 para la interfaz de escritorio.
- reportlab para exportar a PDF.
- pillow para exportar a PNG.

Instala las dependencias desde la raíz del repositorio:

~~~console
py -m pip install -r requirements.txt
~~~

## Ejecución

Interfaz grafica (recomendada):

~~~console
py interfaz_tkinter.py
~~~

Interfaz de consola:

~~~console
py main.py
~~~

## Flujo principal

1. En **Académico**, crea y abre el periodo; registra niveles, asignaturas y paralelos.
2. En **Personas y aulas**, registra docentes con disponibilidad, estudiantes y aulas.
3. En **Planificación**, configura para cada asignatura los docentes habilitados para la generación. La matriz se guarda con los datos JSON.
4. Puedes asignar y programar bloques manualmente, o generar una propuesta, revisarla y aceptarla o descartarla. Solo se generan paralelos sin asignaciones.
5. En **Matrícula**, registra solicitudes y confirma estudiantes en paralelos.
6. Guarda los cambios y exporta los horarios como PDF o PNG.

Las horas teóricas y prácticas se ingresan por semana. La propuesta no modifica la planificación hasta que se acepta.

## Periodos académicos

- Al iniciar, SCHOS carga el periodo no inhabilitado con la fecha de inicio más reciente.
- El selector **Periodo** de la barra superior cambia de periodo; antes de cambiar se guarda el actual y solo se reescribe el archivo de ese periodo.
- En **Académico → Periodos académicos** se puede inhabilitar el periodo activo (conserva todos sus datos) y volver a habilitar cualquier periodo inhabilitado.
- En **Planificación → Horario del periodo** se selecciona un bloque de la tabla y se elimina de forma individual con **Eliminar bloque seleccionado**; los demás bloques no cambian.

## Generador automático de horarios

Desde **Planificación** selecciona los docentes habilitados para cada asignatura y pulsa **Generar propuesta**. SCHOS muestra los bloques propuestos para revisar antes de aplicar. Puedes aceptar la propuesta o descartarla; si no existe una solución válida, el horario vigente no cambia.

El generador planifica los paralelos que aún no tienen asignaciones y conserva los ya configurados. Comprueba jornada, carga semanal, disponibilidad docente, capacidad y equipamiento de aulas, cruces y horas requeridas. La reducción de huecos es una heurística, no una garantía de horario óptimo.

La demostracion automatizada del generador tambien se puede ejecutar sin tocar los datos locales:

~~~console
py demo_generador.py
py demo_generador.py --conflicto
~~~

La primera orden genera, acepta, valida, guarda, recarga y exporta un escenario temporal. La segunda muestra el diagnostico de un caso sin solucion. El contrato tecnico esta en `docs/contrato_generador.md`.

## Guardar y cargar datos

SCHOS guarda sus datos dentro de `datos/`, con un archivo JSON por periodo académico:

| Archivo | Contenido |
| --- | --- |
| `administrativo.json` | Docentes, estudiantes, administradores y contadores de IDs. |
| `inhabilitados.json` | Periodos académicos inhabilitados (código, nombre, fechas y motivo). |
| `periodos/<periodo>.json` | Niveles, paralelos, asignaturas (con sus docentes candidatos), recursos (aulas), asignaciones docentes, horarios y matrículas de ese periodo. Ej.: `periodos/2027-1.json`. |

Los docentes y estudiantes tienen su ficha solo en `administrativo.json`; los periodos los referencian por ID. Al crear un periodo se genera su archivo automáticamente (parte del catálogo vigente) y, desde entonces, sus cambios no afectan a los demás periodos. Al iniciar se carga `administrativo.json` y únicamente el periodo seleccionado (`AlmacenJSON.cargar(periodo)`; sin indicarlo, el más reciente no inhabilitado; `periodos_disponibles()` los lista). Las relaciones usan identificadores estables y se validan al guardar y al cargar: si una referencia está rota, no se escribe ni se carga nada. Guardar solo reescribe los archivos que cambiaron, deja una copia `.bak` y, si un reemplazo falla, restaura los demás.

**Migración automática.** Si existen datos de versiones anteriores (`datos/schos.json` o los cuatro archivos `administrativo/recursos/asignaciones_horario/inhabilitados`), se reparten en la nueva estructura al primer arranque: se valida que el reparto reproduzca exactamente los datos originales, los archivos reemplazados se copian antes a `datos/respaldo_migracion/`, se vuelven a leer los archivos nuevos y solo entonces se retiran los archivos antiguos que ya no se usan. Si algo falla, se restauran los datos originales. `schos.json` nunca se modifica. El repositorio incluye datos de demostración versionados en `datos/`, además del archivo heredado `datos/schos.json` y respaldos. Al usar el sistema, esos archivos pueden aparecer como modificados en Git. Antes de descartar cambios o actualizar, respalda la carpeta `datos/`.

En **Configuración académica** (o en consola, *Recursos académicos → 8*) se puede inhabilitar el periodo activo. Se registra en `inhabilitados.json` y sus paralelos, asignaciones, horarios y matrículas se conservan con los mismos IDs en su archivo de `periodos/` y el periodo deja de ser el activo: no admite nuevas asignaciones, horarios ni generación automática, y su código no puede volver a crearse. Se consultan en la tarjeta *Periodos inhabilitados* (consola: opción 9). Nada se elimina automáticamente.

## Exportar horarios

En Tkinter, abre **Exportar horarios** y elige PDF o PNG. En consola, selecciona **7. Exportar horarios**, elige el formato e indica una carpeta o un archivo de destino. Si presionas Enter, el archivo se guarda en la carpeta actual con el nombre sugerido por el programa. La carpeta de destino debe existir.

## Estructura

- `interfaz_tkinter.py`: interfaz gráfica con planificación, propuesta de generación, matrícula y exportación.
- `ui/tema_schos.py`: colores, tipografías y componentes base del tema (botones, campos, tablas).
- `ui/componentes_schos.py`: barra lateral, barra superior, tarjetas estadísticas y banner.
- `ui/iconos_schos.py`: iconos dibujados con Pillow (sin archivos externos).
- `ui/dialogos_schos.py`: ventanas emergentes con el mismo estilo visual.
- `main.py` y `menu_*.py`: alternativa de consola para los flujos manuales.
- `modelos/`: entidades academicas, personas, aulas, horarios y matriculas.
- `servicios/`: validacion, generacion, matricula, persistencia y exportacion.
- `persistencia.py`: serializacion y recuperacion del sistema en JSON.
- `pruebas/`: pruebas automatizadas.

## Estado y limites

La matriz de compatibilidad asignatura-docente se define explícitamente; no se deduce de la especialidad escrita en el perfil. El generador busca una propuesta válida dentro de límites de tiempo y nodos, y no asegura que el resultado sea óptimo. La consola conserva la planificación manual; la generación y su vista previa están disponibles en Tkinter.

## Pruebas

~~~console
py -m unittest discover -s pruebas -v
~~~

## Trabajo en equipo

Cada integrante trabaja en una rama, realiza commits descriptivos y abre un pull request para revisión antes de integrar los cambios en main.
