# Aarón · Cómics e Historias (`comic-story-hub-aaron`)

Aplicación web desarrollada con **Python, Flask y MySQL/MariaDB** para publicar cómics e historias, ofrecer un lector por capítulos/páginas, gestionar una tienda y administrar el contenido desde un panel privado.

## Características principales

- **Catálogo público:** Listado de obras filtrables por tipo (cómic / historia escrita), estado y género.
- **Ficha de obra:** Sinopsis, metadatos, enlace externo opcional (por ejemplo, Amazon), listado de capítulos y aviso cuando aún no hay capítulos publicados.
- **Lector de capítulos y páginas:** Navegación secuencial con textos alternativos (`alt_text`) accesibles.
- **Tienda:** Catálogo de productos activos/inactivos.
- **Panel de administración:** Gestión de obras, capítulos, páginas/viñetas (con subida de archivos) y productos.

## Estructura del proyecto

- `app.py` — Punto de entrada de la aplicación Flask.
- `config.py` — Configuración de entorno y parámetros de la app.
- `db.py` — Conexión y utilidades para MySQL/MariaDB.
- `routes/` — Blueprints y rutas públicas y de administración.
- `templates/` — Plantillas Jinja2 (interfaz pública y panel admin).
- `static/` — Estilos CSS (tema oscuro) y carpeta de subidas (`uploads/`).
- `.env.example` — Plantilla de variables de entorno (sin secretos).

## Puesta en marcha en local

1. **Clonar el repositorio:**
   ```bash
   git clone [https://github.com/GitHub63Jcmc/comic-story-hub-aaron.git](https://github.com/GitHub63Jcmc/comic-story-hub-aaron.git)
   cd comic-story-hub-aaron
