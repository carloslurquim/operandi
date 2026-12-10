# Convenciones del repositorio

Estos valores describen cómo organiza Carlos Lurqui sus repositorios personales de software. Las convenciones propias del ecosistema del proyecto tienen prioridad cuando sean más adecuadas.

| Área               | Criterio                                                                           |
| ------------------ | ---------------------------------------------------------------------------------- |
| Documentación      | Inglés; traducciones al español en `docs/es/` cuando sean útiles                   |
| Nombres            | Descriptivos y con módulos pequeños y enfocados                                    |
| Estructura         | Seguir el ecosistema; `src/` y `tests/` son puntos de partida, no requisitos       |
| Shell              | Bash, flujo explícito y scripts compatibles con ShellCheck                         |
| Formato            | Usar el formateador del lenguaje; el sitio documental usa Prettier con tabuladores |
| Dependencias       | Añadir una dependencia solo cuando aporte una ventaja concreta                     |
| Archivos generados | Mantener compilaciones, cachés y dependencias locales fuera de Git                 |
| Texto              | UTF-8, finales de línea LF y salto de línea final                                  |
| Licencia           | MIT por defecto, copyright de Carlos Lurqui                                        |
| CI                 | Validar las herramientas realmente utilizadas; evitar matrices irrelevantes        |

## Alcance de la documentación

El `README.md` raíz presenta el proyecto y su uso básico. `docs/` contiene material técnico que aporta información adicional. Elimina las instrucciones heredadas que no correspondan a cada proyecto derivado.
