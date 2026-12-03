# SCHOS — Sistema de Organización de Horarios Académicos

Aplicación de consola para registrar periodos, recursos académicos, personas, aulas, horarios y matrículas.

## Requisitos

- Python 3.10 o superior.
- reportlab para exportar a PDF.
- pillow para exportar a PNG.

Instala las dependencias desde la raíz del repositorio:

~~~console
py -m pip install -r requirements.txt
~~~

## Ejecutar

~~~console
py main.py
~~~

## Flujo principal

1. En **Recursos académicos**, crea el periodo y ábrelo. Registra un nivel, una asignatura, asóciala al nivel y crea un paralelo.
2. En **Personas y espacios**, registra docentes con sus disponibilidades, estudiantes y aulas.
3. En **Planificación**, asigna una asignatura y un docente al paralelo, agrega los bloques horarios y valida que se cumplan las horas requeridas.
4. En **Matrícula**, matricula al estudiante en un paralelo y consulta su horario.
5. Usa **Guardar** para conservar los datos y **Exportar horarios** para generar un PDF o PNG.

Las horas de teoría y práctica de cada asignatura se ingresan **por semana**. Los bloques del horario se programan manualmente desde el menú de planificación.

## Generador automático de horarios

El generador propone un horario completo (día, hora, docente y aula) para los paralelos que aún no tienen asignaciones. Una propuesta no cambia nada hasta que se acepta, y si no existe una propuesta válida informa el motivo y deja intacta la planificación.

~~~console
py demo_generador.py
py demo_generador.py --conflicto
~~~

La primera orden genera, acepta, guarda, recarga y exporta el escenario de demostración. La segunda muestra el diagnóstico de un caso sin solución. Los detalles del contrato y sus límites están en docs/contrato_generador.md.

La reducción de huecos es una heurística: no se afirma que el horario sea el mejor posible.

## Guardar y cargar datos

Al iniciar, SCHOS carga el archivo datos/schos.json si existe. La opción **6. Guardar** almacena el estado actual. Si el archivo ya existía, se crea o actualiza el respaldo datos/schos.json.bak.

Si el JSON no se puede leer o no es compatible, el programa informa el error y no reemplaza los datos con un sistema vacío. El JSON y sus respaldos son datos locales excluidos de Git.

## Exportar horarios

Desde el menú principal selecciona **7. Exportar horarios**, elige PDF o PNG e indica una carpeta o un archivo de destino. Si presionas Enter, el archivo se guarda en la carpeta actual con el nombre sugerido por el programa. La carpeta de destino debe existir.

## Estructura

- main.py: menú principal y recursos académicos.
- menu_personas_espacios.py: registro de docentes, estudiantes y aulas.
- menu_planificacion.py: asignaciones, bloques y validación.
- menu_matricula.py: matrícula y consulta de horarios.
- menu_exportacion.py: exportación PDF/PNG.
- modelos/: entidades académicas, personas, aulas, horarios y matrículas.
- servicios/: reglas de planificación, matrícula, persistencia y exportación.
- persistencia.py: serialización y recuperación del sistema en JSON.
- pruebas/: pruebas automatizadas.

## Alcance pendiente

La planificación es manual. La generación automática u optimización de horarios y una interfaz gráfica Tkinter todavía no están integradas.

## Pruebas

~~~console
py -m unittest discover -s pruebas -v
~~~

## Trabajo en equipo

Cada integrante trabaja en una rama, realiza commits descriptivos y abre un pull request para revisión antes de integrar los cambios en main.
