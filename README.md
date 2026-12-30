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
  <a href="https://elcorreo-ten.vercel.app/"><img alt="Vercel" src="https://img.shields.io/badge/Vercel-web-000000?logo=vercel&logoColor=white"></a>
</p>

<p align="center">
  <img src="docs/demo.gif" alt="Recorrido por la app: portada, salto a sección, búsqueda y zoom" width="900">
</p>

---

## ¿Qué es?

Una pequeña app que extrae las noticias de las principales secciones de El Correo y las
muestra en un **digest visual**: tarjetas con imagen, titular y entradilla, agrupadas por
sección y con un enlace a la noticia original. Funciona como **app de escritorio**
(macOS y Windows) o como **web** en [Vercel](https://elcorreo-ten.vercel.app/).

## Características

| | |
|---|---|
| 🗂️ **13 secciones** | Bizkaia, Política, Mundo, Economía, Deportes, Athletic, Sociedad, Salud, Tecnología, Cultura, Vivir, Gente & Estilo y XL Semanal |
| 🆕 **Portada** | Todas las noticias juntas, sin repetidas, de la más reciente a la más antigua, con su sección y la hora de publicación. Los horóscopos no salen aquí, solo en su sección |
| 🧭 **Filtro por sección** | Los botones de arriba muestran solo las noticias de una sección (también ordenadas por fecha); la elegida se guarda en la URL (`#mundo`) |
| 📖 **Vista de lectura** | Al pulsar una noticia se abre dentro de la web con titular, fotos y el texto que El Correo muestra sin suscripción, y un enlace al original al final |
| 🔍 **Búsqueda instantánea** | Filtra por titular o entradilla mientras escribes, dentro de la vista elegida (en la Portada, en todas) |
| 🔠 **Zoom de texto** | `⌘ +` / `⌘ −` / `⌘ 0` (o `Ctrl` en Windows); se recuerda entre sesiones |
| 🚫 **Sin publicidad** | Filtra anuncios, contenido patrocinado y avisos de suscripción |
| ⚡ **Rápido** | Scraping en paralelo de todas las secciones y caché en memoria de 5 minutos |
| 🖼️ **Imágenes siempre visibles** | En la web se piden directas al CDN de El Correo; si alguna falla (y en la app de escritorio) pasan por un proxy integrado que evita bloqueos por *Referer* |
| 📱 **Responsive** | Se adapta a móvil, tablet y escritorio |
| 🧱 **Columnas a elegir** | Añade `?columnas=1` a la URL para ver las noticias en una sola columna ([ejemplo](https://elcorreo-ten.vercel.app/?columnas=1)); admite de 1 a 6 |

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

- **[scraper.py](scraper.py)** — descarga cada sección, extrae titular, entradilla, imagen y enlace, lee la fecha de publicación de la cabecera de cada noticia (en paralelo y con caché, porque la del listado y la de la URL no son fiables) y descarta anuncios y contenido patrocinado.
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

## Versión web en Vercel

La web está en **https://elcorreo-ten.vercel.app/** (plan Hobby de Vercel, gratuito). Vercel ejecuta la misma app Flask
(`app.py`) y la despliega sola en cada `git push` a `main`; cada rama tiene además su URL de vista previa.
No hay tareas programadas: las noticias se descargan cuando alguien abre la web.

```
┌───────────┐  noticias.json  ┌──────────────┐  si la copia tiene  ┌──────────┐            ┌───────────────┐
│ Navegador │ ──────────────▶ │ CDN Vercel   │ ── más de 5 min ──▶ │ Flask    │ ─────────▶ │ elcorreo.com  │
│           │ ◀── al momento ─│ última copia │ ◀─ (en 2.º plano) ─ │ (app.py) │ ◀───────── │ (13 secciones)│
└───────────┘                 └──────────────┘                     └──────────┘            └───────────────┘
```

- `/noticias.json` lleva `Cache-Control: s-maxage=300, stale-while-revalidate`: el CDN responde al instante
  con la última copia y la renueva en segundo plano. Si elcorreo.com falla, sigue sirviendo la anterior.
- Si la copia que llega tiene más de 10 minutos (p. ej. la primera visita del día), la página **no la enseña**:
  espera a una descarga nueva (`?fresco=1`) para no cambiar delante del lector.
- **↻ Actualizar** pide `?fresco=1`, que salta el CDN; el servidor no vuelve a descargar si la última descarga
  tiene menos de un minuto.
- Las imágenes van directas al CDN de El Correo (sin *Referer*). `/proxy/img` queda de respaldo y solo acepta
  imágenes de los dominios de El Correo.
- CSS y JS se sirven con `?v=<huella>` y caché de un año; cambian de URL al cambiar su contenido.
- **Vista de lectura** (`/leer?url=…` + `/api/articulo`, extracción en [`articulo.py`](articulo.py)): solo noticias
  de elcorreo.com y solo el texto visible sin suscripción; en las de pago se omite la parte marcada como
  `.paywall` y se avisa. En Vercel exige la clave personal de la variable `CLAVE_LECTURA`: se abre una vez
  `https://elcorreo-ten.vercel.app/?clave=…`, la web la guarda en el navegador y la quita de la URL.
  Sin clave guardada, las noticias se abren en elcorreo.com.
- Python 3.12 (fijado en `.python-version`) y dependencias de `requirements.txt`. No hace falta `vercel.json`.

## Estructura

```
app.py              Servidor Flask (API, caché, proxy de imágenes)
scraper.py          Extracción de noticias por secciones
articulo.py         Texto de una noticia para la vista de lectura
templates/          HTML
static/             CSS y JavaScript
iniciar.command     Lanzador macOS          build_mac.command   Genera ElCorreo.app
iniciar.bat         Lanzador Windows        build.bat           Genera ElCorreo.exe
iniciar_web.bat     Solo servidor (Windows) docs/               Capturas y migración a Vercel
```

---

<sub>Proyecto personal sin relación con El Correo ni con Vocento. Las noticias e imágenes
pertenecen a sus autores; la app solo enlaza a la fuente original.</sub>
