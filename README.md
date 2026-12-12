<h1 align="center">📰 El Correo — Digest diario</h1>

<p align="center">
  Toda la portada de <a href="https://www.elcorreo.com">elcorreo.com</a> en una sola página limpia,
  organizada por secciones, sin anuncios ni muros de suscripción.
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white">
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3.0-000000?logo=flask&logoColor=white">
  <img alt="macOS" src="https://img.shields.io/badge/macOS-app_nativa-000000?logo=apple&logoColor=white">
  <img alt="Windows" src="https://img.shields.io/badge/Windows-.exe-0078D6?logo=windows&logoColor=white">
  <img alt="Render" src="https://img.shields.io/badge/Render-deploy-46E3B7?logo=render&logoColor=white">
  <a href="https://vicnaranja.github.io/ElCorreo/"><img alt="GitHub Pages" src="https://img.shields.io/badge/GitHub_Pages-web-222222?logo=github&logoColor=white"></a>
</p>

<p align="center">
  <img src="docs/demo.gif" alt="Recorrido por la app: portada, salto a sección, búsqueda y zoom" width="900">
</p>

---

## ¿Qué es?

Una pequeña app que extrae las noticias de las principales secciones de El Correo y las
muestra en un **digest visual**: tarjetas con imagen, titular y entradilla, agrupadas por
sección y con un enlace a la noticia original. Funciona como **app de escritorio**
(macOS y Windows) o como **web** en [GitHub Pages](https://vicnaranja.github.io/ElCorreo/)
(también desplegable en Render).

## Características

| | |
|---|---|
| 🗂️ **13 secciones** | Bizkaia, Política, Mundo, Economía, Deportes, Athletic, Sociedad, Salud, Tecnología, Cultura, Vivir, Gente & Estilo y XL Semanal |
| 🧭 **Barra de salto** | Navega a cualquier sección con un clic; cada una con su color |
| 🔍 **Búsqueda instantánea** | Filtra por titular o entradilla mientras escribes y oculta las secciones sin resultados |
| ↕️ **Secciones plegables** | Pulsa la cabecera de una sección para ocultarla o mostrarla |
| 🔠 **Zoom de texto** | `⌘ +` / `⌘ −` / `⌘ 0` (o `Ctrl` en Windows); se recuerda entre sesiones |
| 🚫 **Sin publicidad** | Filtra anuncios, contenido patrocinado y avisos de suscripción |
| ⚡ **Rápido** | Scraping en paralelo de todas las secciones y caché en memoria de 5 minutos |
| 🖼️ **Imágenes siempre visibles** | Proxy de imágenes integrado que evita bloqueos por *Referer* |
| 📱 **Responsive** | Se adapta a móvil, tablet y escritorio |
| 🧱 **Columnas a elegir** | Añade `?columnas=1` a la URL para ver las noticias en una sola columna ([ejemplo](https://vicnaranja.github.io/ElCorreo/?columnas=1)); admite de 1 a 6 |

## Capturas

<table>
  <tr>
    <td width="68%"><img src="docs/portada.png" alt="Portada con la sección Bizkaia"></td>
    <td rowspan="2" align="center"><img src="docs/movil.png" alt="Vista en móvil" width="260"></td>
  </tr>
  <tr>
    <td><img src="docs/busqueda.png" alt="Búsqueda de 'Bilbao'"></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><em>Portada · Búsqueda en tiempo real · Vista móvil</em></td>
  </tr>
</table>

<p align="center">
  <img src="docs/seccion.png" alt="Sección Athletic" width="680"><br>
  <em>Sección Athletic tras usar la barra de salto</em>
</p>

## Cómo funciona

```
┌──────────────┐   /api/noticias   ┌──────────────┐  6 hilos en paralelo  ┌───────────────┐
│  Navegador / │ ────────────────▶ │  Flask       │ ────────────────────▶ │ elcorreo.com  │
│  pywebview   │ ◀──────────────── │  (app.py)    │ ◀──────────────────── │ (13 secciones)│
└──────────────┘   JSON (caché 5') └──────┬───────┘   BeautifulSoup+lxml  └───────────────┘
        │                                 │
        └──── /proxy/img?url=… ───────────┘  (añade el Referer correcto a las imágenes)
```

- **[scraper.py](scraper.py)** — descarga cada sección, extrae titular, entradilla, imagen y enlace, y descarta anuncios.
- **[app.py](app.py)** — servidor Flask con la API, la caché y el proxy de imágenes. En local abre una ventana nativa con `pywebview`.
- **[templates/](templates/) + [static/](static/)** — frontend en HTML/CSS/JS sin dependencias.

## Uso local

Requiere **Python 3.9+**.

### macOS

Doble clic en `iniciar.command`. La primera vez crea un entorno virtual en
`~/.venvs/elcorreo` e instala las dependencias; después abre la app en una ventana nativa.

> Si macOS lo bloquea: clic derecho → **Abrir**.
> En macOS la app usa el puerto **5010** (el 5000 lo ocupa el Receptor de AirPlay):
> también puedes abrirla en `http://localhost:5010`.

### Windows

Doble clic en `iniciar.bat`, o bien:

```bash
pip install -r requirements.txt
python app.py
```

## Generar la aplicación

| Plataforma | Comando | Resultado |
|---|---|---|
| macOS | doble clic en `build_mac.command` | `dist/ElCorreo.app` (arrástralo a Aplicaciones) |
| Windows | `build.bat` | `dist/ElCorreo.exe` (no necesita Python) |

Ambas se generan con PyInstaller (`ElCorreo-mac.spec` / `ElCorreo.spec`).

## Versión web en GitHub Pages

La web pública es una versión **estática**: no hay servidor que despertar, así que carga al instante.

```
┌──────────────────────┐  cada 15 min  ┌───────────────┐
│ GitHub Actions       │ ────────────▶ │ elcorreo.com  │
│ generar_web.py       │ ◀──────────── │ (13 secciones)│
└──────────┬───────────┘               └───────────────┘
           │ publica index.html + static/ + noticias.json
           ▼
┌──────────────────────┐   el navegador solo lee noticias.json;
│ GitHub Pages         │   las imágenes se piden al CDN sin Referer
└──────────────────────┘
```

- El workflow [`.github/workflows/pages.yml`](.github/workflows/pages.yml) se ejecuta cada 15 minutos,
  al subir cambios a `main` y a mano desde la pestaña **Actions**.
- [`generar_web.py`](generar_web.py) usa el mismo `scraper.py` que la app y deja la web en `_site/`.
- Si no consigue ninguna noticia, falla sin publicar y sigue en línea la versión anterior.

**Activarla (una sola vez):**

1. En el repo: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
2. En **Actions → Publicar en GitHub Pages → Run workflow** para la primera publicación.
3. La web queda en **https://vicnaranja.github.io/ElCorreo/**.

**A tener en cuenta:**

- GitHub puede retrasar unos minutos las ejecuciones programadas en horas de mucha carga.
- En repos públicos, GitHub **desactiva las tareas programadas tras 60 días sin actividad** en el repo.
  Para evitarlo, [`.github/workflows/mantener-activo.yml`](.github/workflows/mantener-activo.yml)
  revisa cada lunes la fecha del último commit y, si tiene más de 25 días, hace un commit mínimo
  (actualiza `.github/actividad.txt`). Si aun así se pausara, se reactiva desde la pestaña Actions.
- Para probarla en local: `python generar_web.py` y después `python -m http.server -d _site`.

## Despliegue en Render

El repo incluye un `Procfile` listo para Render:

```
web: gunicorn app:app --timeout 120 --workers 2
```

Con la variable de entorno `RENDER` definida la app arranca solo el servidor (sin ventana)
escuchando en `0.0.0.0:$PORT`.

## Estructura

```
app.py              Servidor Flask (API, caché, proxy de imágenes)
scraper.py          Extracción de noticias por secciones
generar_web.py      Genera la versión estática para GitHub Pages
.github/workflows/  Publicación en GitHub Pages y commit mensual de mantenimiento
templates/          HTML
static/             CSS y JavaScript
iniciar.command     Lanzador macOS          build_mac.command   Genera ElCorreo.app
iniciar.bat         Lanzador Windows        build.bat           Genera ElCorreo.exe
Procfile            Arranque en Render      docs/               Capturas del README
```

---

<sub>Proyecto personal sin relación con El Correo ni con Vocento. Las noticias e imágenes
pertenecen a sus autores; la app solo enlaza a la fuente original.</sub>
