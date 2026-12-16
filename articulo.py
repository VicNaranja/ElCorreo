# -*- coding: utf-8 -*-
"""
articulo.py — Extrae de una noticia de elcorreo.com el texto que se ve sin suscripción.

Devuelve titular, subtítulo, autores, fecha y una lista ordenada de bloques
(párrafos, destacados y fotos).

Contenido de pago: elcorreo.com marca con la clase «paywall» la parte reservada a
suscriptores (es el cssSelector que declara en su JSON-LD). Ese texto viene en el
HTML, pero la web lo oculta a quien no paga: aquí NO se usa. De un artículo de pago
solo sale lo que cualquiera ve sin suscripción (normalmente el primer párrafo),
con premium=True para que la página avise y enlace al original.
"""
import json
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

from scraper import HEADERS

DOMINIOS = ('elcorreo.com',)

# Zonas del artículo que no son el texto de la noticia
EXCLUIR = (
    '.paywall',        # parte para suscriptores
    '.v-cmp-rld',      # «noticias relacionadas»
    '.v-ply',          # reproductor «Escucha el artículo»
    '.v-tpc',          # lista de temas
    '.v-ath',          # firma (se extrae aparte)
)


def url_permitida(url):
    """Solo noticias de elcorreo.com por http(s)."""
    try:
        p = urlparse(url)
    except ValueError:
        return False
    host = (p.hostname or '').lower()
    return p.scheme in ('http', 'https') and any(
        host == d or host.endswith('.' + d) for d in DOMINIOS
    )


def _texto(tag):
    return ' '.join(tag.get_text(' ', strip=True).split()).replace('﻿', '')


def _normalizar(url):
    url = (url or '').strip()
    if url.startswith('//'):
        url = 'https:' + url
    return url if url.startswith('http') else ''


def _json_ld(soup):
    """Datos del JSON-LD de tipo *Article (gratis o de pago)."""
    for s in soup.find_all('script', type='application/ld+json'):
        try:
            datos = json.loads(s.string or '')
        except (ValueError, TypeError):
            continue
        for o in datos if isinstance(datos, list) else [datos]:
            if isinstance(o, dict) and str(o.get('@type', '')).endswith('Article'):
                return o
    return {}


def _excluido(tag, raiz):
    """True si el tag está dentro de una zona excluida o de otro <article> anidado."""
    for padre in tag.parents:
        if padre is raiz:
            return False
        if padre.name == 'article':
            return True
        clases = padre.get('class') or []
        if any(sel[1:] in clases for sel in EXCLUIR):
            return True
    return False


def extraer(html, url=''):
    soup = BeautifulSoup(html, 'lxml')
    ld = _json_ld(soup)

    raiz = soup.find('article') or soup.body or soup
    h1 = raiz.find('h1') or soup.find('h1')
    titulo = _texto(h1) if h1 else (ld.get('headline') or '')

    sub = raiz.select_one('.v-a-s-t')
    subtitulo = _texto(sub) if sub else ''

    autores = [_texto(p) for p in raiz.select('.v-ath__p--1') if _texto(p)]
    t = raiz.find('time', attrs={'datetime': True})
    fecha = t['datetime'] if t else (ld.get('datePublished') or '')

    bloques = []
    vistos = set()
    for tag in raiz.find_all(['p', 'figure', 'h2', 'h3', 'blockquote']):
        if tag is sub or tag is h1 or _excluido(tag, raiz):
            continue
        clases = tag.get('class') or []
        if tag.name == 'figure':
            if not any(c.startswith('v-a-img-c') for c in clases):
                continue
            img = tag.find('img')
            src = _normalizar(img.get('src') or img.get('data-src')) if img else ''
            if not src or src.endswith('.gif') or src in vistos:
                continue
            vistos.add(src)
            cap = tag.find('figcaption')
            bloques.append({'tipo': 'foto', 'src': src, 'pie': _texto(cap) if cap else ''})
        elif tag.name == 'p' and ('v-d-p' in clases or 'v-a-t' in clases):
            txt = _texto(tag)
            if txt:
                bloques.append({'tipo': 'destacado' if 'v-a-t' in clases else 'p', 'texto': txt})
        elif tag.name in ('h2', 'h3') and tag.find_parent(class_='v-d'):
            txt = _texto(tag)
            if txt:
                bloques.append({'tipo': 'ladillo', 'texto': txt})
        elif tag.name == 'blockquote':
            txt = _texto(tag)
            if txt:
                bloques.append({'tipo': 'destacado', 'texto': txt})

    hay_paywall = soup.select_one('.paywall') is not None
    premium = ld.get('isAccessibleForFree') in (False, 'false', 'False') or hay_paywall

    return {
        'url': url,
        'titulo': titulo,
        'subtitulo': subtitulo,
        'autores': autores,
        'fecha': fecha,
        'bloques': bloques,
        'premium': premium,
    }


def descargar(url):
    """Descarga y extrae una noticia. Lanza ValueError si la URL no es de elcorreo.com."""
    if not url_permitida(url):
        raise ValueError('Solo se admiten noticias de elcorreo.com')
    r = requests.get(url, headers=HEADERS, timeout=15)
    if not url_permitida(r.url):
        raise ValueError('La noticia redirige fuera de elcorreo.com')
    r.raise_for_status()
    return extraer(r.text, r.url)
