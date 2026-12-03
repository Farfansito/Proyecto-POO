# Contrato de integración del generador de horarios

Responsables: Richard (generador y GestorHorarios) y Aníbal (aulas y disponibilidad).

## Entradas

| Entrada | Quién la entrega | Detalle |
| --- | --- | --- |
| Periodo ABIERTO con paralelos | Kevin / sistema | Cada paralelo conoce su nivel, jornada y cupo. |
| Asignaturas del nivel | Kevin | Horas teóricas y prácticas **por semana**; equipos requeridos por tipo de sesión. |
| Candidatos materia-docente | Kevin | `{código de asignatura: (docentes)}`, escrito de forma explícita. No se deduce de `Docente.especialidad`. |
| Docentes | Tanya / sistema | Disponibilidad por día y horas, máximo semanal. |
| Aulas | Aníbal | Aforo, tipo, equipos y jornadas habilitadas. |
| Configuración | Richard | `ConfiguracionGenerador`: duración de bloque (120 min), paso (60 min), tope de pasos y de segundos. |

## Salida

`ResultadoGeneracion` con:

- `propuesta`: `PropuestaHorario` (tupla de `BloquePropuesto`) o `None`.
- `motivo`: texto que explica el éxito o por qué no hay horario.
- `nodos_explorados`, `limite_alcanzado`, `paralelos_omitidos`.

La propuesta solo contiene códigos y horas. No referencia objetos vivos.

## Estado del horario vigente

1. `generar()` **no modifica nada**: trabaja con asignaciones y bloques temporales.
2. Solo se planifican los paralelos sin asignaciones. Los que ya tienen asignaciones se respetan como horario vigente (sus docentes y aulas ocupados) y se informan en `paralelos_omitidos`.
3. `aceptar()` aplica la propuesta con el `GestorHorarios`, que vuelve a validar cada regla. Es todo o nada: ante cualquier error se revierte y el sistema queda como estaba.
4. Si no hay propuesta, no queda nada pendiente y la planificación previa permanece intacta.

## Reglas duras (las mismas que valida el gestor)

Aula registrada, dentro de la jornada del paralelo, aforo mayor o igual que el cupo, aula habilitada en la jornada, tipo de sesión admitido, equipamiento del laboratorio, equipos requeridos por la asignatura, disponibilidad del docente, sin cruces de docente ni paralelo, aula libre (incluidas las reservas de la propia propuesta), horas exactas por tipo y máximo semanal del docente.

## Integración en Tkinter

En **Planificación**, se configura y persiste una lista explícita de docentes candidatos por asignatura. El botón **Generar propuesta** llama a `ServicioGeneracion.generar()` y muestra un resumen y una tabla de bloques para revisar.

**Aceptar y guardar** aplica la propuesta con `ServicioGeneracion.aceptar()` (revalidando las reglas) y persiste el sistema. **Descartar** o cerrar la ventana olvida la propuesta sin cambiar la planificación. Si falla la generación, se muestra el motivo y el estado vigente se conserva. La alternativa de consola continúa con bloques manuales.
