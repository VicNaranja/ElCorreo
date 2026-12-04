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
</p>

<p align="center">
  <img src="docs/demo.gif" alt="Recorrido por la app: portada, salto a sección, búsqueda y zoom" width="900">
</p>

---

## ¿Qué es?

Una pequeña app que extrae las noticias de las principales secciones de El Correo y las
muestra en un **digest visual**: tarjetas con imagen, titular y entradilla, agrupadas por
sección y con un enlace a la noticia original. Funciona como **app de escritorio**
(macOS y Windows) o como **web** desplegable en Render.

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
templates/          HTML
static/             CSS y JavaScript
iniciar.command     Lanzador macOS          build_mac.command   Genera ElCorreo.app
iniciar.bat         Lanzador Windows        build.bat           Genera ElCorreo.exe
Procfile            Arranque en Render      docs/               Capturas del README
```

---

<sub>Proyecto personal sin relación con El Correo ni con Vocento. Las noticias e imágenes
pertenecen a sus autores; la app solo enlaza a la fuente original.</sub>
