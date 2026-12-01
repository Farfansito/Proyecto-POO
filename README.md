# SCHOS — Sistema de Organización de Horarios Académicos

Proyecto académico de la materia Programación Orientada a Objetos.

## Objetivo
Desarrollar un sistema para organizar horarios académicos y gestionar
la información de las clases involucradas.

## Tecnologías
- Python 3
- Git y GitHub
- Visual Studio Code

## Estructura
- modelos/: clases del sistema.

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
