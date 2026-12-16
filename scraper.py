"""
scraper.py — Extrae noticias de elcorreo.com por secciones
"""
import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime, timedelta

# Regex para detectar y filtrar anuncios / contenido promocional
AD_REGEX = re.compile(
    r'suscr[ií][pbó]|publicidad|nueva app|descarga|oferplan|jantour|'
    r'patrocin|anuncio|promo[^t]|regístrate|dating|encuentros|'
    r'accede gratis|hazte socio|boletín|newsletter|oferta|especial publicitario',
    re.IGNORECASE
)

SECTIONS = [
    {'id': 'bizkaia',    'name': 'Bizkaia',       'url': 'https://www.elcorreo.com/bizkaia/',              'color': '#0055aa'},
    {'id': 'politica',   'name': 'Política',       'url': 'https://www.elcorreo.com/politica/',             'color': '#cc2200'},
    {'id': 'mundo',      'name': 'Mundo',          'url': 'https://www.elcorreo.com/internacional/',        'color': '#cc5500'},
    {'id': 'economia',   'name': 'Economía',       'url': 'https://www.elcorreo.com/economia/',             'color': '#007744'},
    {'id': 'deportes',   'name': 'Deportes',       'url': 'https://www.elcorreo.com/deportes/',             'color': '#006633'},
    {'id': 'athletic',   'name': 'Athletic',       'url': 'https://www.elcorreo.com/athletic/',             'color': '#cc0011'},
    {'id': 'sociedad',   'name': 'Sociedad',       'url': 'https://www.elcorreo.com/sociedad/',             'color': '#7700aa'},
    {'id': 'salud',      'name': 'Salud',          'url': 'https://www.elcorreo.com/sociedad/salud/',       'color': '#009977'},
    {'id': 'tecnologia', 'name': 'Tecnología',     'url': 'https://www.elcorreo.com/tecnologia/',           'color': '#0077cc'},
    {'id': 'cultura',    'name': 'Cultura',        'url': 'https://www.elcorreo.com/culturas/',             'color': '#884400'},
    {'id': 'vivir',      'name': 'Vivir',          'url': 'https://www.elcorreo.com/vivir/',                'color': '#aa6600'},
    {'id': 'gente',      'name': 'Gente & Estilo', 'url': 'https://www.elcorreo.com/gente-estilo/',         'color': '#aa0077'},
    {'id': 'xlsemanal',  'name': 'XL Semanal',     'url': 'https://www.elcorreo.com/xlsemanal/',            'color': '#444444'},
]

HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    ),
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'es-ES,es;q=0.9,en;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Referer': 'https://www.google.com/',
    'DNT': '1',
}


# ── Fecha de publicación ─────────────────────────────────────────────────────
# Ni el listado ni la URL la dan bien:
#  · la URL lleva una fecha en hora de Madrid (…-20261216134715-nt.html) que en
#    un 30 % de las noticias va uno o varios días por delante o por detrás;
#  · el <time> del listado es la última modificación y falta en las destacadas.
# La buena está en la cabecera de cada noticia (article:published_time): se lee
# solo el principio de la página y se guarda en caché, porque no cambia.
FECHA_URL_REGEX = re.compile(r'-(\d{14})-[a-z0-9]+\.html$')
PUBLICADA_REGEX = re.compile(rb'article:published_time"\s+content="([^"]+)"|"datePublished":"([^"]+)"')
ISO_REGEX = re.compile(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?(Z|[+-]\d\d:?\d\d)?$')
PUBLICADA_MAX_BYTES = 200_000   # aparece en los primeros ~35 KB
FECHAS_HILOS = 16
FECHAS_CACHE_MAX = 5000
_fechas_publicacion = {}   # url -> fecha ISO en UTC


def _ultimo_domingo(anio, mes):
    """Último domingo del mes (mes de 31 días: marzo u octubre)."""
    d = datetime(anio, mes, 31)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def _madrid_a_utc(local):
    """Hora de Madrid → UTC. Horario de verano europeo: del último domingo de
    marzo al último de octubre, cambiando a la 01:00 UTC."""
    anio = local.year
    inicio_verano = _ultimo_domingo(anio, 3).replace(hour=2)   # 01:00 UTC = 02:00 hora local
    fin_verano = _ultimo_domingo(anio, 10).replace(hour=3)     # 01:00 UTC = 03:00 hora local
    desfase = 2 if inicio_verano <= local < fin_verano else 1
    return local - timedelta(hours=desfase)


def _a_utc(texto):
    """'2026-12-16T00:33:49+01:00' (o con Z, o sin zona = UTC) → datetime en UTC, o None."""
    m = ISO_REGEX.match((texto or '').strip())
    if not m:
        return None
    d = datetime.strptime(m.group(1), '%Y-%m-%dT%H:%M:%S')
    zona = m.group(2) or 'Z'
    if zona != 'Z':
        signo = 1 if zona[0] == '+' else -1
        zona = zona[1:].replace(':', '')
        d -= signo * timedelta(hours=int(zona[:2]), minutes=int(zona[2:]))
    return d


def _iso(d):
    return d.strftime('%Y-%m-%dT%H:%M:%SZ')


def _fecha_aproximada(url, art_tag):
    """Fecha de respaldo, por si no se puede leer la de publicación: la de <time>
    (última modificación) o la de la URL, nunca en el futuro."""
    t = art_tag.find('time', attrs={'datetime': True})
    d = _a_utc(t['datetime']) if t else None
    if d is None:
        m = FECHA_URL_REGEX.search(url or '')
        if m:
            try:
                d = _madrid_a_utc(datetime.strptime(m.group(1), '%Y%m%d%H%M%S'))
            except ValueError:
                d = None
    if d is None:
        return ''
    ahora = datetime.utcnow()
    if d > ahora:             # la URL a veces va días por delante
        d -= timedelta(days=(d - ahora).days + 1)
    return _iso(d)


def _leer_fecha_publicacion(url):
    """Fecha de publicación (ISO UTC) de la cabecera de la noticia, o '' si no se encuentra."""
    try:
        with requests.get(url, headers=HEADERS, timeout=10, stream=True) as r:
            r.raise_for_status()
            leido = b''
            for trozo in r.iter_content(16384):
                leido += trozo
                m = PUBLICADA_REGEX.search(leido)
                if m:
                    d = _a_utc((m.group(1) or m.group(2)).decode('ascii', 'ignore'))
                    return _iso(d) if d else ''
                if len(leido) > PUBLICADA_MAX_BYTES:
                    break
    except Exception as e:
        print(f"[scraper] Sin fecha de publicación para {url}: {e}")
    return ''


def _completar_fechas(secciones):
    """Pone en cada noticia su fecha de publicación (caché + lectura en paralelo)."""
    from concurrent.futures import ThreadPoolExecutor

    urls = {a['url'] for s in secciones for a in s['arts'] if a['url']}
    pendientes = [u for u in urls if u not in _fechas_publicacion]
    if pendientes:
        if len(_fechas_publicacion) + len(pendientes) > FECHAS_CACHE_MAX:
            _fechas_publicacion.clear()
        with ThreadPoolExecutor(max_workers=FECHAS_HILOS) as executor:
            for url, fecha in zip(pendientes, executor.map(_leer_fecha_publicacion, pendientes)):
                if fecha:
                    _fechas_publicacion[url] = fecha
        print(f"[scraper] Fechas leídas: {len(pendientes)} noticias nuevas")

    for s in secciones:
        for a in s['arts']:
            a['f'] = _fechas_publicacion.get(a['url']) or a['f']


def _normalizar_url(url):
    """Convierte URLs relativas de protocolo (//...) a https://"""
    if url.startswith('//'):
        return 'https:' + url
    return url

def _get_image(art_tag):
    """Intenta extraer la URL de imagen de un <article> con múltiples estrategias."""
    for attr in ('data-src', 'data-lazy-src', 'data-original', 'src'):
        img = art_tag.find('img', attrs={attr: True})
        if img:
            url = _normalizar_url(img[attr].strip())
            if url and not url.endswith('.gif') and 'placeholder' not in url and url.startswith('http'):
                return url
    img = art_tag.find('img')
    if img:
        for attr in ('data-src', 'data-lazy-src', 'src'):
            url = _normalizar_url(img.get(attr, '').strip())
            if url and url.startswith('http') and not url.endswith('.gif'):
                return url
    return ''


def scrape_section(section):
    """Scrape una sección y devuelve lista de artículos."""
    try:
        resp = requests.get(section['url'], headers=HEADERS, timeout=20)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'lxml')
    except Exception as e:
        print(f"[scraper] Error en {section['url']}: {e}")
        return []

    articles = []
    seen_titles = set()
    seen_urls = set()

    for art in soup.find_all('article'):
        h_tag = art.find(['h1', 'h2', 'h3', 'h4'])
        if not h_tag:
            continue
        title = h_tag.get_text(strip=True)
        if not title or len(title) < 12:
            continue
        if AD_REGEX.search(title):
            continue
        if title in seen_titles:
            continue

        a_tag = h_tag.find('a') or art.find('a', href=True)
        url = ''
        if a_tag and a_tag.get('href'):
            href = a_tag['href']
            if href.startswith('http'):
                url = href
            elif href.startswith('/'):
                url = 'https://www.elcorreo.com' + href
        if url and '?' in url:
            url = url.split('?')[0]
        if url in seen_urls and url:
            continue
        if '/content-local/' in url:   # contenido patrocinado
            continue

        p_tag = art.find('p')
        summary = p_tag.get_text(strip=True) if p_tag else ''
        if summary and AD_REGEX.search(summary):
            continue
        if len(summary) > 220:
            summary = summary[:217] + '...'

        img_url = _get_image(art)

        seen_titles.add(title)
        if url:
            seen_urls.add(url)

        articles.append({
            't':   title,
            'res': summary,
            'url': url,
            'img': img_url,
            'f':   _fecha_aproximada(url, art),   # se sustituye en _completar_fechas
        })

    return articles


def get_all_sections():
    """Extrae todas las secciones en paralelo y devuelve la estructura completa."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def fetch(s):
        print(f"[scraper] Extrayendo {s['name']}...")
        arts = scrape_section(s)
        print(f"[scraper]   -> {len(arts)} articulos")
        return s, arts

    results_map = {}
    with ThreadPoolExecutor(max_workers=6) as executor:
        futures = {executor.submit(fetch, s): s for s in SECTIONS}
        for future in as_completed(futures):
            s, arts = future.result()
            results_map[s['id']] = arts

    secciones = [
        {
            'id':    s['id'],
            'name':  s['name'],
            'color': s['color'],
            'arts':  results_map.get(s['id'], []),
        }
        for s in SECTIONS
    ]
    _completar_fechas(secciones)
    return secciones


if __name__ == '__main__':
    data = get_all_sections()
    total = sum(len(s['arts']) for s in data)
    print(f"\nTotal articulos: {total}")
    for s in data:
        print(f"  {s['name']}: {len(s['arts'])} articulos")
