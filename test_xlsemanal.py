"""
test_xlsemanal.py — Pruebas aisladas para scraping de xlsemanal
Ejecutar: python test_xlsemanal.py
"""
import requests
from bs4 import BeautifulSoup

URL = 'https://www.elcorreo.com/xlsemanal/'

HEADERS = {
    'User-Agent': (
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/124.0.0.0 Safari/537.36'
    ),
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'es-ES,es;q=0.9',
    'Referer': 'https://www.google.com/',
}

resp = requests.get(URL, headers=HEADERS, timeout=20)
print(f"Status: {resp.status_code}")
print(f"Bytes recibidos: {len(resp.content)}")

soup = BeautifulSoup(resp.text, 'lxml')

# Cuantos <article> hay?
articles = soup.find_all('article')
print(f"\n<article> encontrados: {len(articles)}")
for i, art in enumerate(articles[:3]):
    h = art.find(['h1','h2','h3','h4'])
    print(f"  [{i}] h-tag: {h.name if h else 'ninguno'} | texto: {h.get_text(strip=True)[:60] if h else '-'}")

# Cuantos <h2> hay?
h2s = soup.find_all('h2')
print(f"\n<h2> encontrados: {len(h2s)}")
for i, h in enumerate(h2s[:5]):
    a = h.find('a')
    print(f"  [{i}] texto: {h.get_text(strip=True)[:60]} | <a>: {'si -> '+a['href'][:60] if a else 'no'}")

# Simular exactamente lo que hace scrape_section
import re
AD_REGEX = re.compile(
    r'suscr[ií][pbó]|publicidad|nueva app|descarga|oferplan|jantour|'
    r'patrocin|anuncio|promo[^t]|regístrate|dating|encuentros|'
    r'accede gratis|hazte socio|boletín|newsletter|oferta|especial publicitario',
    re.IGNORECASE
)

print("\n--- Simulando scrape_section ---")
encontrados = 0
for art in articles:
    h_tag = art.find(['h1', 'h2', 'h3', 'h4'])
    if not h_tag:
        print("  SKIP: sin h-tag")
        continue
    title = h_tag.get_text(strip=True)
    if not title or len(title) < 12:
        print(f"  SKIP titulo corto: '{title[:40]}'")
        continue
    if AD_REGEX.search(title):
        print(f"  SKIP ad-regex: '{title[:60]}'")
        continue
    a_tag = h_tag.find('a') or art.find('a', href=True)
    if not a_tag:
        print(f"  SKIP sin <a>: '{title[:60]}'")
        continue
    print(f"  OK: '{title[:60]}'")
    encontrados += 1

print(f"\nArticulos que pasarian el filtro: {encontrados}")
