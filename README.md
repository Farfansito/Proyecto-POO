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

Al iniciar, SCHOS carga el archivo datos/schos.json si existe. La opción **6. Guardar** almacena el estado actual. Si el archivo ya existía, se crea o actualiza el respaldo datos/schos.json.bak.

Si el JSON no se puede leer o no es compatible, el programa informa el error y no reemplaza los datos con un sistema vacío. El JSON y sus respaldos son datos locales excluidos de Git.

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
