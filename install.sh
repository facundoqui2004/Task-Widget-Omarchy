#!/usr/bin/env bash
set -e

DEST_DIR="$HOME/.config/todo-widget"
mkdir -p "$DEST_DIR"

cp -f main.py "$DEST_DIR/main.py"
cp -f style.css "$DEST_DIR/style.css"
if [ ! -f "$DEST_DIR/settings.json" ]; then
    cp -f settings.json "$DEST_DIR/settings.json"
fi
if [ ! -f "$DEST_DIR/tasks.json" ]; then
    cp -f tasks.json "$DEST_DIR/tasks.json"
fi

chmod +x "$DEST_DIR/main.py"

echo "Task Widget Omarchy instalado exitosamente en $DEST_DIR"
