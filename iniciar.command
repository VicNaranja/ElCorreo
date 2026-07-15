#!/bin/zsh
# Lanzador de El Correo News para macOS (doble clic desde Finder)
cd "$(dirname "$0")"

VENV="$HOME/.venvs/elcorreo"

# Crear el entorno virtual e instalar dependencias si no existe
if [ ! -x "$VENV/bin/python" ]; then
    echo "Primera ejecución: creando entorno e instalando dependencias..."
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install --upgrade pip -q
    "$VENV/bin/pip" install flask requests beautifulsoup4 lxml pywebview -q
fi

echo "Iniciando El Correo News..."
exec "$VENV/bin/python" app.py
