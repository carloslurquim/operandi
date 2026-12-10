# template

`template` es la plantilla personal de GitHub y el conjunto de herramientas de mantenimiento de **Carlos Lurqui**. Ofrece convenciones reutilizables, archivos de GitHub, recursos de identidad visual y scripts independientes, sin imponer un lenguaje ni un framework.

## Contenido

| Ruta             | Función                                                                                     |
| ---------------- | ------------------------------------------------------------------------------------------- |
| `.github/`       | CI, formularios de incidencias, plantilla de pull request y actualizaciones de dependencias |
| `assets/brand/`  | Logotipo, monograma y banners personales                                                    |
| `docs/`          | Arquitectura, convenciones, scripts y estructura                                            |
| `scripts/`       | Herramientas locales de desarrollo y mantenimiento                                          |
| `src/`           | Punto de partida para el código fuente                                                      |
| `tests/`         | Pruebas de los scripts incluidos                                                            |
| `template-site/` | Sitio de documentación bilingüe de este repositorio                                         |

## Empezar un repositorio

1. Selecciona **Use this template** en GitHub.
2. Clona el nuevo repositorio y sustituye su README y documentación.
3. Conserva únicamente los directorios y scripts que necesite el proyecto.
4. Adapta `.gitignore`, `.gitattributes`, la licencia y CI a la tecnología elegida.

El sitio `template-site/` y su workflow de Pages pertenecen a este repositorio. El despliegue está limitado a `carloslurquim/template`; elimina esos elementos y la entrada npm de Dependabot en los repositorios derivados cuando no los necesites.

## Documentación

Las guías de arquitectura, convenciones, scripts y estructura se obtienen directamente de los archivos Markdown de este repositorio. La versión inglesa es la fuente principal y `docs/es/` contiene sus traducciones.
