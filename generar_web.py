# -*- coding: utf-8 -*-
"""
generar_web.py — Genera la versión estática de la app para GitHub Pages.

Extrae las noticias con scraper.py y deja en _site/ todo lo necesario:

    _site/index.html
    _site/static/        (style.css, script.js)
    _site/noticias.json  (las noticias ya extraídas)

Uso:  python generar_web.py

Si no se obtiene ninguna noticia termina con error: el workflow no publica
nada y sigue en línea la versión anterior.
"""
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime, timezone

from scraper import get_all_sections

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(BASE_DIR, '_site')


def _versionar_estaticos(html):
    """
    Añade ?v=<huella del contenido> a los enlaces de static/ en el HTML.
    GitHub Pages deja que el navegador guarde los ficheros 10 minutos; así,
    cuando cambian el CSS o el JS, el navegador los pide de nuevo al recargar.
    """
    carpeta = os.path.join(BASE_DIR, 'static')
    for nombre in sorted(os.listdir(carpeta)):
        with open(os.path.join(carpeta, nombre), 'rb') as f:
            huella = hashlib.sha1(f.read()).hexdigest()[:10]
        html = html.replace(f'"static/{nombre}"', f'"static/{nombre}?v={huella}"')
    return html


def generar():
    secciones = get_all_sections()
    total = sum(len(s['arts']) for s in secciones)

    print()
    for s in secciones:
        print(f"  {s['name']}: {len(s['arts'])} noticias")
    print(f"Total: {total} noticias")

    vacias = [s['name'] for s in secciones if not s['arts']]
    if vacias:
        print("Aviso: secciones sin noticias: " + ", ".join(vacias))
    if total == 0:
        print("ERROR: no se ha extraído ninguna noticia; no se genera la web.", file=sys.stderr)
        return 1

    if os.path.isdir(SALIDA):
        shutil.rmtree(SALIDA)
    shutil.copytree(os.path.join(BASE_DIR, 'static'), os.path.join(SALIDA, 'static'))
    with open(os.path.join(BASE_DIR, 'templates', 'index.html'), encoding='utf-8') as f:
        html = f.read()
    with open(os.path.join(SALIDA, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(_versionar_estaticos(html))

    datos = {
        'ok': True,
        'secciones': secciones,
        'generado': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'proxy_img': False,  # en la web estática no hay proxy de imágenes
    }
    with open(os.path.join(SALIDA, 'noticias.json'), 'w', encoding='utf-8') as f:
        json.dump(datos, f, ensure_ascii=False, separators=(',', ':'))

    print(f"Web generada en {SALIDA}")
    return 0


if __name__ == '__main__':
    sys.exit(generar())
