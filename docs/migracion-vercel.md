# Migración de ElCorreo a Vercel — documento de traspaso

> Para continuar en Visual Studio con Claude Code: abre el repo en la rama `vercel` y pide
> «Lee `docs/migracion-vercel.md` y empieza por el paso 1».

## 1. De dónde venimos

- **App original:** Flask (`app.py`) + `scraper.py` + frontend sin dependencias (`templates/index.html`, `static/`).
  Se usa como app de escritorio (pywebview, `iniciar.command`, `ElCorreo.app` con PyInstaller) y se podía desplegar en Render (`Procfile`).
- **Problema con Render (gratis):** el servicio se duerme tras 15 min sin visitas (hasta 1 min en despertar) y,
  además, al despertar descarga las 13 secciones antes de responder.
- **Solución probada (12-dic-2026), hoy en `main` (`d54e82f`):** versión estática en GitHub Pages
  (https://vicnaranja.github.io/ElCorreo/, la ruta distingue mayúsculas).
  - `generar_web.py` ejecuta el scraper y genera `_site/` (`index.html`, `static/` con `?v=<hash>` para saltar
    la caché de 10 min de Pages, y `noticias.json`). Si no obtiene ninguna noticia, falla y no publica.
  - `.github/workflows/pages.yml`: cron cada 15 min (minutos 7, 22, 37, 52) + push a `main` + manual.
  - `.github/workflows/mantener-activo.yml`: cada lunes, commit mínimo si el repo lleva >25 días sin commits
    (GitHub pausa los cron de repos públicos tras 60 días sin actividad).
  - Frontend: lee `noticias.json` (ruta relativa); el campo `proxy_img` decide si las imágenes van por
    `/proxy/img` (Flask) o directas al CDN con `referrerpolicy="no-referrer"` (web estática); el pie muestra
    `generado` («hace X min»); parámetro `?columnas=N` (1–6) para fijar columnas.
  - `app.py` sirve `/api/noticias` y también `/noticias.json`, con `generado` y `proxy_img: True`.
  - Filtro de anuncios corregido para «Suscríbete» (`suscr[ií][pbó]`). Falso positivo conocido: titulares
    reales con «suscribió».

## 2. Por qué cambiamos a Vercel

- **El cron de GitHub no es fiable para esto:** del 12-dic 19:08 UTC al 16-dic 06:25 UTC solo hubo
  **5 ejecuciones programadas** de unas 330 esperadas, y la de mantenimiento del lunes no se ejecutó.
  Desactivar y reactivar el workflow no lo arregló.
- **El botón «Actualizar» en la web estática no actualiza nada:** solo recarga el último `noticias.json`.
- **No se quiere añadir más servicios** (se descartó Cloudflare como despertador).
- **Decisión:** un solo servidor como con Render, pero sin su lentitud → **Vercel (plan Hobby, gratis)**
  ejecutando la app Flask. Quedan solo GitHub (código) + Vercel (ejecución, despliegue automático en cada push).

### Datos del plan Hobby (comprobados en la documentación de Vercel, dic-2026)
- Gratis, solo **uso personal no comercial**. No hay pago por uso: si se superan los límites, **pausa el
  proyecto 30 días** (en sus foros hay quejas de que cuesta reactivarlo).
- Incluido al mes: **1.000.000 de invocaciones**, **4 h de CPU activa**, **100 GB de transferencia**.
- Cron en Hobby: **1 vez al día** con ±59 min → no sirve para refrescar cada 15 min (no hace falta: ver diseño).
- Vercel detecta Flask sin configuración: busca el fichero que exporta la instancia WSGI `app`.
- El CDN de Vercel cachea respuestas de funciones si llevan `s-maxage`, y admite `stale-while-revalidate`
  y `stale-if-error` (se consumen en el proxy; el navegador no los ve).
- Docs: https://vercel.com/docs/plans/hobby · https://vercel.com/docs/frameworks/backend/flask ·
  https://vercel.com/docs/caching/cache-control-headers

## 3. Diseño objetivo

- **Sin tareas programadas.** Las noticias se renuevan cuando alguien abre la web:
  - `/api/noticias` (y `/noticias.json`) responden con
    `Cache-Control: public, max-age=0, s-maxage=300, stale-while-revalidate=86400, stale-if-error=86400`.
    El CDN sirve al instante la última copia y la renueva en segundo plano.
  - En el frontend: mostrar al instante lo que devuelva el CDN; si `generado` tiene más de ~10 min, pedir
    una versión fresca (petición que salte el CDN) y repintar sola en unos segundos.
- **Botón «Actualizar»:** petición que salte el CDN (p. ej. `noticias.json?fresco=1`) y que la función atienda
  ignorando su caché en memoria, **con límite** (no volver a descargar elcorreo.com si la última descarga
  tiene menos de ~60 s) y `Cache-Control: no-store`.
- **Imágenes sin proxy** si se confirma que se ven directas (ver preguntas pendientes): así no gastan cuota de
  Vercel. En cualquier caso, **cerrar el proxy abierto** de `/proxy/img`: hoy la lista `allowed_domains` no se
  aplica (`pass`); debe devolver 403 si el dominio no está en la lista.
- La app de escritorio debe seguir funcionando igual (`python app.py` abre pywebview en el puerto 5010).

## 4. Pasos

> **Estado (16-dic-2026):** pasos 1 a 6 hechos. La web está en producción en **https://elcorreo-ten.vercel.app/**
> (proyecto `el-correo` del equipo VIC, plan Hobby), desplegada automáticamente desde `main`.
> GitHub Pages y Render retirados. Paso 7 (vista de lectura) hecho. Por decisión de Vic, sin `CLAVE_LECTURA`:
> la lectura está abierta (`lectura: libre`); para cerrarla basta con definir la variable y redesplegar.

1. **Preparar `app.py` para Vercel**
   - Quitar `print(">>> APP CARGADO - debug route activo <<<")` y la ruta `/debug/xlsemanal`.
   - Comprobar que nada de pywebview se importa fuera del bloque `if __name__ == '__main__'` (hoy está bien).
   - Cabeceras de caché del punto anterior en `/api/noticias` y `/noticias.json`.
   - Parámetro `fresco=1` con el límite de ~60 s.
   - `proxy_img`: `False` en Vercel (por ejemplo, según la variable de entorno `VERCEL`, que Vercel define),
     si se confirma que las fotos cargan directas. Restringir `/proxy/img` a los dominios permitidos.
   - Estáticos: Flask sirve `/static` desde la función (cada CSS/JS es una invocación). Mirar en la doc de
     Vercel para Flask cómo servirlos desde el CDN (carpeta `public/` u otra opción) o, al menos, darles
     caché larga con el `?v=<hash>` que ya genera `generar_web.py` (habría que hacerlo también en Flask).
2. **Dependencias:** `requirements.txt` fija `lxml==5.2.2`, que no se instala en Python 3.13 (no hay wheel).
   Ver qué versión de Python usa Vercel y subir `lxml` (y revisar el resto de versiones fijadas) o fijar Python.
3. **Frontend (`static/script.js`)**
   - **Importante:** hoy hace `fetch('noticias.json?t=' + Date.now(), { cache: 'no-store' })`. El `?t=` cambia
     la clave de caché en cada carga y anularía el CDN de Vercel. Quitarlo para la carga normal.
   - Lógica de «si `generado` > ~10 min, pedir versión fresca y repintar».
   - Botón «Actualizar» → `?fresco=1`; si la función responde que la descarga es muy reciente, mostrar
     «Ya tienes las noticias de hace X min».
4. **Crear el proyecto en Vercel (lo hace Vic):** vercel.com → entrar con GitHub → *Add New… → Project* →
   importar `VicNaranja/ElCorreo` → comprobar que detecta Flask → *Deploy*. Producción sale de `main`;
   cada rama/PR tiene su URL de vista previa, así que **esta rama `vercel` se puede probar antes de fusionar**.
5. **Probar en la URL de vista previa:** tiempos de carga (primera visita y siguientes), cabeceras de
   `/api/noticias` (`x-vercel-cache: HIT/STALE/MISS`), botón Actualizar, `?columnas=1`, móvil, registros de la
   función en el panel de Vercel y consumo en *Usage*.
6. **Retirar GitHub Pages cuando Vercel funcione:** borrar `.github/workflows/pages.yml` y
   `.github/workflows/mantener-activo.yml` (y `generar_web.py`, `.github/actividad.txt` si existe), desactivar
   Pages en *Settings → Pages*, y actualizar el README (sección de Vercel, quitar la de Pages, cambiar el
   enlace de la insignia). Decidir si se mantiene el `Procfile` de Render.
7. **Después (opcional): vista de lectura de noticias** en el mismo `app.py`, p. ej. `/api/articulo?url=…`:
   - Solo URLs de `elcorreo.com`; solo el texto visible sin suscripción (no saltarse el muro de pago);
     aviso «Artículo para suscriptores» + enlace al original; caché en memoria.
   - Clave personal para que solo la use Vic: se abre una vez `…/?clave=XXXX`, la web la guarda en
     `localStorage` y la quita de la URL (sin pedir contraseñas). Safari borra `localStorage` de webs no
     visitadas en 7 días (no aplica si está en la pantalla de inicio).
   - Antes, analizar el HTML de noticias gratuitas y de pago de elcorreo.com para ver dónde está el cuerpo y
     cómo se marca el contenido de pago.

## Hecho (pasos 1–3)

- `app.py`: fuera el `print` de depuración y `/debug/xlsemanal`. `/` sirve `index.html` con `?v=<huella>` en CSS/JS;
  los estáticos con `?v=` llevan caché de un año (`immutable`) y la portada `s-maxage=86400` (Vercel vacía el CDN
  en cada despliegue). `/api/noticias` y `/noticias.json` con las cabeceras del diseño; `?fresco=1` → `no-store`,
  descarga nueva salvo que la última tenga < 60 s (`reciente: true`). Errores → 500 con `no-store`.
  Si una descarga no trae ninguna noticia se conserva la copia anterior y no se reintenta en 60 s.
  Cerrojo para que dos peticiones simultáneas no descarguen dos veces (Fluid compute).
- Imágenes: probado que el CDN de El Correo las sirve **sin Referer** (200). En Vercel (`VERCEL` definida)
  `proxy_img: False` → van directas; si una falla, el frontend la reintenta una vez por `/proxy/img`
  (`proxy_respaldo`). Eso resuelve la pregunta de las fotos del iPhone sin tener que elegir.
  En escritorio `proxy_img: True` como antes.
- `/proxy/img` cerrado: solo `ppllstatics.com`, `elcorreo.com`, `vocento.com` y subdominios (403 si no),
  también tras redirecciones; solo `image/*`, máx. 8 MB; caché `s-maxage` de 7 días.
- `requirements.txt` actualizado (flask 3.1.3, requests 2.32.5, beautifulsoup4 4.13.4, lxml 6.0.2, gunicorn 23)
  y `.python-version` = 3.12 (la versión por defecto de Vercel). Probado en 3.12 y en el venv de escritorio (3.9).
- `static/script.js`: sin `?t=`; carga normal con `cache: 'no-cache'`; si `generado` > 10 min y la respuesta
  viene del servidor (`servidor: true`), **no la enseña**: sigue en «Descargando las últimas noticias…», pide
  `?fresco=1` y pinta esa (decisión de Vic: que la página nunca cambie sola delante de él). Si falla, enseña la vieja.
  Botón «Actualizar» sin vaciar la página; avisos abajo al centro («Ya tienes las noticias de hace X min»).
- Iconos: `static/favicon.ico`, `favicon-32.png` y `apple-touch-icon.png` (180×180, fondo rojo `#c8001e`, «EC» en
  blanco con Georgia Bold), enlazados en `index.html` con `apple-mobile-web-app-title` «El Correo». También se
  sirven en `/favicon.ico` y `/apple-touch-icon.png`.
- No hace falta `vercel.json`: Vercel detecta `app.py` con `app` y Flask en `requirements.txt`.

## Hecho (pasos 4–5)

- Proyecto importado desde GitHub (app de Vercel instalada solo para `ElCorreo`; ojo: pegar la URL del repo
  en vercel.com/new abre «Cloning from GitHub», que crea una copia; hay que usar *Import*).
- Comprobado en producción tras fusionar: `/noticias.json` 0,5 s (MISS) y 0,2–0,3 s (HIT) frente a 3–4 s de la
  versión anterior; `?fresco=1` → `no-store`; `/proxy/img` con un dominio ajeno → 403; iconos servidos.

## Hecho (paso 6)

- Borrados `.github/workflows/pages.yml`, `.github/workflows/mantener-activo.yml`, `generar_web.py` y `Procfile`;
  fuera `gunicorn` de `requirements.txt` y `_site/` de `.gitignore`.
- El modo «solo servidor, sin ventana» ya no usa `RENDER`: ahora es `SOLO_SERVIDOR=1` (`iniciar_web.bat`, que
  además abría el puerto 5000 en vez del 5010). Siempre escucha en `127.0.0.1`.
- Frontend sin el caso de la web estática (`servidor`).
- README: insignia y enlaces a Vercel, sección «Versión web en Vercel» en lugar de las de Pages y Render.
- Pages desactivado en el repo; el servicio de Render lo borra Vic desde su panel.

## Hecho (paso 7: vista de lectura)

- `articulo.py` extrae titular (`h1`), subtítulo (`.v-a-s-t`), firma (`.v-ath__p--1`), fecha (`time[datetime]`) y,
  en orden, fotos (`figure.v-a-img-c`), párrafos (`p.v-d-p`), destacados (`p.v-a-t`) y ladillos.
  Descarta `.paywall`, «relacionadas» (`.v-cmp-rld`), el reproductor (`.v-ply`), temas (`.v-tpc`) y `<article>`
  anidados. Probado con 22 noticias: ni una línea de `.paywall` se cuela.
- **Pago:** el JSON-LD declara `isAccessibleForFree: false` y `hasPart.cssSelector: ".paywall"`. El texto de pago
  viene en el HTML (para Google) pero no se usa. En dic-2026, **~19 de cada 22 noticias son de pago**: de ellas
  solo sale subtítulo, foto y primer párrafo, más el aviso «Noticia para suscriptores».
- `/api/articulo?url=` (cabecera `X-Clave`): 401 sin clave válida, 400 si no es elcorreo.com (también tras
  redirecciones), 404 si la noticia no existe. Caché en memoria 30 min (máx. 300) y `private, max-age=300`
  (el CDN no la guarda porque depende de la clave).
- `/leer?url=` (`templates/leer.html`, lógica en `static/script.js`): misma pestaña, «← Portada» vuelve atrás
  conservando la posición. `noticias.json` trae `lectura: 'libre' | 'clave'`; sin clave guardada las tarjetas
  enlazan a elcorreo.com como antes. En escritorio (sin `CLAVE_LECTURA`) la lectura está abierta.

## 5. Datos útiles

- elcorreo.com **no bloquea IPs de centros de datos**: desde GitHub Actions se sacaron ~260 noticias de las
  13 secciones (unos 15 s).
- Para que la app de escritorio del Mac tenga los cambios: `git pull` y, si se usa `ElCorreo.app`,
  regenerarla con `build_mac.command`.
- Pruebas locales sin red a elcorreo.com: en la sesión anterior se simuló el periódico parcheando
  `scraper.requests.get` con HTML falso (`<article>` con `h2 > a`, `p` e `img[data-src]`).

## 6. Preguntas pendientes para Vic

- ~~¿Se ven las fotos en el iPhone?~~ Ya no hace falta: directas con respaldo por proxy.
- ~~Nombre del proyecto en Vercel~~ `el-correo` → https://elcorreo-ten.vercel.app/
- ~~¿GitHub Pages y Render como respaldo?~~ Retirados (paso 6).
