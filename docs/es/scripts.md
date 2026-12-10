# Scripts

Los scripts aceptan `--help`. Admiten rutas con espacios. No instalan paquetes ni escriben fuera del repositorio seleccionado.

## Mantenimiento

| Script              | Uso                                  | Función                                                                 |
| ------------------- | ------------------------------------ | ----------------------------------------------------------------------- |
| `gga.sh`            | `gga.sh [DIR] [--dry-run] [--yes]`   | Genera `.gitattributes` a partir de archivos versionados y no ignorados |
| `license-year.sh`   | `license-year.sh [DIR] [--dry-run]`  | Actualiza el año de copyright de `LICENSE`                              |
| `license-check.sh`  | `license-check.sh [DIR]`             | Comprueba el texto MIT, el titular y el año                             |
| `workflow-check.sh` | `workflow-check.sh [DIR] [--strict]` | Valida YAML y sintaxis de GitHub Actions                                |
| `repo-check.sh`     | `repo-check.sh [DIR]`                | Comprueba archivos, scripts, licencia e higiene                         |

`gga.sh` pide confirmación antes de reemplazar un `.gitattributes` existente; usa `--yes` para hacerlo sin interacción. `--dry-run` muestra el resultado sin escribirlo.

## Desarrollo

| Script         | Uso                                 | Función                                  |
| -------------- | ----------------------------------- | ---------------------------------------- |
| `tree.sh`      | `tree.sh [DIR] [--depth N] [--all]` | Muestra un árbol compacto del directorio |
| `tests/run.sh` | `bash tests/run.sh`                 | Ejecuta las suites de pruebas de shell   |

## Validadores opcionales

| Herramienta  | Función                                              |
| ------------ | ---------------------------------------------------- |
| `shellcheck` | Análisis estático de shell                           |
| `shfmt`      | Formato de shell                                     |
| `actionlint` | Validación de GitHub Actions                         |
| `yamllint`   | Estilo y sintaxis YAML                               |
| `zizmor`     | Auditoría de seguridad offline opcional de workflows |

Los scripts informan cuando una herramienta opcional no está disponible. Nunca la instalan automáticamente.
