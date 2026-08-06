# ⚡ Task Widget Omarchy

Widget de tareas minimalista, elegante y ligero construido de forma nativa para **Hyprland** y la experiencia **Omarchy Linux**. Inspirado en el estándar estético de **Antigravity Habit Tracker**, ofrece una gestión eficiente de pendientes directamente en el escritorio con integración transparente de Wayland.

---

## 🌟 Características Principales

- **🎨 Diseño Minimalista & Antigravity Standard:** Interfaz limpia con glassmorphism moderno, tipografía refinada y soporte para temas **Oscuro (Dark)** y **Claro (Light)**.
- **🖥️ Integración Nativa Wayland (GTK4 Layer Shell):** Funciona directamente como capa del entorno de escritorio Hyprland sin bordes de ventana molestos ni consumo innecesario de recursos.
- **🔄 Control Único de Instancia (Toggle Single-Instance):** Asigna un atajo de teclado en Hyprland para mostrar u ocultar el widget al instante.
- **📌 Modo Fondo / Siempre Visible:** Alterna fácilmente entre renderizarse fijado en la capa de fondo (`bottom`) o flotar por encima de otras ventanas (`top`).
- **🏷️ Gestión de Categorías:** Organiza tus actividades en categorías prediseñadas (*General, Trabajo, Personal, Estudio, Urgente*) o crea tus propias etiquetas personalizadas.
- **🔴 Nivel de Prioridad:** Indicadores visuales de prioridad (*Alta, Media, Normal*) mediante badges de color discreto.
- **📅 Selector de Fechas Límite & Calendario Popover:** Asigna fechas de vencimiento con cálculo automático de días (*Hoy, Mañana, Vencida, En X días*).
- **📊 Barra de Progreso Dinámica:** Visualiza instantáneamente la tasa de finalización de tus objetivos del día.
- **📐 Redimensionamiento Interactivo:** Ajusta el ancho y alto del widget en tiempo real desde el menú flotante o mediante presets rápidos.

---

## 🛠️ Requisitos del Sistema

- **Distribución:** Arch Linux / Omarchy Linux (o cualquier sistema Linux con Wayland + Hyprland).
- **Dependencias del Sistema:**
  - Python 3.10+
  - GTK4 (`gtk4`)
  - Gtk4 Layer Shell (`libgtk4-layer-shell`)
  - PyGObject (`python-gobject`)

En distribuciones basadas en Arch Linux:

```bash
sudo pacman -S gtk4 libgtk4-layer-shell python-gobject
```

---

## 🚀 Instalación Rápida

1. **Clonar el repositorio:**

```bash
git clone git@github.com:facundoqui2004/Task-Widget-Omarchy.git
cd Task-Widget-Omarchy
```

2. **Ejecutar el script de instalación:**

```bash
./install.sh
```

El script copiará y preparará la aplicación en `~/.config/todo-widget/`.

---

## ⌨️ Configuración de Keybinding en Hyprland

Para abrir y cerrar el widget de tareas con una tecla de acceso rápido (por ejemplo `SUPER + T`), añade la siguiente línea a tu archivo `~/.config/hypr/bindings.conf`:

```ini
bind = SUPER, T, exec, python3 ~/.config/todo-widget/main.py
```

*Si ejecutas el comando nuevamente mientras el widget está activo, se cerrará automáticamente (Comportamiento Toggle).*

---

## ⚙️ Estructura del Proyecto

```
Task-Widget-Omarchy/
├── main.py             # Código fuente de la aplicación GTK4
├── style.css           # Estilos CSS y temas (Dark / Light)
├── settings.json       # Configuración por defecto (posiciones, capas, dimensiones)
├── tasks.json          # Estructura inicial de tareas
├── install.sh          # Script automatizado de instalación
├── start-widget.sh     # Script lanzador
├── LICENSE             # Licencia MIT
└── README.md           # Documentación
```

---

## ⚙️ Personalización (`settings.json`)

El archivo `~/.config/todo-widget/settings.json` almacena las preferencias del usuario:

```json
{
  "position": "top-right",
  "layer": "bottom",
  "margin_top": 60,
  "margin_right": 30,
  "margin_bottom": 30,
  "margin_left": 30,
  "width": 420,
  "height": 350,
  "theme": "dark",
  "categories": [
    "General",
    "Trabajo",
    "Personal",
    "Estudio",
    "Urgente"
  ]
}
```

---

## 📄 Licencia

Este proyecto está bajo la Licencia [MIT](LICENSE).
