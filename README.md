# SCHOS — Sistema de Organización de Horarios Académicos

Proyecto académico de Programación Orientada a Objetos.

## Ejecutar

Se requiere Python 3.10 o superior. Desde la raíz del repositorio:

```console
py main.py
```

## Guardar y cargar datos

Al iniciar, SCHOS carga `datos/schos.json` si existe. La opción **6. Guardar** almacena el estado actual. Si ya existía un archivo, se conserva una copia de respaldo `.bak`.

Si el JSON no se puede leer o no tiene un formato compatible, el programa muestra un error y no reemplaza los datos con un sistema vacío.

El archivo JSON y sus respaldos son datos locales y están excluidos de Git.

## Estructura

- `modelos/`: usuarios, aulas, recursos académicos, horarios y matrículas.
- `servicios/`: registro de aulas, planificación y consultas.
- `persistencia.py`: guardado y recuperación del sistema en JSON.
- `aplicacion.py`: registros y contadores de identificadores.
- `main.py`: menú de consola.
- `pruebas/`: pruebas automatizadas.

## Estado actual

El proyecto está en su etapa inicial de organización.
Las prácticas son ejemplos independientes; todavía no existe
una aplicación integrada.

## Trabajo en equipo
Cada integrante trabaja en una rama para su tarea, registra sus
avances mediante commits y abre un pull request para revisarlos
antes de incorporarlos a main.

## Instalación y dependencias
```
pip install -r requirements.txt
```
- `reportlab`: exportación del horario a PDF.
- `pillow`: exportación del horario a PNG.
- `pypdf` (opcional): solo para que las pruebas lean el texto del PDF exportado.

## Restricciones físicas de aulas
Al programar un bloque, `GestorHorarios` valida (sin modificar nada) antes de reservar:
aforo, tipo de aula, equipos requeridos por la asignatura, jornada del paralelo,
jornada habilitada del aula, disponibilidad del docente y aula libre. Si algo falla
se lanza `ValueError` con el motivo y no cambian reservas, plan ni disponibilidad.
Los equipos exigidos se declaran por tipo de sesión:
`Asignatura(..., equipos_requeridos={"TEORIA": ["Proyector"], "PRACTICA": ["PC"]})`
y las jornadas de un aula con `aula.habilitar_jornadas("MATUTINA", "VESPERTINA")`.

## Exportar horarios (PDF / PNG)
Menú principal -> **7. Exportar horarios** -> elegir PDF o PNG -> indicar carpeta o
archivo de destino (Enter usa la carpeta actual). Si no hay horario generado, se
informa y no se crea ningún archivo.

## Pruebas
```
python -m unittest discover -s pruebas -t .
```


Las opciones de recursos académicos, espacios, consulta de registros y guardado están disponibles en el menú. Las opciones generales de planificación y matrícula siguen pendientes de integración.

## Ejecutar las pruebas

```console
py -m unittest discover -s pruebas -v
```

Cada integrante trabaja en una rama para su tarea y abre un pull request para revisar los cambios antes de incorporarlos a `main`.

