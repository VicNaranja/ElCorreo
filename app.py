# -*- coding: utf-8 -*-
"""
app.py — Servidor Flask para El Correo News Digest
Incluye proxy de imágenes para cargar fotos sin restricciones de Referer.
"""
import hashlib
import hmac
import os
import sys
import time
import threading
from urllib.parse import urlparse
from datetime import datetime, timezone

# Forzar UTF-8 en Windows para evitar errores con caracteres especiales
os.environ['PYTHONIOENCODING'] = 'utf-8'
for _s in (sys.stdout, sys.stderr):
    if _s is not None and hasattr(_s, 'reconfigure'):
        try:
            _s.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass

from flask import Flask, jsonify, request, Response
import requests

# ── Rutas compatibles con PyInstaller (--onefile) ───────────────────────────
if getattr(sys, 'frozen', False):
    # Ejecutando como .exe empaquetado
    BASE_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Importar scraper (funciona tanto en desarrollo como empaquetado)
sys.path.insert(0, BASE_DIR)
from scraper import get_all_sections
import articulo

# ── Entorno ──────────────────────────────────────────────────────────────────
# Vercel define la variable VERCEL=1 en sus funciones.
EN_VERCEL = bool(os.environ.get('VERCEL'))

# ── Caché en memoria ─────────────────────────────────────────────────────────
# En Vercel, además, el CDN guarda la respuesta (ver CACHE_CDN más abajo).
CACHE_MINUTOS = 5
FRESCO_MIN_SEGUNDOS = 60   # «Actualizar» no vuelve a descargar si la última descarga es más reciente
_cache_data = None
_cache_timestamp = 0
_ultimo_intento = 0   # última descarga intentada, aunque fallara
_cache_lock = threading.Lock()   # con Fluid compute una instancia atiende peticiones a la vez


def _descargar():
    """Descarga las noticias y actualiza la caché. Si no sale ninguna, conserva la anterior."""
    global _cache_data, _cache_timestamp, _ultimo_intento
    _ultimo_intento = time.time()
    print("[cache] Actualizando noticias...")
    datos = get_all_sections()
    total = sum(len(s['arts']) for s in datos)
    if total == 0:
        print("[cache] No se ha obtenido ninguna noticia.")
        if _cache_data is None:
            raise RuntimeError('No se ha podido obtener ninguna noticia de elcorreo.com')
        return  # se sigue sirviendo la copia anterior
    _cache_data = datos
    _cache_timestamp = time.time()
    print(f"[cache] Listo ({total} noticias).")


def get_noticias_cached(fresco=False):
    """
    Devuelve (secciones, timestamp, reciente).
    fresco=True ignora la caché salvo que la última descarga tenga menos de
    FRESCO_MIN_SEGUNDOS; en ese caso reciente=True.
    """
    with _cache_lock:
        ahora = time.time()
        edad = ahora - _cache_timestamp
        if _cache_data is not None:
            # Descarga muy reciente (o fallida hace poco): no insistir a elcorreo.com
            if fresco and edad < FRESCO_MIN_SEGUNDOS:
                return _cache_data, _cache_timestamp, True
            if ahora - _ultimo_intento < FRESCO_MIN_SEGUNDOS:
                return _cache_data, _cache_timestamp, fresco
        if _cache_data is None or fresco or edad > CACHE_MINUTOS * 60:
            _descargar()
        else:
            print(f"[cache] Sirviendo cache ({int(CACHE_MINUTOS * 60 - edad)}s restantes)")
        return _cache_data, _cache_timestamp, False

# ── Vista de lectura ─────────────────────────────────────────────────────────
# Si CLAVE_LECTURA está definida (en Vercel: Settings → Environment Variables),
# /api/articulo solo responde a quien envíe esa clave. Sin ella (app de
# escritorio) la lectura está abierta.
CLAVE_LECTURA = os.environ.get('CLAVE_LECTURA', '')
ARTICULO_MINUTOS = 30
ARTICULOS_MAX = 300
_articulos = {}   # url -> (timestamp, datos)
_articulos_lock = threading.Lock()


def get_articulo_cached(url):
    ahora = time.time()
    with _articulos_lock:
        guardado = _articulos.get(url)
        if guardado and ahora - guardado[0] < ARTICULO_MINUTOS * 60:
            return guardado[1]
    datos = articulo.descargar(url)
    with _articulos_lock:
        if len(_articulos) >= ARTICULOS_MAX:
            # quitar los más antiguos
            for viejo in sorted(_articulos, key=lambda u: _articulos[u][0])[:ARTICULOS_MAX // 4]:
                _articulos.pop(viejo, None)
        _articulos[url] = (ahora, datos)
    return datos


def _clave_valida(clave):
    return not CLAVE_LECTURA or hmac.compare_digest(clave.encode(), CLAVE_LECTURA.encode())


# ── Flask app ────────────────────────────────────────────────────────────────
app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, 'templates'),
    static_folder=os.path.join(BASE_DIR, 'static'),
)

# ── Cabeceras para el proxy de imágenes ─────────────────────────────────────
IMG_HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    ),
    'Referer': 'https://www.elcorreo.com/',
    'Accept': 'image/avif,image/webp,image/apng,image/*,*/*;q=0.8',
}


# Cabeceras de caché
# · CDN de Vercel: sirve al momento la última copia (5 min) y la renueva en segundo
#   plano; si elcorreo.com falla, sigue sirviendo la anterior hasta 1 día.
#   El navegador no guarda nada (max-age=0).
CACHE_CDN = 'public, max-age=0, s-maxage=300, stale-while-revalidate=86400, stale-if-error=86400'
CACHE_PORTADA = 'public, max-age=0, s-maxage=86400, stale-while-revalidate=86400'
if not EN_VERCEL:
    # El motor web de macOS (y otros navegadores) también aplica stale-while-revalidate:
    # tras actualizar la app enseñaría la página antigua la primera vez.
    CACHE_CDN = CACHE_PORTADA = 'no-cache'
CACHE_ESTATICO = 'public, max-age=31536000, s-maxage=31536000, immutable'  # llevan ?v=<huella>
CACHE_IMG = 'public, max-age=86400, s-maxage=604800, stale-while-revalidate=86400'

# Dominios de los que el proxy acepta imágenes (y sus subdominios)
IMG_DOMINIOS = ('ppllstatics.com', 'elcorreo.com', 'vocento.com')
IMG_MAX_BYTES = 8 * 1024 * 1024


def _versionar_estaticos(html):
    """
    Añade ?v=<huella del contenido> a los enlaces de static/ del HTML para que
    el CSS y el JS se puedan cachear mucho tiempo y se renueven al cambiar.
    """
    carpeta = app.static_folder
    for nombre in sorted(os.listdir(carpeta)):
        with open(os.path.join(carpeta, nombre), 'rb') as f:
            huella = hashlib.sha1(f.read()).hexdigest()[:10]
        html = html.replace(f'"static/{nombre}"', f'"static/{nombre}?v={huella}"')
    return html


_paginas = {}

def _pagina(nombre):
    """HTML de templates/ con los estáticos versionados (se calcula una vez)."""
    if nombre not in _paginas:
        with open(os.path.join(app.template_folder, nombre), encoding='utf-8') as f:
            _paginas[nombre] = _versionar_estaticos(f.read())
    return _paginas[nombre]


@app.after_request
def _cache_estaticos(resp):
    if request.path.startswith('/static/') and request.args.get('v') and resp.status_code == 200:
        resp.headers['Cache-Control'] = CACHE_ESTATICO
    return resp


# ── Rutas ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return Response(_pagina('index.html'), content_type='text/html; charset=utf-8',
                    headers={'Cache-Control': CACHE_PORTADA})


# Algunos navegadores piden los iconos en la raíz aunque el HTML diga otra ruta
@app.route('/favicon.ico')
@app.route('/apple-touch-icon.png')
@app.route('/apple-touch-icon-precomposed.png')
def iconos_raiz():
    nombre = 'favicon.ico' if request.path == '/favicon.ico' else 'apple-touch-icon.png'
    resp = app.send_static_file(nombre)
    resp.headers['Cache-Control'] = CACHE_PORTADA
    return resp


@app.route('/ping')
def ping():
    return 'pong'


@app.route('/api/noticias')
@app.route('/noticias.json')   # ruta relativa que usa el frontend
def noticias():
    """
    Devuelve todas las secciones con sus artículos en JSON.
    ?fresco=1 (botón «Actualizar»): salta el CDN y la caché en memoria, con el
    límite de FRESCO_MIN_SEGUNDOS entre descargas.
    """
    fresco = request.args.get('fresco') == '1'
    try:
        data, ts, reciente = get_noticias_cached(fresco=fresco)
    except Exception as e:
        resp = jsonify({'ok': False, 'error': str(e)})
        resp.status_code = 500
        resp.headers['Cache-Control'] = 'no-store'
        return resp

    resp = jsonify({
        'ok': True,
        'secciones': data,
        'generado': datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec='seconds'),
        'reciente': reciente,
        # proxy_img: cargar las imágenes por /proxy/img desde el principio (app de escritorio).
        # En Vercel van directas al CDN de El Correo (no gastan cuota) y el proxy
        # solo se usa si una imagen falla (proxy_respaldo).
        'proxy_img': not EN_VERCEL,
        'proxy_respaldo': True,
        # Vista de lectura: 'libre' o 'clave' (hace falta la clave personal)
        'lectura': 'clave' if CLAVE_LECTURA else 'libre',
    })
    resp.headers['Cache-Control'] = 'no-store' if fresco else CACHE_CDN
    return resp


@app.route('/leer')
def leer():
    """Página de lectura; el artículo lo pide el navegador a /api/articulo."""
    return Response(_pagina('leer.html'), content_type='text/html; charset=utf-8',
                    headers={'Cache-Control': CACHE_PORTADA})


@app.route('/api/articulo')
def api_articulo():
    """
    Titular, fotos y el texto que se ve sin suscripción de una noticia de elcorreo.com.
    Uso: /api/articulo?url=https://www.elcorreo.com/...  (cabecera X-Clave si hay CLAVE_LECTURA)
    """
    def error(msg, codigo):
        resp = jsonify({'ok': False, 'error': msg})
        resp.status_code = codigo
        resp.headers['Cache-Control'] = 'no-store'
        return resp

    if not _clave_valida(request.headers.get('X-Clave', '')):
        return error('Clave de lectura no válida', 401)
    url = request.args.get('url', '').strip()
    if not articulo.url_permitida(url):
        return error('Solo se pueden leer noticias de elcorreo.com', 400)
    try:
        datos = get_articulo_cached(url)
    except ValueError as e:
        return error(str(e), 400)
    except requests.HTTPError as e:
        codigo = e.response.status_code if e.response is not None else 0
        if codigo == 404:
            return error('La noticia ya no existe en elcorreo.com', 404)
        return error(f'elcorreo.com respondió con un error ({codigo})', 502)
    except Exception as e:
        return error(f'No se pudo descargar la noticia ({e.__class__.__name__})', 502)

    resp = jsonify({'ok': True, 'proxy_img': not EN_VERCEL, 'proxy_respaldo': True, **datos})
    # private: el CDN no la guarda (la clave va en una cabecera); el navegador, 5 min
    resp.headers['Cache-Control'] = 'private, max-age=300'
    return resp


def _dominio_permitido(url):
    try:
        p = urlparse(url)
    except ValueError:
        return False
    host = (p.hostname or '').lower()
    return p.scheme in ('http', 'https') and any(
        host == d or host.endswith('.' + d) for d in IMG_DOMINIOS
    )


@app.route('/proxy/img')
def proxy_img():
    """
    Proxy de imágenes: carga la imagen server-side añadiendo el Referer
    correcto de elcorreo.com y la sirve al navegador.
    Uso: /proxy/img?url=https://ppllstatics.com/...
    Solo acepta imágenes de los dominios de IMG_DOMINIOS.
    """
    url = request.args.get('url', '').strip()
    if not url:
        return '', 404
    if not _dominio_permitido(url):
        return '', 403

    try:
        r = requests.get(url, headers=IMG_HEADERS, timeout=12, stream=True)
        # Si hubo redirecciones, el destino final también debe ser un dominio permitido
        if r.status_code != 200 or not _dominio_permitido(r.url):
            r.close()
            return '', 404
        content_type = r.headers.get('Content-Type', 'image/jpeg')
        if not content_type.startswith('image/'):
            r.close()
            return '', 404
        contenido = r.raw.read(IMG_MAX_BYTES + 1, decode_content=True)
        r.close()
        if len(contenido) > IMG_MAX_BYTES:
            return '', 404
        return Response(contenido, content_type=content_type,
                        headers={'Cache-Control': CACHE_IMG})
    except Exception:
        return '', 404


# ── Arranque ─────────────────────────────────────────────────────────────────

# Puerto local: 5010 (en macOS el 5000 lo ocupa el Receptor de AirPlay del sistema).
# En Vercel no se usa: la plataforma importa `app` directamente.
PORT = int(os.environ.get('PORT', 5010))

def _iniciar_flask():
    """Arranca Flask en un hilo secundario."""
    app.run(host='127.0.0.1', port=PORT, debug=False, use_reloader=False)


if __name__ == '__main__':
    if os.environ.get('SOLO_SERVIDOR'):
        # Solo el servidor, sin ventana (iniciar_web.bat): se abre en el navegador
        _iniciar_flask()
    else:
        # En local: Flask en hilo + ventana nativa con pywebview
        t = threading.Thread(target=_iniciar_flask, daemon=True)
        t.start()
        time.sleep(1.5)  # esperar a que Flask esté listo

        import webview
        webview.create_window(
            title='El Correo',
            url=f'http://127.0.0.1:{PORT}',
            width=1600,
            height=1000,
            resizable=True,
            min_size=(800, 600),
            zoomable=True,  # permite zoom con pellizco en el trackpad (macOS)
        )
        # private_mode=False: conserva localStorage entre sesiones
        # (guarda el nivel de zoom elegido por el usuario)
        webview.start(private_mode=False)
