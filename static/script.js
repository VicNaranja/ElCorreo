/* script.js — El Correo News Digest */

var SECCIONES = [];   // datos cargados desde noticias.json
var PROXY_IMG = false; // true en la app de escritorio: las imágenes van por /proxy/img
var PROXY_RESPALDO = false; // hay /proxy/img para reintentar las imágenes que fallen
var SERVIDOR = false;  // la respuesta viene de Flask (admite ?fresco=1); false en GitHub Pages
var GENERADO = null;   // fecha en que se extrajeron las noticias (ISO)
var REFRESCAR_SI_MIN = 10;  // si la copia recibida es más antigua, se espera a una descarga nueva

/* ── Carga de noticias ──────────────────────────────────── */

// Ruta relativa: funciona en Flask/Vercel (/noticias.json) y en GitHub Pages
// (/ElCorreo/noticias.json).
// · Normal: sin parámetros, para que el CDN de Vercel sirva su copia al instante.
//   cache:'no-cache' hace que el navegador pregunte siempre (no usa su copia sin más).
// · fresco: ?fresco=1 salta el CDN y el servidor descarga de nuevo elcorreo.com
//   (salvo que la última descarga sea de hace menos de un minuto).
function pedirNoticias(fresco) {
  var url = fresco ? 'noticias.json?fresco=1' : 'noticias.json';
  return fetch(url, { cache: fresco ? 'no-store' : 'no-cache' })
    .then(function(r) {
      if (!r.ok) {
        return r.json().catch(function() { return {}; }).then(function(d) {
          throw new Error(d.error || ('HTTP ' + r.status));
        });
      }
      return r.json();
    })
    .then(function(data) {
      if (!data.ok) throw new Error(data.error || 'Error desconocido');
      return data;
    });
}

function aplicarDatos(data) {
  SECCIONES = data.secciones;
  PROXY_IMG = !!data.proxy_img;
  PROXY_RESPALDO = !!data.proxy_respaldo;
  SERVIDOR = !!data.servidor;
  GENERADO = data.generado || null;
}

function minutosDesde(iso) {
  var t = iso ? new Date(iso).getTime() : NaN;
  return isNaN(t) ? Infinity : (Date.now() - t) / 60000;
}

function textoHace(min) {
  min = Math.round(min);
  if (min < 1) return 'hace menos de 1 min';
  return 'hace ' + (min < 60 ? min + ' min' : Math.floor(min / 60) + ' h');
}

// Carga inicial. Si la copia que da el CDN es reciente, se muestra al momento.
// Si es antigua (más de REFRESCAR_SI_MIN), no se enseña: se espera a una descarga
// nueva para que la página no cambie delante del usuario. Si esa descarga falla,
// se muestra la copia antigua.
function cargarNoticias() {
  var btn = document.getElementById('btn-actualizar');
  var estado = document.getElementById('estado');
  var cont = document.getElementById('secciones');

  btn.disabled = true;
  btn.textContent = '⏳ Cargando…';
  estado.className = 'estado-carga';
  estado.innerHTML = '<div class="spinner"></div><p id="estado-texto">Cargando noticias de El Correo…</p>';
  cont.innerHTML = '';

  pedirNoticias(false)
    .then(function(data) {
      if (!data.servidor || minutosDesde(data.generado) <= REFRESCAR_SI_MIN) return data;
      var txt = document.getElementById('estado-texto');
      if (txt) txt.textContent = 'Descargando las últimas noticias…';
      return pedirNoticias(true).catch(function(err) {
        mostrarAviso('⚠️ No se pudieron descargar las últimas noticias: ' + err.message, 3500);
        return data;  // mejor la copia antigua que nada
      });
    })
    .then(function(data) {
      aplicarDatos(data);
      renderSecciones();
      actualizarPie();
    })
    .catch(mostrarError)
    .finally(function() {
      btn.disabled = false;
      btn.textContent = '↻ Actualizar';
    });
}

// Botón «Actualizar»: pide noticias frescas sin vaciar la página y repinta si son más nuevas.
// manual=true: avisa también si no hay nada nuevo.
function refrescar(manual) {
  var btn = document.getElementById('btn-actualizar');
  var pie = document.getElementById('pie-fecha');
  btn.disabled = true;
  btn.textContent = '⏳ Actualizando…';
  if (pie) pie.textContent = 'Buscando noticias más recientes…';

  return pedirNoticias(true)
    .then(function(data) {
      var anterior = GENERADO;
      if (!anterior || data.generado !== anterior || !SECCIONES.length) {
        aplicarDatos(data);
        repintar();
        if (manual) mostrarAviso('Noticias actualizadas');
      } else if (manual) {
        mostrarAviso('Ya tienes las noticias de ' + textoHace(minutosDesde(GENERADO)));
      }
      actualizarPie();
    })
    .catch(function(err) {
      actualizarPie();
      if (!SECCIONES.length) { mostrarError(err); return; }
      if (manual) mostrarAviso('⚠️ No se pudo actualizar: ' + err.message, 3000);
    })
    .finally(function() {
      btn.disabled = false;
      btn.textContent = '↻ Actualizar';
    });
}

// Botón «Actualizar»
function actualizar() {
  if (!SECCIONES.length) { cargarNoticias(); return; }
  refrescar(true);
}

// Repinta conservando las secciones plegadas y la búsqueda en curso
function repintar() {
  var plegadas = {};
  document.querySelectorAll('.seccion.colapsada').forEach(function(s) { plegadas[s.id] = true; });
  renderSecciones();
  document.querySelectorAll('.seccion').forEach(function(s) {
    if (plegadas[s.id]) toggleSec(s);
  });
  var q = document.getElementById('busqueda').value;
  if (q) filtrar(q);
}

function mostrarError(err) {
  var estado = document.getElementById('estado');
  estado.className = 'estado-carga';
  estado.innerHTML =
    '<p style="color:#c00;font-family:sans-serif">⚠️ Error al cargar: ' +
    escHtml(err.message) + '</p>' +
    '<button onclick="cargarNoticias()" style="margin-top:12px;padding:8px 20px;' +
    'background:#c8001e;color:#fff;border:none;border-radius:20px;cursor:pointer;' +
    'font-size:.85rem">Reintentar</button>';
}

/* ── Renderizado ────────────────────────────────────────── */
function renderSecciones() {
  var estado = document.getElementById('estado');
  var cont = document.getElementById('secciones');
  var nav = document.getElementById('jump-nav');

  estado.className = 'estado-carga oculto';
  cont.innerHTML = '';
  nav.innerHTML = '';

  SECCIONES.forEach(function(sec) {
    if (!sec.arts || sec.arts.length === 0) return;

    // Botón de salto
    var jb = document.createElement('button');
    jb.className = 'jump-btn';
    jb.textContent = sec.name;
    jb.style.borderBottom = '3px solid ' + sec.color;
    jb.onclick = function() {
      // Dejar hueco para la cabecera fija (su altura cambia en móvil y con el zoom)
      var destino = document.getElementById('sec-' + sec.id);
      destino.style.scrollMarginTop = (document.getElementById('top').offsetHeight + 12) + 'px';
      destino.scrollIntoView({ behavior: 'smooth', block: 'start' });
    };
    nav.appendChild(jb);

    // Sección
    var secDiv = document.createElement('div');
    secDiv.className = 'seccion';
    secDiv.id = 'sec-' + sec.id;

    // Cabecera de sección
    var cab = document.createElement('div');
    cab.className = 'sec-cabecera';
    cab.style.background = sec.color;
    cab.innerHTML =
      '<span class="sec-titulo">' + sec.name + '</span>' +
      '<span style="display:flex;align-items:center;gap:10px">' +
        '<span class="sec-contador">' + sec.arts.length + ' noticias</span>' +
        '<span class="sec-toggle">▾</span>' +
      '</span>';
    cab.onclick = function() { toggleSec(secDiv); };
    secDiv.appendChild(cab);

    // Grid de artículos
    var body = document.createElement('div');
    body.className = 'sec-body';
    var grid = document.createElement('div');
    grid.className = 'art-grid';
    body.appendChild(grid);
    secDiv.appendChild(body);

    sec.arts.forEach(function(art) {
      grid.appendChild(crearCard(art, sec.color));
    });

    // Fijar max-height para animación
    requestAnimationFrame(function() {
      body.style.maxHeight = body.scrollHeight + 'px';
    });

    cont.appendChild(secDiv);
  });

  // Mensaje "sin resultados" para búsqueda
  var noRes = document.createElement('div');
  noRes.className = 'no-resultados';
  noRes.id = 'no-resultados';
  noRes.innerHTML = '<p>No se encontraron noticias para tu búsqueda.</p>';
  cont.appendChild(noRes);
}

function crearCard(art, color) {
  var card = document.createElement('div');
  card.className = 'art-card';
  card.dataset.titulo = (art.t || '').toLowerCase();
  card.dataset.resumen = (art.res || '').toLowerCase();

  // Imagen
  var imgWrap = document.createElement('div');
  imgWrap.className = 'art-img-wrap';
  if (art.img) {
    var img = document.createElement('img');
    var urlProxy = 'proxy/img?url=' + encodeURIComponent(art.img);
    var porProxy = PROXY_IMG;
    if (porProxy) {
      // App de escritorio: usar el proxy local para evitar problemas de Referer
      img.src = urlProxy;
    } else {
      // Web (Vercel / GitHub Pages): pedir la imagen al CDN sin enviar Referer
      img.referrerPolicy = 'no-referrer';
      img.src = art.img;
    }
    img.alt = art.t || '';
    img.loading = 'lazy';
    img.onerror = function() {
      if (!porProxy && PROXY_RESPALDO) {
        // Reintentar una vez a través del proxy del servidor
        porProxy = true;
        img.src = urlProxy;
        return;
      }
      imgWrap.innerHTML = '<div class="art-no-img">📰</div>';
    };
    imgWrap.appendChild(img);
  } else {
    imgWrap.innerHTML = '<div class="art-no-img">📰</div>';
  }
  card.appendChild(imgWrap);

  // Cuerpo
  var body = document.createElement('div');
  body.className = 'art-body';

  var titulo = document.createElement('div');
  titulo.className = 'art-title';
  if (art.url) {
    titulo.innerHTML = '<a href="' + art.url + '" target="_blank" rel="noopener">' +
      escHtml(art.t) + '</a>';
  } else {
    titulo.textContent = art.t || '';
  }
  body.appendChild(titulo);

  if (art.res) {
    var resumen = document.createElement('p');
    resumen.className = 'art-summary';
    resumen.textContent = art.res;
    body.appendChild(resumen);
  }

  if (art.url) {
    var mas = document.createElement('a');
    mas.className = 'art-more';
    mas.href = art.url;
    mas.target = '_blank';
    mas.rel = 'noopener';
    mas.textContent = 'Leer más →';
    mas.style.color = color;
    body.appendChild(mas);
  }

  card.appendChild(body);
  return card;
}

/* ── Colapsar/expandir sección ──────────────────────────── */
function toggleSec(secDiv) {
  var body = secDiv.querySelector('.sec-body');
  var colapsada = secDiv.classList.contains('colapsada');
  if (colapsada) {
    secDiv.classList.remove('colapsada');
    body.style.maxHeight = body.scrollHeight + 'px';
  } else {
    secDiv.classList.add('colapsada');
    body.style.maxHeight = '0';
  }
}

/* ── Búsqueda / filtro ──────────────────────────────────── */
function filtrar(q) {
  var termino = q.toLowerCase().trim();
  var hayResultados = false;

  document.querySelectorAll('.seccion').forEach(function(secDiv) {
    var visibles = 0;
    secDiv.querySelectorAll('.art-card').forEach(function(card) {
      var match = !termino ||
        card.dataset.titulo.includes(termino) ||
        card.dataset.resumen.includes(termino);
      card.classList.toggle('oculta', !match);
      if (match) visibles++;
    });

    if (termino) {
      // Expandir secciones con resultados, ocultar las vacías
      if (visibles > 0) {
        secDiv.style.display = '';
        secDiv.classList.remove('colapsada');
        var body = secDiv.querySelector('.sec-body');
        body.style.maxHeight = body.scrollHeight + 'px';
        hayResultados = true;
      } else {
        secDiv.style.display = 'none';
      }
    } else {
      secDiv.style.display = '';
    }
  });

  var noRes = document.getElementById('no-resultados');
  if (noRes) {
    noRes.style.display = (termino && !hayResultados) ? 'block' : 'none';
  }
}

/* ── Pie de página ──────────────────────────────────────── */
function actualizarPie() {
  var pie = document.getElementById('pie-fecha');
  if (!pie) return;
  var fecha = GENERADO ? new Date(GENERADO) : new Date();
  if (isNaN(fecha)) fecha = new Date();
  var opts = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit' };
  var texto = 'Actualizado: ' + fecha.toLocaleDateString('es-ES', opts);
  var min = minutosDesde(fecha.toISOString());
  if (min >= 1) texto += ' (' + textoHace(min) + ')';
  pie.textContent = texto;
}

/* ── Utilidades ─────────────────────────────────────────── */
function escHtml(str) {
  return (str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/* ── Zoom de texto (Cmd/Ctrl + / − / 0) ─────────────────── */
var ZOOM_NIVELES = [0.7, 0.8, 0.9, 1, 1.1, 1.25, 1.4, 1.6, 1.8, 2];
var ZOOM_DEFECTO = 1.25;  // nivel inicial si el usuario no ha ajustado nada
var zoomIdx = ZOOM_NIVELES.indexOf(ZOOM_DEFECTO);

function aplicarZoom() {
  document.documentElement.style.zoom = ZOOM_NIVELES[zoomIdx];
  try { localStorage.setItem('zoomIdx', zoomIdx); } catch (e) {}

  // Recalcular alturas de las secciones expandidas (animación max-height)
  document.querySelectorAll('.seccion:not(.colapsada) .sec-body').forEach(function(b) {
    b.style.maxHeight = 'none';
    b.style.maxHeight = b.scrollHeight + 'px';
  });

  // Indicador temporal con el % de zoom
  mostrarAviso(Math.round(ZOOM_NIVELES[zoomIdx] * 100) + ' %');
}

/* ── Aviso temporal (abajo, centrado) ───────────────────── */
function mostrarAviso(texto, ms) {
  var ind = document.getElementById('aviso');
  if (!ind) {
    ind = document.createElement('div');
    ind.id = 'aviso';
    ind.style.cssText =
      'position:fixed;bottom:24px;left:50%;transform:translateX(-50%);z-index:9999;' +
      'padding:8px 16px;text-align:center;' +
      'background:rgba(0,0,0,.75);color:#fff;border-radius:16px;max-width:80vw;' +
      'font-family:sans-serif;font-size:13px;transition:opacity .3s;pointer-events:none';
    document.body.appendChild(ind);
  }
  ind.textContent = texto;
  ind.style.opacity = '1';
  clearTimeout(ind._timer);
  ind._timer = setTimeout(function() { ind.style.opacity = '0'; }, ms || 1800);
}

function cambiarZoom(delta) {
  var nuevo = zoomIdx + delta;
  if (nuevo < 0 || nuevo >= ZOOM_NIVELES.length) return;
  zoomIdx = nuevo;
  aplicarZoom();
}

document.addEventListener('keydown', function(e) {
  if (!e.metaKey && !e.ctrlKey) return;
  var k = e.key;
  if (k === '+' || k === '=') {        // '=' es la misma tecla que '+' sin Shift
    e.preventDefault(); cambiarZoom(1);
  } else if (k === '-' || k === '_') {
    e.preventDefault(); cambiarZoom(-1);
  } else if (k === '0') {
    e.preventDefault(); zoomIdx = ZOOM_NIVELES.indexOf(1); aplicarZoom();
  }
});

function restaurarZoom() {
  try {
    var guardado = parseInt(localStorage.getItem('zoomIdx'), 10);
    if (!isNaN(guardado) && guardado >= 0 && guardado < ZOOM_NIVELES.length) {
      zoomIdx = guardado;
    }
  } catch (e) {}
  document.documentElement.style.zoom = ZOOM_NIVELES[zoomIdx];
}

/* ── Columnas fijas: ?columnas=1 (admite de 1 a 6) ──────── */
function aplicarColumnas() {
  var n = parseInt(new URLSearchParams(location.search).get('columnas'), 10);
  if (!(n >= 1 && n <= 6)) return;  // sin parámetro o fuera de rango: rejilla automática
  var html = document.documentElement;
  html.classList.add('columnas-fijas', 'columnas-' + n);
  html.style.setProperty('--columnas', n);
}

/* ── Inicio ─────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', function() {
  aplicarColumnas();
  restaurarZoom();
  cargarNoticias();
});
