# -*- coding: utf-8 -*-
"""
app.py — Servidor Flask para El Correo News Digest
Incluye proxy de imágenes para cargar fotos sin restricciones de Referer.
"""
import hashlib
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
#   El navegador no guarda nada (max-age=0). Fuera de Vercel no molesta.
CACHE_CDN = 'public, max-age=0, s-maxage=300, stale-while-revalidate=86400, stale-if-error=86400'
CACHE_PORTADA = 'public, max-age=0, s-maxage=86400, stale-while-revalidate=86400'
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


_portada_html = None

def _portada():
    global _portada_html
    if _portada_html is None:
        with open(os.path.join(app.template_folder, 'index.html'), encoding='utf-8') as f:
            _portada_html = _versionar_estaticos(f.read())
    return _portada_html


@app.after_request
def _cache_estaticos(resp):
    if request.path.startswith('/static/') and request.args.get('v') and resp.status_code == 200:
        resp.headers['Cache-Control'] = CACHE_ESTATICO
    return resp


# ── Rutas ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return Response(_portada(), content_type='text/html; charset=utf-8',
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
@app.route('/noticias.json')   # misma ruta relativa que usa la versión de GitHub Pages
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
        'servidor': True,   # admite ?fresco=1 (la web estática de GitHub Pages no)
        # proxy_img: cargar las imágenes por /proxy/img desde el principio (app de escritorio).
        # En Vercel van directas al CDN de El Correo (no gastan cuota) y el proxy
        # solo se usa si una imagen falla (proxy_respaldo).
        'proxy_img': not EN_VERCEL,
        'proxy_respaldo': True,
    })
    resp.headers['Cache-Control'] = 'no-store' if fresco else CACHE_CDN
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

# Puerto: en Render lo define la variable PORT; en local usamos 5010.
# En Vercel no se usa: la plataforma importa `app` directamente.
# (en macOS el 5000 lo ocupa el Receptor de AirPlay del sistema)
PORT = int(os.environ.get('PORT', 5010))

def _iniciar_flask():
    """Arranca Flask en un hilo secundario."""
    host = '0.0.0.0' if os.environ.get('RENDER') else '127.0.0.1'
    app.run(host=host, port=PORT, debug=False, use_reloader=False)


if __name__ == '__main__':
    if os.environ.get('RENDER'):
        # En Render: arrancar solo Flask (sin ventana)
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
