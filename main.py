#!/usr/bin/env python3
import os
import sys

LAYER_SO = "/usr/lib/libgtk4-layer-shell.so"
if os.path.exists(LAYER_SO) and ("LD_PRELOAD" not in os.environ or LAYER_SO not in os.environ.get("LD_PRELOAD", "")):
    existing = os.environ.get("LD_PRELOAD", "")
    os.environ["LD_PRELOAD"] = f"{LAYER_SO}:{existing}".strip(":")
    os.execv(sys.executable, [sys.executable] + sys.argv)

import json
import uuid
import signal
import atexit
from datetime import datetime, date, timedelta

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Gtk4LayerShell', '1.0')
from gi.repository import Gtk, Gdk, Gtk4LayerShell, GLib

CONFIG_DIR = os.path.expanduser("~/.config/todo-widget")
DATA_FILE = os.path.join(CONFIG_DIR, "tasks.json")
SETTINGS_FILE = os.path.join(CONFIG_DIR, "settings.json")
CSS_FILE = os.path.join(CONFIG_DIR, "style.css")
PID_FILE = os.path.join(CONFIG_DIR, "widget.pid")

DEFAULT_CATEGORIES = ["General", "Trabajo", "Personal", "Estudio", "Urgente"]


def check_single_instance_toggle():
    my_pid = os.getpid()
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content:
                    old_pid = int(content)
                    if old_pid != my_pid:
                        try:
                            os.kill(old_pid, 0)
                            os.kill(old_pid, signal.SIGTERM)
                            try:
                                os.remove(PID_FILE)
                            except Exception:
                                pass
                            sys.exit(0)
                        except OSError:
                            pass
        except Exception:
            pass

    os.makedirs(CONFIG_DIR, exist_ok=True)
    try:
        with open(PID_FILE, "w", encoding="utf-8") as f:
            f.write(str(my_pid))
    except Exception:
        pass


def cleanup_pid_file():
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if content and int(content) == os.getpid():
                    os.remove(PID_FILE)
        except Exception:
            pass


def format_due_date_info(due_date_str):
    if not due_date_str:
        return None, "", "none"
    try:
        due_d = datetime.strptime(due_date_str, "%Y-%m-%d").date()
        today = date.today()
        diff = (due_d - today).days

        if diff < 0:
            days_abs = abs(diff)
            return diff, f"Vencida (-{days_abs}d)", "overdue"
        elif diff == 0:
            return 0, "Hoy", "today"
        elif diff == 1:
            return 1, "Mañana", "tomorrow"
        elif diff <= 7:
            return diff, f"En {diff}d ({due_d.strftime('%d/%m')})", "soon"
        else:
            return diff, f"{due_d.strftime('%d/%m')} (En {diff}d)", "future"
    except Exception:
        return None, "", "none"


def get_category_badge_class(cat):
    c = str(cat).lower().strip()
    if c == "general":
        return "cat-general"
    elif c == "trabajo":
        return "cat-trabajo"
    elif c == "personal":
        return "cat-personal"
    elif c == "estudio":
        return "cat-estudio"
    elif c == "urgente":
        return "cat-urgente"
    else:
        return "cat-custom"


def get_task_sort_key(task):
    is_completed = 1 if task.get("completed", False) else 0
    due_date = task.get("due_date")
    due_key = due_date if due_date else "9999-99-99"
    prio_map = {"Alta": 0, "Media": 1, "Normal": 2}
    prio_key = prio_map.get(task.get("priority", "Normal"), 2)
    return (is_completed, due_key, prio_key)


class TaskManager:
    def __init__(self, settings_mgr):
        self.settings_mgr = settings_mgr
        self.tasks = []
        self.load_tasks()

    def load_tasks(self):
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, "r", encoding="utf-8") as f:
                    self.tasks = json.load(f)
                    for task in self.tasks:
                        if "category" not in task or not task["category"]:
                            task["category"] = "General"
            except Exception:
                self.tasks = []
        else:
            today = date.today()
            self.tasks = [
                {
                    "id": str(uuid.uuid4()),
                    "text": "Bienvenido a tu widget de tareas minimalista",
                    "completed": False,
                    "priority": "Normal",
                    "category": "General",
                    "due_date": today.isoformat(),
                    "created_at": datetime.now().strftime("%H:%M")
                },
                {
                    "id": str(uuid.uuid4()),
                    "text": "Organiza tus actividades por categoría y tema",
                    "completed": False,
                    "priority": "Media",
                    "category": "Trabajo",
                    "due_date": (today + timedelta(days=3)).isoformat(),
                    "created_at": datetime.now().strftime("%H:%M")
                }
            ]
            self.save_tasks()

    def save_tasks(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        try:
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(self.tasks, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get_all_categories(self):
        cats = list(self.settings_mgr.settings.get("categories", DEFAULT_CATEGORIES))
        for t in self.tasks:
            c = t.get("category", "General")
            if c and c not in cats:
                cats.append(c)
        return cats

    def add_category(self, cat_name):
        cat = str(cat_name).strip()
        if not cat:
            return
        cats = list(self.settings_mgr.settings.get("categories", list(DEFAULT_CATEGORIES)))
        if cat not in cats:
            cats.append(cat)
            self.settings_mgr.settings["categories"] = cats
            self.settings_mgr.save_settings()

    def delete_category(self, cat_name):
        cats = list(self.settings_mgr.settings.get("categories", list(DEFAULT_CATEGORIES)))
        if cat_name in cats:
            cats.remove(cat_name)
            self.settings_mgr.settings["categories"] = cats
            self.settings_mgr.save_settings()

        fallback = "General" if ("General" in cats or not cats) else cats[0]
        modified = False
        for t in self.tasks:
            if t.get("category") == cat_name:
                t["category"] = fallback
                modified = True
        if modified:
            self.save_tasks()

    def add_task(self, text, priority="Normal", due_date=None, category="General"):
        if not text.strip():
            return None
        task = {
            "id": str(uuid.uuid4()),
            "text": text.strip(),
            "completed": False,
            "priority": priority,
            "category": category if category else "General",
            "due_date": due_date,
            "created_at": datetime.now().strftime("%H:%M")
        }
        self.tasks.insert(0, task)
        self.save_tasks()
        return task

    def toggle_task(self, task_id):
        for task in self.tasks:
            if task["id"] == task_id:
                task["completed"] = not task["completed"]
                break
        self.save_tasks()

    def update_task_text(self, task_id, new_text):
        for task in self.tasks:
            if task["id"] == task_id:
                task["text"] = new_text.strip()
                break
        self.save_tasks()

    def update_task_details(self, task_id, text=None, priority=None, category=None, due_date=None):
        for task in self.tasks:
            if task["id"] == task_id:
                if text is not None:
                    task["text"] = text.strip()
                if priority is not None:
                    task["priority"] = priority
                if category is not None:
                    task["category"] = category
                if due_date is not None:
                    task["due_date"] = due_date
                break
        self.save_tasks()

    def update_task_due_date(self, task_id, due_date_str):
        for task in self.tasks:
            if task["id"] == task_id:
                task["due_date"] = due_date_str
                break
        self.save_tasks()

    def delete_task(self, task_id):
        self.tasks = [t for t in self.tasks if t["id"] != task_id]
        self.save_tasks()

    def clear_completed(self):
        self.tasks = [t for t in self.tasks if not t["completed"]]
        self.save_tasks()

    def get_stats(self):
        total = len(self.tasks)
        completed = sum(1 for t in self.tasks if t["completed"])
        return total, completed


class SettingsManager:
    def __init__(self):
        self.defaults = {
            "position": "top-right",
            "layer": "bottom",
            "margin_top": 60,
            "margin_right": 30,
            "margin_bottom": 30,
            "margin_left": 30,
            "width": 420,
            "height": 350,
            "theme": "dark",
            "categories": ["General", "Trabajo", "Personal", "Estudio", "Urgente"]
        }
        self.settings = dict(self.defaults)
        self.load_settings()

    def load_settings(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.settings.update(data)
            except Exception:
                pass

    def save_settings(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


class TodoWidgetApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.omarchy.todowidget")
        self.settings_mgr = SettingsManager()
        self.task_mgr = TaskManager(self.settings_mgr)
        self.filter_mode = "all"
        self.category_filter = "all"
        self.theme_mode = self.settings_mgr.settings.get("theme", "dark")
        self.window = None
        self.is_collapsed = False
        self.current_new_due_date = None

    def do_activate(self):
        if not self.window:
            self.load_css()
            self.build_ui()
        self.window.present()

    def load_css(self):
        if os.path.exists(CSS_FILE):
            provider = Gtk.CssProvider()
            provider.load_from_path(CSS_FILE)
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(),
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

    def apply_layer_settings(self):
        Gtk4LayerShell.init_for_window(self.window)
        Gtk4LayerShell.set_namespace(self.window, "todo-widget")

        layer_str = self.settings_mgr.settings.get("layer", "bottom")
        if layer_str == "top":
            Gtk4LayerShell.set_layer(self.window, Gtk4LayerShell.Layer.TOP)
        else:
            Gtk4LayerShell.set_layer(self.window, Gtk4LayerShell.Layer.BOTTOM)

        Gtk4LayerShell.set_keyboard_mode(self.window, Gtk4LayerShell.KeyboardMode.ON_DEMAND)

        Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.TOP, False)
        Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.BOTTOM, False)
        Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.LEFT, False)
        Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.RIGHT, False)

        pos = self.settings_mgr.settings.get("position", "top-right")
        m_top = self.settings_mgr.settings.get("margin_top", 60)
        m_right = self.settings_mgr.settings.get("margin_right", 30)
        m_bottom = self.settings_mgr.settings.get("margin_bottom", 30)
        m_left = self.settings_mgr.settings.get("margin_left", 30)

        if pos == "top-right":
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.TOP, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.RIGHT, True)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.TOP, m_top)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.RIGHT, m_right)
        elif pos == "top-left":
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.TOP, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.LEFT, True)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.TOP, m_top)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.LEFT, m_left)
        elif pos == "bottom-right":
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.BOTTOM, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.RIGHT, True)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.BOTTOM, m_bottom)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.RIGHT, m_right)
        elif pos == "bottom-left":
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.BOTTOM, True)
            Gtk4LayerShell.set_anchor(self.window, Gtk4LayerShell.Edge.LEFT, True)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.BOTTOM, m_bottom)
            Gtk4LayerShell.set_margin(self.window, Gtk4LayerShell.Edge.LEFT, m_left)

    def apply_theme(self):
        if not self.window:
            return
        if self.theme_mode == "light":
            self.window.remove_css_class("dark-theme")
            self.window.add_css_class("light-theme")
            if hasattr(self, 'theme_btn'):
                self.theme_btn.set_label("Oscuro")
                self.theme_btn.set_tooltip_text("Cambiar a tema Oscuro")
        else:
            self.window.remove_css_class("light-theme")
            self.window.add_css_class("dark-theme")
            if hasattr(self, 'theme_btn'):
                self.theme_btn.set_label("Claro")
                self.theme_btn.set_tooltip_text("Cambiar a tema Claro")

    def on_toggle_theme(self, widget):
        self.theme_mode = "light" if self.theme_mode == "dark" else "dark"
        self.settings_mgr.settings["theme"] = self.theme_mode
        self.settings_mgr.save_settings()
        self.apply_theme()

    def open_size_popover(self, anchor_button):
        popover = Gtk.Popover()
        popover.set_parent(anchor_button)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_size_request(280, -1)

        title = Gtk.Label(label="Ajustar Tamaño del Widget", xalign=0)
        title.add_css_class("popover-title")
        box.append(title)

        curr_w = self.settings_mgr.settings.get("width", 420)
        curr_h = self.settings_mgr.settings.get("height", 350)

        w_lbl = Gtk.Label(label=f"Ancho: {curr_w} px", xalign=0)
        w_lbl.add_css_class("header-subtitle")
        box.append(w_lbl)

        scale_w = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 300, 800, 10)
        scale_w.set_value(curr_w)

        def on_scale_w_changed(sc):
            val = int(sc.get_value())
            w_lbl.set_text(f"Ancho: {val} px")
            self.apply_widget_size(new_width=val)

        scale_w.connect("value-changed", on_scale_w_changed)
        box.append(scale_w)

        h_lbl = Gtk.Label(label=f"Alto de lista: {curr_h} px", xalign=0)
        h_lbl.add_css_class("header-subtitle")
        box.append(h_lbl)

        scale_h = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 200, 700, 10)
        scale_h.set_value(curr_h)

        def on_scale_h_changed(sc):
            val = int(sc.get_value())
            h_lbl.set_text(f"Alto de lista: {val} px")
            self.apply_widget_size(new_height=val)

        scale_h.connect("value-changed", on_scale_h_changed)
        box.append(scale_h)

        presets_lbl = Gtk.Label(label="Presets de Alto de Lista:", xalign=0)
        presets_lbl.add_css_class("header-subtitle")
        box.append(presets_lbl)

        presets_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        for h_val in [250, 350, 450, 550]:
            btn = Gtk.Button(label=f"{h_val}px")
            btn.add_css_class("quick-date-btn")
            btn.connect("clicked", lambda b, v=h_val: self._set_height_preset(v, scale_h, popover))
            presets_box.append(btn)

        box.append(presets_box)

        popover.set_child(box)
        popover.popup()

    def _set_height_preset(self, val, scale_h, popover):
        scale_h.set_value(val)
        self.apply_widget_size(new_height=val)
        popover.popdown()

    def apply_widget_size(self, new_width=None, new_height=None):
        if new_width is not None:
            self.settings_mgr.settings["width"] = new_width
        if new_height is not None:
            self.settings_mgr.settings["height"] = new_height
        self.settings_mgr.save_settings()

        w = self.settings_mgr.settings.get("width", 420)
        h = self.settings_mgr.settings.get("height", 350)

        self.main_box.set_size_request(w, -1)
        if hasattr(self, 'scrolled') and self.scrolled:
            self.scrolled.set_min_content_height(h)
            self.scrolled.set_max_content_height(h)
            self.scrolled.set_propagate_natural_height(False)
        self.window.set_default_size(w, -1)

        if hasattr(self, 'size_btn'):
            self.size_btn.set_tooltip_text(f"Ajustar tamaño (Actual: {w}x{h}px)")

    def open_task_detail_popover(self, anchor_widget, task):
        popover = Gtk.Popover()
        popover.set_parent(anchor_widget)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_size_request(310, -1)

        head_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        title_lbl = Gtk.Label(label="Detalle de Tarea", xalign=0)
        title_lbl.add_css_class("popover-title")
        head_box.append(title_lbl)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        head_box.append(spacer)

        is_done = task.get("completed", False)
        status_lbl = Gtk.Label(label="Completada" if is_done else "Pendiente", xalign=1)
        status_lbl.add_css_class("header-subtitle")
        head_box.append(status_lbl)

        box.append(head_box)

        text_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        text_container.add_css_class("task-entry")

        text_lbl = Gtk.Label(label=task["text"], xalign=0)
        text_lbl.set_wrap(True)
        text_lbl.set_wrap_mode(2)
        text_lbl.set_selectable(True)
        text_lbl.add_css_class("task-text")
        if is_done:
            text_lbl.add_css_class("completed")

        text_container.append(text_lbl)
        box.append(text_container)

        meta_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        meta_box.add_css_class("task-row")

        cat_val = task.get("category", "General")
        cat_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        cat_row.append(Gtk.Label(label="Categoría:", xalign=0))
        cat_badge = Gtk.Label(label=cat_val, xalign=0)
        cat_badge.add_css_class("category-badge")
        cat_badge.add_css_class(get_category_badge_class(cat_val))
        cat_row.append(cat_badge)
        meta_box.append(cat_row)

        prio = task.get("priority", "Normal")
        prio_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        prio_row.append(Gtk.Label(label="Prioridad:", xalign=0))
        prio_lbl = Gtk.Label(label=prio, xalign=0)
        prio_row.append(prio_lbl)
        meta_box.append(prio_row)

        due_date = task.get("due_date")
        due_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        due_row.append(Gtk.Label(label="Fecha Límite:", xalign=0))
        if due_date:
            diff, status_text, status_code = format_due_date_info(due_date)
            due_badge = Gtk.Label(label=status_text, xalign=0)
            due_badge.add_css_class("due-badge")
            due_badge.add_css_class(status_code)
            due_row.append(due_badge)
        else:
            due_row.append(Gtk.Label(label="Sin fecha límite", xalign=0))
        meta_box.append(due_row)

        created_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        created_row.append(Gtk.Label(label="Creada a las:", xalign=0))
        created_row.append(Gtk.Label(label=f"{task.get('created_at', 'desconocido')}", xalign=0))
        meta_box.append(created_row)

        box.append(meta_box)

        act_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

        toggle_btn = Gtk.Button(label="Reabrir" if is_done else "Completar")
        toggle_btn.add_css_class("quick-date-btn")
        toggle_btn.connect("clicked", lambda b: self._action_detail_toggle(task["id"], popover))

        edit_btn = Gtk.Button(label="Editar")
        edit_btn.add_css_class("quick-date-btn")
        edit_btn.connect("clicked", lambda b: self._action_detail_edit(anchor_widget, task, popover))

        cal_btn = Gtk.Button(label="Fecha")
        cal_btn.add_css_class("quick-date-btn")
        cal_btn.connect("clicked", lambda b: self._action_detail_cal(anchor_widget, task, popover))

        act_box.append(toggle_btn)
        act_box.append(edit_btn)
        act_box.append(cal_btn)
        box.append(act_box)

        foot_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

        del_btn = Gtk.Button(label="Eliminar")
        del_btn.add_css_class("action-btn")
        del_btn.add_css_class("delete")
        del_btn.connect("clicked", lambda b: self._action_detail_delete(task["id"], popover))

        foot_spacer = Gtk.Box()
        foot_spacer.set_hexpand(True)

        close_btn = Gtk.Button(label="Cerrar")
        close_btn.add_css_class("icon-btn")
        close_btn.connect("clicked", lambda b: popover.popdown())

        foot_box.append(del_btn)
        foot_box.append(foot_spacer)
        foot_box.append(close_btn)
        box.append(foot_box)

        popover.set_child(box)
        popover.popup()

    def _action_detail_toggle(self, task_id, popover):
        self.on_task_toggled(task_id)
        popover.popdown()

    def _action_detail_edit(self, anchor_widget, task, popover):
        popover.popdown()
        self.open_edit_task_dialog(anchor_widget, task)

    def _action_detail_cal(self, anchor_widget, task, popover):
        popover.popdown()
        self.on_edit_task_due_date(anchor_widget, task)

    def _action_detail_delete(self, task_id, popover):
        self.on_delete_task(task_id)
        popover.popdown()

    def open_calendar_popover(self, anchor_button, initial_date_str, callback):
        popover = Gtk.Popover()
        popover.set_parent(anchor_button)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)

        pop_title = Gtk.Label(label="Seleccionar Fecha Límite", xalign=0)
        pop_title.add_css_class("popover-title")
        box.append(pop_title)

        calendar = Gtk.Calendar()
        if initial_date_str:
            try:
                dt = datetime.strptime(initial_date_str, "%Y-%m-%d")
                gdt = GLib.DateTime.new_local(dt.year, dt.month, dt.day, 0, 0, 0)
                calendar.select_day(gdt)
            except Exception:
                pass

        box.append(calendar)

        preset_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)

        btn_today = Gtk.Button(label="Hoy")
        btn_today.add_css_class("quick-date-btn")
        btn_today.connect("clicked", lambda b: self._select_preset_date(date.today(), callback, popover))

        btn_tomorrow = Gtk.Button(label="Mañana")
        btn_tomorrow.add_css_class("quick-date-btn")
        btn_tomorrow.connect("clicked", lambda b: self._select_preset_date(date.today() + timedelta(days=1), callback, popover))

        btn_week = Gtk.Button(label="+1 Sem")
        btn_week.add_css_class("quick-date-btn")
        btn_week.connect("clicked", lambda b: self._select_preset_date(date.today() + timedelta(days=7), callback, popover))

        preset_box.append(btn_today)
        preset_box.append(btn_tomorrow)
        preset_box.append(btn_week)
        box.append(preset_box)

        bottom_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

        clear_date_btn = Gtk.Button(label="Quitar fecha")
        clear_date_btn.add_css_class("icon-btn")
        clear_date_btn.set_tooltip_text("Sin fecha límite")
        clear_date_btn.connect("clicked", lambda b: self._select_preset_date(None, callback, popover))

        spacer = Gtk.Box()
        spacer.set_hexpand(True)

        close_btn = Gtk.Button(label="Cerrar")
        close_btn.add_css_class("icon-btn")
        close_btn.connect("clicked", lambda b: popover.popdown())

        bottom_box.append(clear_date_btn)
        bottom_box.append(spacer)
        bottom_box.append(close_btn)
        box.append(bottom_box)

        def on_day_selected(cal):
            gdt = cal.get_date()
            selected_str = f"{gdt.get_year():04d}-{gdt.get_month():02d}-{gdt.get_day_of_month():02d}"
            callback(selected_str)
            popover.popdown()

        calendar.connect("day-selected", on_day_selected)

        popover.set_child(box)
        popover.popup()

    def _select_preset_date(self, target_date, callback, popover):
        if target_date is None:
            callback(None)
        else:
            callback(target_date.isoformat())
        popover.popdown()

    def open_new_category_dialog(self, anchor_widget, on_created_callback):
        popover = Gtk.Popover()
        popover.set_parent(anchor_widget)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_size_request(240, -1)

        title = Gtk.Label(label="Nueva Categoría", xalign=0)
        title.add_css_class("popover-title")
        box.append(title)

        entry = Gtk.Entry()
        entry.set_placeholder_text("Nombre de categoría...")
        entry.add_css_class("task-entry")
        box.append(entry)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

        save_btn = Gtk.Button(label="Guardar")
        save_btn.add_css_class("add-btn")

        def on_save(w):
            val = entry.get_text().strip()
            if val:
                self.task_mgr.add_category(val)
                on_created_callback(val)
            popover.popdown()

        save_btn.connect("clicked", on_save)
        entry.connect("activate", on_save)

        close_btn = Gtk.Button(label="Cancelar")
        close_btn.add_css_class("icon-btn")
        close_btn.connect("clicked", lambda b: popover.popdown())

        btn_box.append(save_btn)
        btn_box.append(close_btn)
        box.append(btn_box)

        popover.set_child(box)
        popover.popup()
        entry.grab_focus()

    def open_manage_categories_dialog(self, anchor_widget):
        popover = Gtk.Popover()
        popover.set_parent(anchor_widget)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.set_size_request(300, -1)

        pop_title = Gtk.Label(label="Gestionar Categorías", xalign=0)
        pop_title.add_css_class("popover-title")
        box.append(pop_title)

        cat_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        def refresh_cat_list():
            while True:
                child = cat_list_box.get_first_child()
                if child is None:
                    break
                cat_list_box.remove(child)

            all_cats = self.task_mgr.get_all_categories()
            for cat in all_cats:
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                row.add_css_class("task-row")

                cat_lbl = Gtk.Label(label=cat, xalign=0)
                cat_lbl.add_css_class("category-badge")
                cat_lbl.add_css_class(get_category_badge_class(cat))
                cat_lbl.set_hexpand(True)
                row.append(cat_lbl)

                if cat.lower() != "general":
                    del_btn = Gtk.Button(label="Eliminar")
                    del_btn.add_css_class("action-btn")
                    del_btn.add_css_class("delete")
                    del_btn.set_tooltip_text(f"Eliminar categoría '{cat}'")
                    del_btn.connect("clicked", lambda b, c=cat: on_delete_cat(c))
                    row.append(del_btn)
                else:
                    def_lbl = Gtk.Label(label="Principal", xalign=1)
                    def_lbl.add_css_class("header-subtitle")
                    row.append(def_lbl)

                cat_list_box.append(row)

        def on_delete_cat(cat_name):
            self.task_mgr.delete_category(cat_name)
            refresh_cat_list()
            self.refresh_category_dropdowns()
            self.refresh_ui()

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_min_content_height(140)
        scrolled.set_max_content_height(260)
        scrolled.set_child(cat_list_box)
        box.append(scrolled)

        add_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        new_cat_entry = Gtk.Entry()
        new_cat_entry.set_placeholder_text("Nueva categoría...")
        new_cat_entry.add_css_class("task-entry")
        new_cat_entry.set_hexpand(True)

        def on_add_new_cat(w):
            val = new_cat_entry.get_text().strip()
            if val:
                self.task_mgr.add_category(val)
                new_cat_entry.set_text("")
                refresh_cat_list()
                self.refresh_category_dropdowns(select_cat=val)

        new_cat_entry.connect("activate", on_add_new_cat)

        add_btn = Gtk.Button(label="Añadir")
        add_btn.add_css_class("add-btn")
        add_btn.connect("clicked", on_add_new_cat)

        add_box.append(new_cat_entry)
        add_box.append(add_btn)
        box.append(add_box)

        foot_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        foot_spacer = Gtk.Box()
        foot_spacer.set_hexpand(True)

        close_btn = Gtk.Button(label="Cerrar")
        close_btn.add_css_class("icon-btn")
        close_btn.connect("clicked", lambda b: popover.popdown())

        foot_box.append(foot_spacer)
        foot_box.append(close_btn)
        box.append(foot_box)

        refresh_cat_list()

        popover.set_child(box)
        popover.popup()

    def build_ui(self):
        self.window = Gtk.ApplicationWindow(application=self)
        self.window.set_resizable(True)

        init_width = self.settings_mgr.settings.get("width", 420)
        init_height = self.settings_mgr.settings.get("height", 350)
        self.window.set_default_size(init_width, -1)
        self.apply_layer_settings()
        self.apply_theme()

        self.main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.main_box.add_css_class("main-container")
        self.main_box.set_size_request(init_width, -1)
        self.main_box.set_hexpand(True)

        header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        header_box.add_css_class("widget-header")
        header_box.set_hexpand(True)

        title_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title_lbl = Gtk.Label(label="TAREAS PENDIENTES", xalign=0)
        title_lbl.add_css_class("header-title")
        self.subtitle_lbl = Gtk.Label(label="Cargando...", xalign=0)
        self.subtitle_lbl.add_css_class("header-subtitle")
        title_vbox.append(title_lbl)
        title_vbox.append(self.subtitle_lbl)

        header_box.append(title_vbox)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        header_box.append(spacer)

        self.size_btn = Gtk.Button(label="Tamaño")
        self.size_btn.add_css_class("icon-btn")
        self.size_btn.set_tooltip_text(f"Ajustar tamaño (Actual: {init_width}x{init_height}px)")
        self.size_btn.connect("clicked", lambda b: self.open_size_popover(b))

        self.theme_btn = Gtk.Button(label="Oscuro" if self.theme_mode == "light" else "Claro")
        self.theme_btn.add_css_class("icon-btn")
        self.theme_btn.set_tooltip_text("Cambiar tema Claro/Oscuro")
        self.theme_btn.connect("clicked", self.on_toggle_theme)

        self.pin_btn = Gtk.Button(label="Fijar" if self.settings_mgr.settings.get("layer") == "top" else "Fondo")
        self.pin_btn.add_css_class("icon-btn")
        self.pin_btn.set_tooltip_text("Cambiar entre Modo Escritorio y Siempre Visible")
        self.pin_btn.connect("clicked", self.on_toggle_pin)

        clear_btn = Gtk.Button(label="Limpiar")
        clear_btn.add_css_class("icon-btn")
        clear_btn.set_tooltip_text("Limpiar tareas completadas")
        clear_btn.connect("clicked", self.on_clear_completed)

        self.collapse_btn = Gtk.Button(label="-")
        self.collapse_btn.add_css_class("icon-btn")
        self.collapse_btn.set_tooltip_text("Plegar / Desplegar")
        self.collapse_btn.connect("clicked", self.on_toggle_collapse)

        close_app_btn = Gtk.Button(label="✕")
        close_app_btn.add_css_class("icon-btn")
        close_app_btn.add_css_class("close-btn")
        close_app_btn.set_tooltip_text("Cerrar widget")
        close_app_btn.connect("clicked", lambda b: self.quit())

        header_box.append(self.size_btn)
        header_box.append(self.theme_btn)
        header_box.append(self.pin_btn)
        header_box.append(clear_btn)
        header_box.append(self.collapse_btn)
        header_box.append(close_app_btn)

        self.main_box.append(header_box)

        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.add_css_class("progress-bar")
        self.progress_bar.set_hexpand(True)
        self.main_box.append(self.progress_bar)

        self.content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.content_box.set_hexpand(True)

        input_row1 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        input_row1.set_hexpand(True)

        self.task_entry = Gtk.Entry()
        self.task_entry.set_placeholder_text("Añadir nueva tarea...")
        self.task_entry.add_css_class("task-entry")
        self.task_entry.set_hexpand(True)
        self.task_entry.connect("activate", self.on_add_task)

        add_btn = Gtk.Button(label="Añadir")
        add_btn.add_css_class("add-btn")
        add_btn.set_tooltip_text("Añadir tarea")
        add_btn.connect("clicked", self.on_add_task)

        input_row1.append(self.task_entry)
        input_row1.append(add_btn)
        self.content_box.append(input_row1)

        input_row2 = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        input_row2.set_hexpand(True)

        self.input_cat_list = self.task_mgr.get_all_categories() + ["+ Nueva...", "⚙ Gestionar..."]
        self.input_cat_model = Gtk.StringList.new(self.input_cat_list)
        self.input_cat_dropdown = Gtk.DropDown.new(self.input_cat_model, None)
        self.input_cat_dropdown.set_selected(0)
        self.input_cat_dropdown.set_tooltip_text("Seleccionar Categoría")

        def on_input_cat_changed(dropdown, pspec):
            sel_idx = dropdown.get_selected()
            total_items = len(self.input_cat_list)
            if sel_idx == total_items - 2:
                def on_new_cat_created(new_cat_name):
                    self.refresh_category_dropdowns(select_cat=new_cat_name)

                self.open_new_category_dialog(dropdown, on_new_cat_created)
            elif sel_idx == total_items - 1:
                self.open_manage_categories_dialog(dropdown)

        self.input_cat_dropdown.connect("notify::selected", on_input_cat_changed)

        self.prio_model = Gtk.StringList.new(["Normal", "Media", "Alta"])
        self.prio_dropdown = Gtk.DropDown.new(self.prio_model, None)
        self.prio_dropdown.set_selected(0)
        self.prio_dropdown.set_tooltip_text("Prioridad")

        self.due_date_btn = Gtk.Button(label="Fecha")
        self.due_date_btn.add_css_class("icon-btn")
        self.due_date_btn.set_tooltip_text("Asignar fecha límite")
        self.due_date_btn.connect("clicked", self.on_click_new_task_due_date)

        input_row2.append(self.input_cat_dropdown)
        input_row2.append(self.prio_dropdown)
        input_row2.append(self.due_date_btn)
        self.content_box.append(input_row2)

        filter_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        filter_box.set_hexpand(True)

        self.btn_filter_all = Gtk.Button(label="Todas")
        self.btn_filter_all.add_css_class("filter-btn")
        self.btn_filter_all.add_css_class("active")
        self.btn_filter_all.connect("clicked", lambda b: self.set_filter("all"))

        self.btn_filter_pending = Gtk.Button(label="Pendientes")
        self.btn_filter_pending.add_css_class("filter-btn")
        self.btn_filter_pending.connect("clicked", lambda b: self.set_filter("pending"))

        self.btn_filter_completed = Gtk.Button(label="Completadas")
        self.btn_filter_completed.add_css_class("filter-btn")
        self.btn_filter_completed.connect("clicked", lambda b: self.set_filter("completed"))

        filter_box.append(self.btn_filter_all)
        filter_box.append(self.btn_filter_pending)
        filter_box.append(self.btn_filter_completed)

        filter_spacer = Gtk.Box()
        filter_spacer.set_hexpand(True)
        filter_box.append(filter_spacer)

        self.cat_filter_list = ["Todas las cat."] + self.task_mgr.get_all_categories()
        self.cat_filter_model = Gtk.StringList.new(self.cat_filter_list)
        self.cat_filter_dropdown = Gtk.DropDown.new(self.cat_filter_model, None)
        self.cat_filter_dropdown.set_selected(0)
        self.cat_filter_dropdown.set_tooltip_text("Filtrar por Categoría")

        def on_cat_filter_changed(dropdown, pspec):
            idx = dropdown.get_selected()
            if idx == 0:
                self.category_filter = "all"
            else:
                cats = self.task_mgr.get_all_categories()
                if idx - 1 < len(cats):
                    self.category_filter = cats[idx - 1]
            self.refresh_ui()

        self.cat_filter_dropdown.connect("notify::selected", on_cat_filter_changed)
        filter_box.append(self.cat_filter_dropdown)

        self.content_box.append(filter_box)

        self.scrolled = Gtk.ScrolledWindow()
        self.scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scrolled.set_min_content_height(init_height)
        self.scrolled.set_max_content_height(init_height)
        self.scrolled.set_propagate_natural_height(False)
        self.scrolled.set_hexpand(True)
        self.scrolled.set_vexpand(True)

        self.list_box = Gtk.ListBox()
        self.list_box.set_selection_mode(Gtk.SelectionMode.NONE)
        self.list_box.set_hexpand(True)
        self.scrolled.set_child(self.list_box)
        self.content_box.append(self.scrolled)

        self.main_box.append(self.content_box)
        self.window.set_child(self.main_box)

        self.refresh_ui()

    def refresh_category_dropdowns(self, select_cat=None):
        all_cats = self.task_mgr.get_all_categories()

        self.input_cat_list = all_cats + ["+ Nueva...", "⚙ Gestionar..."]
        self.input_cat_model = Gtk.StringList.new(self.input_cat_list)
        self.input_cat_dropdown.set_model(self.input_cat_model)

        if select_cat and select_cat in all_cats:
            self.input_cat_dropdown.set_selected(all_cats.index(select_cat))
        else:
            self.input_cat_dropdown.set_selected(0)

        curr_cat_filter = self.category_filter
        self.cat_filter_list = ["Todas las cat."] + all_cats
        self.cat_filter_model = Gtk.StringList.new(self.cat_filter_list)
        self.cat_filter_dropdown.set_model(self.cat_filter_model)

        if curr_cat_filter != "all" and curr_cat_filter in all_cats:
            self.cat_filter_dropdown.set_selected(all_cats.index(curr_cat_filter) + 1)
        else:
            self.category_filter = "all"
            self.cat_filter_dropdown.set_selected(0)

    def on_click_new_task_due_date(self, button):
        def on_date_set(selected_date_str):
            self.current_new_due_date = selected_date_str
            if selected_date_str:
                dt = datetime.strptime(selected_date_str, "%Y-%m-%d")
                self.due_date_btn.set_label(f"{dt.strftime('%d/%m')}")
                self.due_date_btn.set_tooltip_text(f"Fecha límite: {selected_date_str}")
            else:
                self.due_date_btn.set_label("Fecha")
                self.due_date_btn.set_tooltip_text("Asignar fecha límite")

        self.open_calendar_popover(button, self.current_new_due_date, on_date_set)

    def set_filter(self, mode):
        self.filter_mode = mode
        self.btn_filter_all.remove_css_class("active")
        self.btn_filter_pending.remove_css_class("active")
        self.btn_filter_completed.remove_css_class("active")

        if mode == "all":
            self.btn_filter_all.add_css_class("active")
        elif mode == "pending":
            self.btn_filter_pending.add_css_class("active")
        elif mode == "completed":
            self.btn_filter_completed.add_css_class("active")

        self.refresh_ui()

    def refresh_ui(self):
        while True:
            child = self.list_box.get_first_child()
            if child is None:
                break
            self.list_box.remove(child)

        tasks_to_show = []
        for t in self.task_mgr.tasks:
            if self.filter_mode == "pending" and t["completed"]:
                continue
            if self.filter_mode == "completed" and not t["completed"]:
                continue

            t_cat = t.get("category", "General")
            if self.category_filter != "all" and t_cat != self.category_filter:
                continue

            tasks_to_show.append(t)

        tasks_to_show.sort(key=get_task_sort_key)

        for task in tasks_to_show:
            row_widget = self.create_task_row(task)
            self.list_box.append(row_widget)

        total, completed = self.task_mgr.get_stats()
        self.subtitle_lbl.set_text(f"{completed} de {total} completadas")
        if total > 0:
            frac = completed / total
            self.progress_bar.set_fraction(frac)
        else:
            self.progress_bar.set_fraction(0.0)

    def create_task_row(self, task):
        row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row_box.add_css_class("task-row")
        row_box.set_hexpand(True)

        if task["completed"]:
            row_box.add_css_class("completed")

        prio = task.get("priority", "Normal")
        prio_class = "normal"
        if prio == "Alta":
            prio_class = "alta"
        elif prio == "Media":
            prio_class = "media"

        prio_lbl = Gtk.Label(label="•")
        prio_lbl.add_css_class("prio-dot")
        prio_lbl.add_css_class(prio_class)
        row_box.append(prio_lbl)

        chk = Gtk.CheckButton()
        chk.set_active(task["completed"])
        chk.connect("toggled", lambda c, tid=task["id"]: self.on_task_toggled(tid))
        row_box.append(chk)

        label_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        label_box.set_hexpand(True)
        label_box.set_tooltip_text("Haz clic para ver el detalle de la tarea")

        lbl = Gtk.Label(label=task["text"], xalign=0)
        lbl.set_wrap(True)
        lbl.set_wrap_mode(2)
        lbl.add_css_class("task-text")
        lbl.set_hexpand(True)
        if task["completed"]:
            lbl.add_css_class("completed")

        label_box.append(lbl)

        sub_info_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sub_info_box.set_hexpand(True)

        cat_val = task.get("category", "General")
        cat_badge = Gtk.Label(label=cat_val, xalign=0)
        cat_badge.add_css_class("category-badge")
        cat_badge.add_css_class(get_category_badge_class(cat_val))
        sub_info_box.append(cat_badge)

        time_lbl = Gtk.Label(label=task.get("created_at", ""), xalign=0)
        time_lbl.add_css_class("header-subtitle")
        sub_info_box.append(time_lbl)

        due_date = task.get("due_date")
        if due_date:
            diff, status_text, status_code = format_due_date_info(due_date)
            due_badge = Gtk.Label(label=status_text, xalign=0)
            due_badge.add_css_class("due-badge")
            due_badge.add_css_class(status_code)
            sub_info_box.append(due_badge)

        label_box.append(sub_info_box)

        click_gesture = Gtk.GestureClick()
        click_gesture.connect("released", lambda gesture, n_press, x, y, t=task, b=label_box: self.open_task_detail_popover(b, t))
        label_box.add_controller(click_gesture)

        row_box.append(label_box)

        detail_btn = Gtk.Button(label="Ver")
        detail_btn.add_css_class("action-btn")
        detail_btn.add_css_class("detail")
        detail_btn.set_tooltip_text("Ver contenido completo")
        detail_btn.connect("clicked", lambda b, t=task, lb=label_box: self.open_task_detail_popover(lb, t))
        row_box.append(detail_btn)

        cal_btn = Gtk.Button(label="Fecha")
        cal_btn.add_css_class("action-btn")
        cal_btn.add_css_class("cal")
        cal_btn.set_tooltip_text("Modificar fecha límite")
        cal_btn.connect("clicked", lambda b, t=task: self.on_edit_task_due_date(b, t))
        row_box.append(cal_btn)

        edit_btn = Gtk.Button(label="Editar")
        edit_btn.add_css_class("action-btn")
        edit_btn.add_css_class("edit")
        edit_btn.set_tooltip_text("Editar tarea")
        edit_btn.connect("clicked", lambda b, t=task, lb=label_box: self.start_edit_task(t, lb))
        row_box.append(edit_btn)

        del_btn = Gtk.Button(label="Borrar")
        del_btn.add_css_class("action-btn")
        del_btn.add_css_class("delete")
        del_btn.set_tooltip_text("Eliminar tarea")
        del_btn.connect("clicked", lambda b, tid=task["id"]: self.on_delete_task(tid))
        row_box.append(del_btn)

        return row_box

    def open_edit_task_dialog(self, anchor_widget, task):
        popover = Gtk.Popover()
        popover.set_parent(anchor_widget)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_size_request(290, -1)

        pop_title = Gtk.Label(label="Editar Tarea", xalign=0)
        pop_title.add_css_class("popover-title")
        box.append(pop_title)

        entry = Gtk.Entry()
        entry.set_text(task["text"])
        entry.add_css_class("task-entry")
        box.append(entry)

        all_cats = self.task_mgr.get_all_categories()
        cat_model = Gtk.StringList.new(all_cats)
        cat_dropdown = Gtk.DropDown.new(cat_model, None)
        curr_cat = task.get("category", "General")
        if curr_cat in all_cats:
            cat_dropdown.set_selected(all_cats.index(curr_cat))

        cat_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        cat_row.append(Gtk.Label(label="Categoría:", xalign=0))
        cat_row.append(cat_dropdown)
        box.append(cat_row)

        prio_model = Gtk.StringList.new(["Normal", "Media", "Alta"])
        prio_dropdown = Gtk.DropDown.new(prio_model, None)
        curr_prio = task.get("priority", "Normal")
        if curr_prio == "Alta":
            prio_dropdown.set_selected(2)
        elif curr_prio == "Media":
            prio_dropdown.set_selected(1)
        else:
            prio_dropdown.set_selected(0)

        prio_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        prio_row.append(Gtk.Label(label="Prioridad:", xalign=0))
        prio_row.append(prio_dropdown)
        box.append(prio_row)

        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        save_btn = Gtk.Button(label="Guardar")
        save_btn.add_css_class("add-btn")

        def save_and_close(w):
            txt = entry.get_text()
            if txt.strip():
                sel_cat_idx = cat_dropdown.get_selected()
                new_cat = all_cats[sel_cat_idx] if sel_cat_idx < len(all_cats) else "General"

                sel_prio_idx = prio_dropdown.get_selected()
                new_prio = "Normal"
                if sel_prio_idx == 1:
                    new_prio = "Media"
                elif sel_prio_idx == 2:
                    new_prio = "Alta"

                self.task_mgr.update_task_details(
                    task["id"],
                    text=txt,
                    priority=new_prio,
                    category=new_cat
                )
                self.refresh_category_dropdowns()
            popover.popdown()
            self.refresh_ui()

        save_btn.connect("clicked", save_and_close)
        entry.connect("activate", save_and_close)

        close_btn = Gtk.Button(label="Cancelar")
        close_btn.add_css_class("icon-btn")
        close_btn.connect("clicked", lambda b: popover.popdown())

        btn_box.append(save_btn)
        btn_box.append(close_btn)
        box.append(btn_box)

        popover.set_child(box)
        popover.popup()
        entry.grab_focus()

    def on_edit_task_due_date(self, button, task):
        def on_date_updated(new_date_str):
            self.task_mgr.update_task_due_date(task["id"], new_date_str)
            self.refresh_ui()

        self.open_calendar_popover(button, task.get("due_date"), on_date_updated)

    def start_edit_task(self, task, label_box):
        self.open_edit_task_dialog(label_box, task)

    def on_add_task(self, widget):
        text = self.task_entry.get_text()
        if not text.strip():
            return

        sel_cat_idx = self.input_cat_dropdown.get_selected()
        all_cats = self.task_mgr.get_all_categories()
        category = all_cats[sel_cat_idx] if sel_cat_idx < len(all_cats) else "General"

        sel_prio_idx = self.prio_dropdown.get_selected()
        prio = "Normal"
        if sel_prio_idx == 1:
            prio = "Media"
        elif sel_prio_idx == 2:
            prio = "Alta"

        self.task_mgr.add_task(
            text,
            priority=prio,
            due_date=self.current_new_due_date,
            category=category
        )

        self.task_entry.set_text("")
        self.current_new_due_date = None
        self.due_date_btn.set_label("Fecha")
        self.due_date_btn.set_tooltip_text("Asignar fecha límite")

        self.refresh_category_dropdowns()
        self.refresh_ui()

    def on_task_toggled(self, task_id):
        self.task_mgr.toggle_task(task_id)
        self.refresh_ui()

    def on_delete_task(self, task_id):
        self.task_mgr.delete_task(task_id)
        self.refresh_category_dropdowns()
        self.refresh_ui()

    def on_clear_completed(self, widget):
        self.task_mgr.clear_completed()
        self.refresh_category_dropdowns()
        self.refresh_ui()

    def on_toggle_pin(self, widget):
        curr_layer = self.settings_mgr.settings.get("layer", "bottom")
        new_layer = "top" if curr_layer == "bottom" else "bottom"
        self.settings_mgr.settings["layer"] = new_layer
        self.settings_mgr.save_settings()

        if new_layer == "top":
            Gtk4LayerShell.set_layer(self.window, Gtk4LayerShell.Layer.TOP)
            self.pin_btn.set_label("Fijar")
        else:
            Gtk4LayerShell.set_layer(self.window, Gtk4LayerShell.Layer.BOTTOM)
            self.pin_btn.set_label("Fondo")

    def on_toggle_collapse(self, widget):
        self.is_collapsed = not self.is_collapsed
        self.content_box.set_visible(not self.is_collapsed)
        self.progress_bar.set_visible(not self.is_collapsed)
        self.collapse_btn.set_label("+" if self.is_collapsed else "-")


def main():
    check_single_instance_toggle()
    atexit.register(cleanup_pid_file)
    app = TodoWidgetApp()
    app.connect("shutdown", lambda a: cleanup_pid_file())
    return app.run(sys.argv)


if __name__ == "__main__":
    main()
