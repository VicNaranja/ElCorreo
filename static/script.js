/* script.js — El Correo News Digest */

var SECCIONES = [];   // datos cargados desde noticias.json
var PROXY_IMG = false; // true en la app de escritorio: las imágenes van por /proxy/img
var PROXY_RESPALDO = false; // hay /proxy/img para reintentar las imágenes que fallen
var GENERADO = null;   // fecha en que se extrajeron las noticias (ISO)
var LECTURA = 'no';    // vista de lectura: 'libre', 'clave' (hace falta la clave personal) o 'no'
var VISTA = 'portada'; // vista activa: 'portada' o el id de una sección
var REFRESCAR_SI_MIN = 10;  // si la copia recibida es más antigua, se espera a una descarga nueva

/* ── iPhone/iPad: sin zoom automático al tocar el buscador ─ */
// Safari amplía la página al enfocar un campo con letra de menos de 16 px y la
// desplaza. Con maximum-scale=1 deja de hacerlo; el zoom con dos dedos sigue
// funcionando en iOS. En Android no se pone porque allí sí lo bloquearía.
(function() {
  var iOS = /iPhone|iPad|iPod/.test(navigator.userAgent) ||
            (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);  // iPad con iPadOS
  var vp = document.querySelector('meta[name=viewport]');
  if (iOS && vp && !/maximum-scale/.test(vp.content)) vp.content += ', maximum-scale=1';
})();

/* ── Carga de noticias ──────────────────────────────────── */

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
  LECTURA = data.lectura || 'no';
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
      if (minutosDesde(data.generado) <= REFRESCAR_SI_MIN) return data;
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
// manual=true: sube a la primera noticia y avisa también si no hay nada nuevo.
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
      // Salto directo: el desplazamiento suave del CSS se corta al repintar
      if (manual) window.scrollTo({ top: 0, behavior: 'instant' });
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

// Repinta conservando la vista elegida y la búsqueda en curso
function repintar() {
  renderSecciones();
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
// Hora de una noticia en milisegundos; las que no tienen fecha van al final
function tiempoNoticia(art) {
  var t = art.f ? Date.parse(art.f) : NaN;
  return isNaN(t) ? -Infinity : t;
}

// Horóscopos: El Correo publica uno por signo, todos seguidos. Van en
// /sociedad/horoscopos/… y se titulan «Horóscopo de Aries hoy…»
function esHoroscopo(art) {
  return /\/horoscopos?\//i.test(art.url || '') || /^hor[oó]scopo/i.test(art.t || '');
}

// Portada: todas las noticias sin repetir, de la más reciente a la más antigua.
// Los horóscopos no salen aquí, solo en su sección.
// Una noticia que está en varias secciones sale una vez, con todas sus secciones.
function construirPortada() {
  var porClave = {};
  var lista = [];
  SECCIONES.forEach(function(sec) {
    (sec.arts || []).forEach(function(art) {
      if (esHoroscopo(art)) return;
      var clave = art.url || art.t;
      var ya = porClave[clave];
      if (ya) {
        if (ya.secs.indexOf(sec) < 0) ya.secs.push(sec);
        return;
      }
      var item = { art: art, secs: [sec] };
      porClave[clave] = item;
      lista.push(item);
    });
  });
  return ordenarPorFecha(lista);
}

// De la más reciente a la más antigua. sort es estable: las de la misma hora
// (o sin fecha) conservan el orden de El Correo
function ordenarPorFecha(items) {
  return items.sort(function(a, b) {
    var ta = tiempoNoticia(a.art), tb = tiempoNoticia(b.art);
    return ta === tb ? 0 : (tb > ta ? 1 : -1);
  });
}

// Vistas de la barra: Portada y una por sección, todas por fecha
function construirVistas() {
  var vistas = [{ id: 'portada', name: 'Portada', color: 'var(--accent)',
                  items: construirPortada(), portada: true }];
  SECCIONES.forEach(function(sec) {
    if (!sec.arts || sec.arts.length === 0) return;
    vistas.push({
      id: sec.id, name: sec.name, color: sec.color,
      items: ordenarPorFecha(sec.arts.map(function(art) { return { art: art, secs: [sec] }; }))
    });
  });
  return vistas;
}

function vistaDeURL() {
  return decodeURIComponent(location.hash.replace(/^#/, '')) || 'portada';
}

function renderSecciones() {
  var estado = document.getElementById('estado');
  var cont = document.getElementById('secciones');
  var nav = document.getElementById('jump-nav');

  estado.className = 'estado-carga oculto';
  cont.innerHTML = '';
  nav.innerHTML = '';

  var vistas = construirVistas();
  if (!vistas.some(function(v) { return v.id === VISTA; })) VISTA = 'portada';

  vistas.forEach(function(v) {
    // Botón de la barra: muestra solo esta vista
    var jb = document.createElement('button');
    jb.className = 'jump-btn';
    jb.dataset.vista = v.id;
    jb.textContent = v.name;
    jb.style.borderBottom = '3px solid ' + v.color;
    jb.onclick = function() {
      mostrarVista(v.id);
      window.scrollTo(0, 0);
    };
    nav.appendChild(jb);

    var secDiv = document.createElement('div');
    secDiv.className = 'seccion';
    secDiv.id = 'sec-' + v.id;

    var cab = document.createElement('div');
    cab.className = 'sec-cabecera';
    cab.style.background = v.color;
    cab.innerHTML =
      '<span class="sec-titulo">' + escHtml(v.name) + '</span>' +
      '<span class="sec-contador">' + v.items.length + ' noticias</span>';
    secDiv.appendChild(cab);

    var grid = document.createElement('div');
    grid.className = 'art-grid';
    secDiv.appendChild(grid);

    v.items.forEach(function(item) {
      grid.appendChild(crearCard(item.art, item.secs, v.portada));
    });

    cont.appendChild(secDiv);
  });

  // Mensaje "sin resultados" para búsqueda
  var noRes = document.createElement('div');
  noRes.className = 'no-resultados';
  noRes.id = 'no-resultados';
  noRes.innerHTML = '<p>No se encontraron noticias para tu búsqueda.</p>';
  cont.appendChild(noRes);

  mostrarVista(VISTA);
}

// Enseña solo la vista indicada, marca su botón y la guarda en la URL (#mundo)
// para que se conserve al volver de una noticia
function mostrarVista(id) {
  VISTA = id;
  document.querySelectorAll('.seccion').forEach(function(s) {
    s.hidden = s.id !== 'sec-' + id;
  });
  document.querySelectorAll('.jump-btn').forEach(function(b) {
    var activo = b.dataset.vista === id;
    b.classList.toggle('activo', activo);
    if (activo && b.scrollIntoView) b.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  });
  var hash = id === 'portada' ? '' : '#' + encodeURIComponent(id);
  if (location.hash !== hash) {
    history.replaceState(null, '', location.pathname + location.search + hash);
  }
  filtrar(document.getElementById('busqueda').value);
}

// «hace 25 min», «hace 3 h» o, si es de otro día, «15 dic, 13:47»
function textoFecha(iso) {
  var min = minutosDesde(iso);
  if (min < 24 * 60) return textoHace(Math.max(min, 0));
  var f = new Date(iso);
  return f.toLocaleDateString('es-ES', { day: 'numeric', month: 'short' }) + ', ' +
         f.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' });
}

function crearCard(art, secs, conSeccion) {
  var color = secs[0].color;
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
      // Web (Vercel): pedir la imagen al CDN sin enviar Referer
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

  // Con la vista de lectura disponible, la noticia se abre en /leer (misma pestaña);
  // si no, en elcorreo.com en otra pestaña
  var lectura = art.url && puedeLeer();
  function enlazar(a) {
    a.href = lectura ? urlLectura(art.url) : art.url;
    if (!lectura) { a.target = '_blank'; a.rel = 'noopener'; }
  }

  // Secciones (solo en la Portada) y hora de publicación
  if (conSeccion || art.f) {
    var meta = document.createElement('div');
    meta.className = 'art-meta';
    if (conSeccion) {
      secs.forEach(function(s) {
        var et = document.createElement('span');
        et.className = 'art-sec';
        et.textContent = s.name;
        et.style.color = s.color;
        meta.appendChild(et);
      });
    }
    if (art.f) {
      var hora = document.createElement('time');
      hora.className = 'art-hora';
      hora.dateTime = art.f;
      hora.textContent = textoFecha(art.f);
      hora.title = new Date(art.f).toLocaleString('es-ES');
      meta.appendChild(hora);
    }
    body.appendChild(meta);
  }

  var titulo = document.createElement('div');
  titulo.className = 'art-title';
  if (art.url) {
    var at = document.createElement('a');
    at.textContent = art.t || '';
    enlazar(at);
    titulo.appendChild(at);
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
    enlazar(mas);
    mas.textContent = 'Leer más →';
    mas.style.color = color;
    body.appendChild(mas);
  }

  card.appendChild(body);
  return card;
}

/* ── Búsqueda / filtro ──────────────────────────────────── */
// Busca dentro de la vista activa (en la Portada, en todas las noticias)
function filtrar(q) {
  var termino = q.toLowerCase().trim();

  document.querySelectorAll('.art-card').forEach(function(card) {
    var match = !termino ||
      card.dataset.titulo.includes(termino) ||
      card.dataset.resumen.includes(termino);
    card.classList.toggle('oculta', !match);
  });

  var activa = document.getElementById('sec-' + VISTA);
  var visibles = activa ? activa.querySelectorAll('.art-card:not(.oculta)').length : 0;
  var noRes = document.getElementById('no-resultados');
  if (noRes) {
    noRes.style.display = (termino && !visibles) ? 'block' : 'none';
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

/* ── Clave personal de lectura ──────────────────────────── */
// Se abre una vez la web con ?clave=XXXX: se guarda en este navegador y se quita de la URL.
function guardarClaveDeURL() {
  var params = new URLSearchParams(location.search);
  var clave = params.get('clave');
  if (clave === null) return;
  try { localStorage.setItem('claveLectura', clave); } catch (e) {}
  params.delete('clave');
  var q = params.toString();
  history.replaceState(null, '', location.pathname + (q ? '?' + q : '') + location.hash);
}

function claveLectura() {
  try { return localStorage.getItem('claveLectura') || ''; } catch (e) { return ''; }
}

function puedeLeer() {
  return LECTURA === 'libre' || (LECTURA === 'clave' && !!claveLectura());
}

function urlLectura(url) {
  return 'leer?url=' + encodeURIComponent(url);
}

/* ── Página de lectura (/leer?url=…) ────────────────────── */
function volverPortada() {
  // Si venimos de la portada, volver atrás conserva la posición; si no, ir a ella
  var mismaWeb = document.referrer && document.referrer.indexOf(location.origin) === 0;
  if (mismaWeb && history.length > 1) history.back();
  else location.href = './';
}

function cargarArticulo() {
  var url = new URLSearchParams(location.search).get('url') || '';
  var estado = document.getElementById('estado');

  fetch('api/articulo?url=' + encodeURIComponent(url), { headers: { 'X-Clave': claveLectura() } })
    .then(function(r) {
      return r.json().catch(function() { return { ok: false, error: 'HTTP ' + r.status }; })
        .then(function(d) {
          if (r.status === 401) {
            try { localStorage.removeItem('claveLectura'); } catch (e) {}
          }
          if (!d.ok) throw new Error(d.error || ('HTTP ' + r.status));
          return d;
        });
    })
    .then(function(d) {
      PROXY_IMG = !!d.proxy_img;
      PROXY_RESPALDO = !!d.proxy_respaldo;
      pintarArticulo(d);
      estado.className = 'estado-carga oculto';
    })
    .catch(function(err) {
      estado.innerHTML = '';
      var p = document.createElement('p');
      p.className = 'lector-error';
      p.textContent = '⚠️ No se pudo cargar la noticia: ' + err.message;
      estado.appendChild(p);
      if (/^https?:\/\//.test(url)) estado.appendChild(enlaceOriginal(url));
    });
}

function enlaceOriginal(url) {
  var a = document.createElement('a');
  a.className = 'lector-original';
  a.href = url;
  a.target = '_blank';
  a.rel = 'noopener';
  a.textContent = 'Leer en elcorreo.com →';
  return a;
}

function crearFotoLector(src, alt) {
  var img = document.createElement('img');
  var urlProxy = 'proxy/img?url=' + encodeURIComponent(src);
  var porProxy = PROXY_IMG;
  if (!porProxy) img.referrerPolicy = 'no-referrer';
  img.src = porProxy ? urlProxy : src;
  img.alt = alt || '';
  img.loading = 'lazy';
  img.onerror = function() {
    if (!porProxy && PROXY_RESPALDO) { porProxy = true; img.src = urlProxy; return; }
    var fig = img.closest('figure');
    if (fig) fig.remove();
  };
  return img;
}

function pintarArticulo(d) {
  var art = document.getElementById('articulo');
  art.innerHTML = '';
  document.title = (d.titulo || 'Noticia') + ' — El Correo';

  function add(tag, clase, texto) {
    var el = document.createElement(tag);
    if (clase) el.className = clase;
    if (texto) el.textContent = texto;
    art.appendChild(el);
    return el;
  }

  add('h1', 'lector-titulo', d.titulo);
  if (d.subtitulo) add('p', 'lector-subtitulo', d.subtitulo);

  var meta = [];
  if (d.autores && d.autores.length) meta.push(d.autores.join(', '));
  if (d.fecha) {
    var f = new Date(d.fecha);
    if (!isNaN(f)) {
      meta.push(f.toLocaleDateString('es-ES', { day: 'numeric', month: 'long', year: 'numeric' }) +
        ', ' + f.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' }));
    }
  }
  if (meta.length) add('p', 'lector-meta', meta.join(' · '));

  (d.bloques || []).forEach(function(b) {
    if (b.tipo === 'foto') {
      var fig = add('figure', 'lector-foto');
      fig.appendChild(crearFotoLector(b.src, b.pie || d.titulo));
      if (b.pie) {
        var cap = document.createElement('figcaption');
        cap.textContent = b.pie;
        fig.appendChild(cap);
      }
    } else if (b.tipo === 'ladillo') {
      add('h2', 'lector-ladillo', b.texto);
    } else if (b.tipo === 'destacado') {
      add('blockquote', 'lector-destacado', b.texto);
    } else {
      add('p', 'lector-p', b.texto);
    }
  });

  if (d.premium) {
    /*
    var aviso = add('div', 'lector-premium');
    aviso.innerHTML = '<strong>🔒 Noticia para suscriptores.</strong> ' +
      'Aquí solo aparece la parte que El Correo muestra sin suscripción.';
      */
  }

  var pie = add('div', 'lector-pie');
  pie.appendChild(enlaceOriginal(d.url));
  art.hidden = false;
}

/* ── Inicio ─────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', function() {
  guardarClaveDeURL();
  restaurarZoom();
  if (document.getElementById('lector')) {
    cargarArticulo();
  } else {
    aplicarColumnas();
    VISTA = vistaDeURL();
    cargarNoticias();
  }
});
