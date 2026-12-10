# Arquitectura

`template` reúne archivos de repositorio y utilidades independientes. No es un sistema de compilación ni define las herramientas de los proyectos creados a partir de él.

## Componentes

| Ruta                   | Responsabilidad                              | Límite                                             |
| ---------------------- | -------------------------------------------- | -------------------------------------------------- |
| `.github/`             | GitHub Actions y formularios de colaboración | Automatización alojada                             |
| `assets/brand/`        | Recursos de identidad personal               | Opcionales en proyectos derivados                  |
| `docs/`                | Convenciones y guías técnicas                | Fuente en inglés; traducciones en `docs/es/`       |
| `scripts/lib/`         | Funciones compartidas de Bash                | No ejecuta tareas al cargarse                      |
| `scripts/development/` | Utilidades de solo lectura                   | No modifica el repositorio                         |
| `scripts/maintenance/` | Mantenimiento y validación                   | Opera sobre el directorio indicado                 |
| `src/`                 | Punto de partida para el código fuente       | No impone lenguaje ni framework                    |
| `tests/`               | Pruebas de scripts                           | Usa directorios temporales aislados cuando procede |
| `template-site/`       | Portal documental de este repositorio        | Solo se publica desde el repositorio original      |

## Reglas de diseño

- Preferir Bash y utilidades del sistema para tareas sencillas.
- No instalar paquetes automáticamente desde scripts de mantenimiento.
- Permitir previsualizar las operaciones que escriben archivos o pedir confirmación.
- Mantener la salida determinista y limitada al repositorio seleccionado.
- No asumir lenguaje, compilador, runtime ni gestor de paquetes.
