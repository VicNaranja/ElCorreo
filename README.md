# El Correo News

Digest diario de noticias de [elcorreo.com](https://www.elcorreo.com) organizado por secciones.

## Características

- Noticias agrupadas por secciones (Bizkaia, Política, Deportes, Athletic...)
- Imágenes de cada noticia
- Búsqueda en tiempo real
- Actualización con un clic

## Uso local

Requiere Python 3.9+

### macOS

Doble clic en `iniciar.command` (la primera vez crea el entorno e instala
las dependencias automáticamente). Se abre una ventana nativa con la app.

En macOS la app usa el puerto **5010** (el 5000 lo ocupa el Receptor de
AirPlay del sistema): `http://localhost:5010`

### Windows

Doble clic en `iniciar.bat`, o bien:

```bash
pip install -r requirements.txt
python app.py
```

## Generar aplicación standalone

**macOS**: doble clic en `build_mac.command` → genera `dist/ElCorreo.app`
(arrástralo a Aplicaciones si quieres tenerlo en el Launchpad).

**Windows**: `build.bat` → genera `dist/ElCorreo.exe`.
