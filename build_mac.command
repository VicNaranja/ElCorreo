#!/bin/zsh
# Genera dist/ElCorreo.app con PyInstaller (equivalente Mac de build.bat)
cd "$(dirname "$0")"

VENV="$HOME/.venvs/elcorreo"

if [ ! -x "$VENV/bin/python" ]; then
    echo "Creando entorno e instalando dependencias..."
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install --upgrade pip -q
    "$VENV/bin/pip" install flask requests beautifulsoup4 lxml pywebview -q
fi
"$VENV/bin/pip" install pyinstaller -q

echo "Compilando ElCorreo.app..."
"$VENV/bin/pyinstaller" ElCorreo-mac.spec --noconfirm --workpath /tmp/elcorreo-build

echo ""
echo "Listo: dist/ElCorreo.app"
echo "Puedes arrastrarlo a /Aplicaciones si quieres."
