# Estructura del repositorio

La estructura es una referencia, no una lista obligatoria de directorios. Conserva solo lo que use el proyecto y sigue las convenciones de su ecosistema cuando corresponda.

| Ruta                                            | Incluida aquí         | Función                                                                       |
| ----------------------------------------------- | --------------------- | ----------------------------------------------------------------------------- |
| `.github/`                                      | Sí                    | CI, formularios, plantilla de pull request y configuración de actualizaciones |
| `assets/`                                       | Sí                    | Recursos de marca personales; opcionales en proyectos derivados               |
| `docs/`                                         | Sí                    | Guías técnicas y traducciones al español                                      |
| `scripts/`                                      | Sí                    | Utilidades reutilizables de Bash                                              |
| `src/`                                          | Sí                    | Punto de partida vacío para el código fuente                                  |
| `tests/`                                        | Sí                    | Pruebas de los scripts incluidos                                              |
| `template-site/`                                | Solo este repositorio | Sitio documental bilingüe y herramientas locales                              |
| `README.md`                                     | Sí                    | Introducción y uso del proyecto                                               |
| `LICENSE`                                       | Sí                    | Licencia MIT                                                                  |
| `.editorconfig`, `.gitattributes`, `.gitignore` | Sí                    | Valores por defecto del editor y Git                                          |

El sitio documental y su workflow de Pages están restringidos a `carloslurquim/template`. Un repositorio creado desde esta plantilla puede eliminar `template-site/`, `.github/workflows/pages.yml` y la entrada npm correspondiente de Dependabot sin afectar a su propia web.
