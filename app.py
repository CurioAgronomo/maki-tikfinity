import json
import math
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import zipfile
import tkinter as tk
from datetime import datetime
from tkinter import ttk

try:
    import websocket
except ImportError:
    websocket = None

URL = "ws://127.0.0.1:21213/"
APP_VERSION = "1.5.1"
# Set this to "owner/repository" after creating the GitHub repository.
GITHUB_REPOSITORY = "CurioAgronomo/maki-tikfinity"
BG = "#08110e"
PANEL = "#101a16"
CARD = "#15231c"
TEXT = "#f5f4e9"
MUTED = "#87968b"
ACCENT = "#d9b85f"
GREEN = "#69d693"
GREEN_DARK = "#173a2a"
EDGE = "#26392d"


class TikfinityDesk:
    def __init__(self, root):
        self.root = root
        self.root.title(f"Maki · TikFinity Studio  ·  v{APP_VERSION}")
        self.root.geometry("1180x790")
        self.root.minsize(900, 640)
        self.root.configure(bg=BG)
        self.messages = queue.Queue()
        self.ws = None
        self.connected = False
        self.events = 0
        self.latest_update = None
        self.update_checking = False
        self.toast_timer = None
        self.active_section = "control"
        self.build()
        self.root.after(120, self.poll)
        self.root.after(33, self.animate_status)
        self.root.after(1800, self.check_updates)
        self.root.after(60 * 60 * 1000, self.schedule_update_check)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def label(self, parent, text, size=11, color=TEXT, weight="normal"):
        return tk.Label(parent, text=text, bg=parent["bg"], fg=color,
                        font=("Segoe UI", size, weight))

    def build(self):
        shell = tk.Frame(self.root, bg=BG)
        shell.pack(fill="both", expand=True)

        # Slim game-style navigation rail
        rail = tk.Frame(shell, bg="#0c1511", width=198, highlightthickness=1, highlightbackground=EDGE)
        rail.pack(side="left", fill="y")
        rail.pack_propagate(False)
        logo = tk.Frame(rail, bg="#0c1511")
        logo.pack(fill="x", padx=19, pady=(23, 25))
        self.brand_mark = tk.Label(logo, text="✦", bg="#203526", fg=ACCENT,
                                   font=("Segoe UI Symbol", 20, "bold"), width=2, height=1)
        self.brand_mark.pack(side="left", padx=(0, 10))
        names = tk.Frame(logo, bg="#0c1511"); names.pack(side="left")
        self.label(names, "MAKI", 12, TEXT, "bold").pack(anchor="w")
        self.label(names, "TIKFINITY", 8, ACCENT, "bold").pack(anchor="w")
        self.label(rail, "STUDIO", 8, MUTED, "bold").pack(anchor="w", padx=21, pady=(0, 10))
        self.nav_buttons = {}
        for key, glyph, text in (("control", "◈", "Centro de control"), ("connection", "◉", "Conexión"), ("widgets", "▦", "Widgets"), ("activity", "▤", "Actividad")):
            item = tk.Button(rail, text=f"{glyph}   {text}", anchor="w", command=lambda section=key: self.show_section(section),
                             bg="#1a2a20" if key == "control" else "#0c1511",
                             fg=TEXT if key == "control" else MUTED,
                             activebackground="#203526", activeforeground=TEXT,
                             relief="flat", bd=0, padx=14, pady=11,
                             font=("Segoe UI", 9, "bold" if key == "control" else "normal"), cursor="hand2")
            item.pack(fill="x", padx=10, pady=2)
            self.nav_buttons[key] = item
        spacer = tk.Frame(rail, bg="#0c1511"); spacer.pack(fill="both", expand=True)
        self.update_button = self.button(rail, "↻  Buscar actualizaciones", self.check_updates, CARD, ACCENT)
        self.update_button.pack(fill="x", padx=10, pady=(0, 12))
        tk.Frame(rail, bg=ACCENT, height=2).pack(fill="x", padx=17)
        self.label(rail, f"BUILD  {APP_VERSION}", 8, MUTED, "bold").pack(anchor="w", padx=20, pady=(10, 20))

        page = tk.Frame(shell, bg=BG)
        page.pack(side="left", fill="both", expand=True, padx=27, pady=(20, 18))
        top = tk.Frame(page, bg=BG); top.pack(fill="x", pady=(0, 17))
        titlebox = tk.Frame(top, bg=BG); titlebox.pack(side="left")
        self.label(titlebox, "CONTROL ROOM  /  LIVE TOOLS", 9, ACCENT, "bold").pack(anchor="w")
        self.page_title = self.label(titlebox, "Tu directo, bajo control.", 22, TEXT, "bold")
        self.page_title.pack(anchor="w", pady=(3, 0))
        self.status = tk.Label(top, text="●  DESCONECTADO", bg="#2b2617", fg=ACCENT,
                               font=("Segoe UI", 9, "bold"), padx=13, pady=9)
        self.status.pack(side="right", pady=5)

        content = tk.Frame(page, bg=BG)
        content.pack(fill="both", expand=True)
        overview = tk.Frame(content, bg=PANEL, padx=22, pady=19,
                            highlightthickness=1, highlightbackground=EDGE)
        self.overview_panel = overview
        overview_top = tk.Frame(overview, bg=PANEL); overview_top.pack(fill="x")
        overview_copy = tk.Frame(overview_top, bg=PANEL); overview_copy.pack(side="left", fill="x", expand=True)
        self.label(overview_copy, "00  /  LIVE COMMAND", 8, ACCENT, "bold").pack(anchor="w")
        self.label(overview_copy, "Centro de control", 20, TEXT, "bold").pack(anchor="w", pady=(5, 2))
        self.label(overview_copy, "Resumen de tu sesión, actividad y herramientas de Maki.", 9, MUTED).pack(anchor="w")
        self.session_badge = tk.Label(overview_top, text="●  SESIÓN LOCAL", bg="#14271f", fg=GREEN,
                                      font=("Segoe UI", 8, "bold"), padx=11, pady=8)
        self.session_badge.pack(side="right", padx=(12, 0))
        overview_actions = tk.Frame(overview, bg=PANEL); overview_actions.pack(fill="x", pady=(15, 0))
        self.button(overview_actions, "◉  Abrir conexión", lambda: self.show_section("connection"), CARD, TEXT).pack(side="left", padx=(0, 7))
        self.button(overview_actions, "▦  Explorar widgets", lambda: self.show_section("widgets"), CARD, ACCENT).pack(side="left")
        overview.pack(fill="x", pady=(0, 12))

        hero = tk.Frame(content, bg=PANEL, padx=22, pady=17,
                        highlightthickness=1, highlightbackground=EDGE)
        self.connection_panel = hero
        hero.pack(fill="x", pady=(0, 12))
        hero_top = tk.Frame(hero, bg=PANEL); hero_top.pack(fill="x")
        copy = tk.Frame(hero_top, bg=PANEL); copy.pack(side="left", fill="x", expand=True)
        self.label(copy, "01  /  LOCAL EVENT GATEWAY", 8, ACCENT, "bold").pack(anchor="w")
        self.label(copy, "Conecta con TikFinity", 19, TEXT, "bold").pack(anchor="w", pady=(4, 2))
        self.label(copy, "Recibe eventos en tiempo real desde TikFinity Desktop.", 9, MUTED).pack(anchor="w")
        controls = tk.Frame(hero_top, bg=PANEL); controls.pack(side="right", padx=(12, 0))
        self.connect_button = self.button(controls, "Conectar", self.connect, ACCENT, "#172014")
        self.connect_button.pack(side="left", padx=4)
        self.button(controls, "Desconectar", self.disconnect, CARD, TEXT).pack(side="left", padx=4)
        endpoint_row = tk.Frame(hero, bg=PANEL); endpoint_row.pack(fill="x", pady=(14, 0))
        self.label(endpoint_row, "GATEWAY", 8, MUTED, "bold").pack(side="left", padx=(0, 10))
        self.endpoint = tk.Label(endpoint_row, text=URL, bg="#0b1410", fg="#c3d4c7",
                                 font=("Consolas", 9), padx=10, pady=7)
        self.endpoint.pack(side="left")
        self.ambient = tk.Canvas(hero, height=4, bg=PANEL, bd=0, highlightthickness=0)
        self.ambient.pack(fill="x", pady=(13, 0))

        row = tk.Frame(content, bg=BG); row.pack(fill="x", pady=(0, 12))
        self.metrics_panel = row
        self.metric(row, "EVENTOS DE SESIÓN", "0", "SEÑALES RECIBIDAS", "events", "◉")
        self.metric(row, "ESTADO DEL GATEWAY", "Desconectado", "ESPERANDO CONEXIÓN", "state", "⌁")
        self.metric(row, "MODO DE PRUEBA", "Disponible", "SIMULACIÓN LOCAL · SIN LIVE", "test", "✧")

        tools = tk.Frame(content, bg=BG); tools.pack(fill="x", pady=(0, 12))
        self.quick_panel = tools
        self.label(tools, "QUICK ACTIONS", 8, MUTED, "bold").pack(side="left", padx=(1, 11))
        self.button(tools, "＋  Lanzar evento de prueba",
                    lambda: self.add_event("chat", {"user": "Maki", "comment": "¡Probando la conexión!"}),
                    CARD, TEXT).pack(side="left", padx=(0, 7))

        widgets = tk.Frame(content, bg=BG)
        self.widgets_panel = widgets
        widget_header = tk.Frame(widgets, bg=BG); widget_header.pack(fill="x", pady=(2, 12))
        widget_titles = tk.Frame(widget_header, bg=BG); widget_titles.pack(side="left")
        self.label(widget_titles, "03  /  OVERLAY WORKSHOP", 8, ACCENT, "bold").pack(anchor="w")
        self.label(widget_titles, "Tus widgets", 19, TEXT, "bold").pack(anchor="w", pady=(3, 0))
        tk.Label(widget_header, text="0 ACTIVOS", bg="#17251b", fg=GREEN,
                 font=("Segoe UI", 8, "bold"), padx=10, pady=7).pack(side="right", pady=(10, 0))
        widget_intro = tk.Frame(widgets, bg=PANEL, padx=20, pady=18,
                                highlightthickness=1, highlightbackground=EDGE)
        widget_intro.pack(fill="x", pady=(0, 12))
        self.label(widget_intro, "✦", 19, ACCENT, "bold").pack(anchor="w")
        self.label(widget_intro, "Tu espacio creativo empieza aquí", 15, TEXT, "bold").pack(anchor="w", pady=(4, 3))
        self.label(widget_intro, "Desde aquí podrás administrar overlays para TikTok LIVE. Primero conecta TikFinity para preparar la base.", 9, MUTED).pack(anchor="w")
        self.button(widget_intro, "◉  Ir a conexión", lambda: self.show_section("connection"), CARD, TEXT).pack(anchor="w", pady=(13, 0))
        catalog = tk.Frame(widgets, bg=BG); catalog.pack(fill="both", expand=True)
        self.widget_cards = []
        for glyph, name, detail in (("✧", "Alertas de LIVE", "Regalos, likes y seguidores"),
                                    ("▤", "Chat en pantalla", "Mensajes recientes del directo"),
                                    ("◈", "Meta de regalos", "Progreso hacia una meta del LIVE")):
            card = tk.Frame(catalog, bg=PANEL, padx=15, pady=14,
                            highlightthickness=1, highlightbackground=EDGE)
            card.pack(side="left", fill="both", expand=True, padx=(0, 9))
            self.label(card, glyph, 16, ACCENT, "bold").pack(anchor="w")
            self.label(card, name, 11, TEXT, "bold").pack(anchor="w", pady=(8, 3))
            self.label(card, detail, 8, MUTED).pack(anchor="w")
            tk.Label(card, text="EN PREPARACIÓN", bg="#242218", fg=ACCENT,
                     font=("Segoe UI", 7, "bold"), padx=8, pady=5).pack(anchor="w", pady=(12, 0))
            self.widget_cards.append(card)

        bottom = tk.Frame(content, bg=PANEL, padx=14, pady=12,
                          highlightthickness=1, highlightbackground=EDGE)
        bottom.pack(fill="both", expand=True)
        self.activity_panel = bottom
        head = tk.Frame(bottom, bg=PANEL); head.pack(fill="x", pady=(0, 10))
        section = tk.Frame(head, bg=PANEL); section.pack(side="left")
        self.label(section, "02  /  EVENT FEED", 8, ACCENT, "bold").pack(anchor="w")
        self.label(section, "Actividad reciente", 14, TEXT, "bold").pack(anchor="w", pady=(2, 0))
        self.label(head, "TIKFINITY  ·  TIEMPO REAL", 8, MUTED, "bold").pack(side="right", pady=(12, 0))
        cols = ("time", "type", "detail")
        style = ttk.Style(); style.theme_use("clam")
        style.configure("Treeview", background="#0d1712", fieldbackground="#0d1712", foreground=TEXT,
                        borderwidth=0, rowheight=31, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background="#1b2a20", foreground=ACCENT,
                        borderwidth=0, font=("Segoe UI", 8, "bold"), padding=(8, 7))
        style.map("Treeview", background=[("selected", "#25432e")], foreground=[("selected", TEXT)])
        table_wrap = tk.Frame(bottom, bg="#0d1712"); table_wrap.pack(fill="both", expand=True)
        self.table = ttk.Treeview(table_wrap, columns=cols, show="headings", height=7)
        self.table.heading("time", text="TIME"); self.table.heading("type", text="EVENT"); self.table.heading("detail", text="PAYLOAD / DETAILS")
        self.table.column("time", width=88, minwidth=76, stretch=False)
        self.table.column("type", width=135, minwidth=95, stretch=False)
        self.table.column("detail", width=520, minwidth=180, stretch=True)
        scroll_y = ttk.Scrollbar(table_wrap, orient="vertical", command=self.table.yview)
        scroll_x = ttk.Scrollbar(bottom, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)
        self.table.pack(side="left", fill="both", expand=True)
        scroll_y.pack(side="right", fill="y")
        scroll_x.pack(fill="x")
        foot = tk.Frame(page, bg=BG); foot.pack(fill="x", pady=(9, 0))
        tk.Label(foot, text="◆", bg=BG, fg=ACCENT, font=("Segoe UI", 8)).pack(side="left", padx=(2, 7))
        self.label(foot, "ENTORNO LOCAL  ·  PREPARADO PARA CREAR", 8, MUTED, "bold").pack(side="left")
        self.toast = tk.Frame(self.root, bg=PANEL, padx=14, pady=11,
                              highlightthickness=1, highlightbackground=ACCENT)
        toast_head = tk.Frame(self.toast, bg=PANEL); toast_head.pack(fill="x")
        self.toast_title = tk.Label(toast_head, text="", bg=PANEL, fg=ACCENT,
                                    font=("Segoe UI", 10, "bold"), anchor="w")
        self.toast_title.pack(side="left", fill="x", expand=True)
        tk.Button(toast_head, text="×", command=self.hide_toast, bg=PANEL, fg=MUTED,
                  activebackground=PANEL, activeforeground=TEXT, relief="flat", bd=0,
                  font=("Segoe UI", 12, "bold"), cursor="hand2").pack(side="right", padx=(10, 0))
        self.toast_message = tk.Label(self.toast, text="", bg=PANEL, fg=TEXT,
                                      font=("Segoe UI", 9), justify="left", anchor="w", wraplength=340)
        self.toast_message.pack(fill="x", pady=(4, 0))
        self.root.bind("<Return>", lambda _e: self.connect())

    def show_section(self, section):
        for widget in (self.overview_panel, self.connection_panel, self.metrics_panel,
                       self.quick_panel, self.widgets_panel, self.activity_panel):
            widget.pack_forget()
        for key, button in self.nav_buttons.items():
            button.config(bg="#1a2a20" if key == section else "#0c1511",
                          fg=TEXT if key == section else MUTED,
                          font=("Segoe UI", 9, "bold" if key == section else "normal"))
        if section == "control":
            self.overview_panel.pack(fill="x", pady=(0, 12))
            self.metrics_panel.pack(fill="x", pady=(0, 12))
            self.activity_panel.pack(fill="both", expand=True)
            self.page_title.config(text="Resumen de tu sesión")
        elif section == "connection":
            self.connection_panel.pack(fill="x", pady=(0, 12))
            self.metrics_panel.pack(fill="x", pady=(0, 12))
            self.quick_panel.pack(fill="x", pady=(0, 12))
            self.page_title.config(text="Conexión con TikFinity")
            self.connect_button.focus_set()
        elif section == "widgets":
            self.widgets_panel.pack(fill="both", expand=True)
            self.page_title.config(text="Widgets para tus directos")
        else:
            self.activity_panel.pack(fill="both", expand=True)
            self.page_title.config(text="Actividad del directo")
            self.table.focus_set()

    def animate_status(self):
        pulse = (1 - math.cos(time.monotonic() * math.tau / 2.8)) / 2
        if self.connected:
            self.status.config(fg=self.blend("#76d99a", "#d0f5d9", pulse))
        else:
            self.status.config(fg=self.blend(ACCENT, "#fff0bc", pulse))
        self.root.title(f"Maki · TikFinity Studio  ·  v{APP_VERSION}")
        self.brand_mark.config(bg=self.blend("#203526", "#2b4630", pulse))
        width = max(self.ambient.winfo_width(), 1)
        self._shine = (time.monotonic() * 92) % (width + 100) - 50
        self.ambient.delete("all")
        self.ambient.create_rectangle(0, 1, width, 4, fill="#20382a", outline="")
        glow = int(10 + pulse * 10)
        colors = ("#23663f", "#368755", "#d8b75a", "#f4dfa0", "#d8b75a", "#368755", "#23663f")
        for i, color in enumerate(colors):
            x = self._shine + i * 7
            self.ambient.create_rectangle(x, 0, x + glow, 5, fill=color, outline="")
        self.root.after(33, self.animate_status)

    @staticmethod
    def blend(start, end, amount):
        a = tuple(int(start[i:i + 2], 16) for i in (1, 3, 5))
        b = tuple(int(end[i:i + 2], 16) for i in (1, 3, 5))
        return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))

    def metric(self, parent, heading, value, caption, kind, icon):
        frame = tk.Frame(parent, bg=PANEL, padx=15, pady=12,
                         highlightthickness=1, highlightbackground=EDGE)
        frame.pack(side="left", fill="both", expand=True, padx=(0, 9))
        head = tk.Frame(frame, bg=PANEL); head.pack(fill="x")
        self.label(head, heading, 8, MUTED, "bold").pack(side="left", anchor="w")
        self.label(head, icon, 12, ACCENT, "bold").pack(side="right")
        val = self.label(frame, value, 18, TEXT, "bold"); val.pack(anchor="w", pady=(7, 1))
        caption_label = self.label(frame, caption, 7, GREEN, "bold")
        caption_label.pack(anchor="w")
        setattr(self, kind + "_value", val)
        setattr(self, kind + "_caption", caption_label)

    def button(self, parent, text, command, bg, fg):
        b = tk.Button(parent, text=text, command=command, bg=bg, fg=fg,
                      activebackground="#e9d38a", activeforeground="#11170f",
                      relief="flat", borderwidth=0, padx=17, pady=10,
                      font=("Segoe UI", 10, "bold"), cursor="hand2")
        hover_bg = "#28412e" if bg == CARD else "#ecd58a"
        hover_fg = TEXT if bg == CARD else "#172014"
        b.bind("<Enter>", lambda _e: b.config(bg=hover_bg))
        b.bind("<Leave>", lambda _e: b.config(bg=bg, relief="flat", padx=17, pady=10))

        def press(_event):
            b.config(bg="#f6e7b2", relief="sunken", padx=18, pady=11)
            b.after(90, lambda: b.winfo_exists() and b.config(bg=hover_bg, relief="flat", padx=17, pady=10))
        b.bind("<ButtonPress-1>", press)
        b.bind("<ButtonRelease-1>", lambda _e: b.after(70, lambda: b.winfo_exists() and b.config(fg=hover_fg)))
        return b

    def check_updates(self, notify=True):
        if self.latest_update:
            from tkinter import messagebox
            if messagebox.askyesno("Actualización disponible", f"Está disponible Maki {self.latest_update['version']}. ¿Descargarla e instalarla ahora?"):
                self.update_button.config(text="Descargando…", state="disabled")
                self.show_notification("Actualizando Maki", "Descargando la nueva versión. Maki se cerrará y volverá a abrir al terminar.", ACCENT, 0)
                self.add_event("actualización", {"message": "Descargando e instalando…"})
                threading.Thread(target=self.install_update, args=(self.latest_update,), daemon=True).start()
            return
        if not GITHUB_REPOSITORY:
            self.show_notification("Actualizador sin configurar", "No se encontró el repositorio de versiones de Maki.", MUTED)
            return
        if self.update_checking:
            return
        self.update_checking = True
        self.update_button.config(text="Comprobando…", state="disabled")
        self.add_event("actualización", {"message": "Buscando una versión nueva…"})
        threading.Thread(target=self.fetch_release, args=(notify,), daemon=True).start()

    def schedule_update_check(self):
        self.latest_update = None
        self.check_updates(notify=False)
        self.root.after(60 * 60 * 1000, self.schedule_update_check)

    def fetch_release(self, notify=True):
        api = f"https://api.github.com/repos/{GITHUB_REPOSITORY}/releases/latest"
        request = urllib.request.Request(api, headers={"Accept": "application/vnd.github+json", "User-Agent": "MakiTikFinity"})
        try:
            with urllib.request.urlopen(request, timeout=12) as response:
                release = json.load(response)
            version = release.get("tag_name", "").lstrip("v")
            def version_key(value):
                try: return tuple(int(part) for part in value.split("."))
                except ValueError: return (0,)
            if not version or version_key(version) <= version_key(APP_VERSION):
                self.messages.put(("up_to_date", notify)); return
            assets = [a for a in release.get("assets", [])
                      if a.get("name", "").lower().startswith("makitikfinity")
                      and a.get("name", "").lower().endswith((".zip", ".exe"))]
            # Prefer the app package; the .exe asset is the setup wizard.
            asset = next((a for a in assets if a.get("name", "").lower().endswith(".zip")), None)
            if asset is None:
                asset = next((a for a in assets if a.get("name", "").lower().endswith(".exe")), None)
            if not asset:
                self.messages.put(("update_info", {"message": f"La versión {version} está publicada, pero no incluye el instalable de Maki.", "notify": notify})); return
            self.messages.put(("update_available", {"version": version, "url": asset["browser_download_url"], "filename": asset["name"], "notify": notify}))
        except Exception as exc:
            self.messages.put(("update_info", {"message": str(exc), "notify": notify}))

    def show_notification(self, title, message, color=ACCENT, duration=5000):
        if self.toast_timer:
            try: self.root.after_cancel(self.toast_timer)
            except tk.TclError: pass
            self.toast_timer = None
        self.toast_title.config(text=title, fg=color)
        self.toast_message.config(text=message)
        self.toast.config(highlightbackground=color)
        self.toast.place(relx=1.0, x=-18, y=18, anchor="ne")
        if duration:
            self.toast_timer = self.root.after(duration, self.hide_toast)

    def hide_toast(self):
        if self.toast_timer:
            try: self.root.after_cancel(self.toast_timer)
            except tk.TclError: pass
            self.toast_timer = None
        self.toast.place_forget()

    def install_update(self, info):
        if not getattr(sys, "frozen", False):
            self.add_event("actualización", {"message": "La actualización se aplica desde la app instalada (.exe)."})
            return
        try:
            app_folder = os.path.dirname(sys.executable)
            filename = os.path.basename(info.get("filename") or f"MakiTikFinity-{info['version']}.exe")
            new_file = os.path.join(app_folder, filename)
            request = urllib.request.Request(info["url"], headers={"User-Agent": "MakiTikFinity"})
            with urllib.request.urlopen(request, timeout=60) as response, open(new_file, "wb") as output:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk: break
                    output.write(chunk)
            if filename.lower().endswith(".zip"):
                install_folder = os.path.join(app_folder, f"MakiTikFinity-{info['version']}")
                os.makedirs(install_folder, exist_ok=True)
                root_path = os.path.realpath(install_folder)
                with zipfile.ZipFile(new_file) as package:
                    for item in package.infolist():
                        output_path = os.path.realpath(os.path.join(install_folder, item.filename))
                        if os.path.commonpath((root_path, output_path)) != root_path:
                            raise ValueError("El paquete de actualización contiene una ruta no válida.")
                    package.extractall(install_folder)
                executable = next((os.path.join(folder, name)
                                   for folder, _dirs, files in os.walk(install_folder)
                                   for name in files if name.lower() == "makitikfinity.exe"), None)
                if not executable:
                    raise FileNotFoundError("El paquete no contiene MakiTikFinity.exe.")
                # For installed copies, replace files in place after this process exits.
                # This keeps the Start menu and desktop shortcuts pointing at the current app.
                install_dir = os.path.dirname(sys.executable)
                installed = os.path.normcase(install_dir).startswith(
                    os.path.normcase(os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")) + os.sep)
                if installed:
                    extracted_dir = os.path.dirname(executable)
                    update_script = os.path.join(tempfile.gettempdir(), f"maki-update-{os.getpid()}.ps1")
                    script = r'''$ErrorActionPreference = 'Stop'
$processId = __PID__
$source = __SOURCE__
$destination = __DEST__
while (Get-Process -Id $processId -ErrorAction SilentlyContinue) { Start-Sleep -Milliseconds 400 }
Copy-Item -Path (Join-Path $source '*') -Destination $destination -Recurse -Force
Start-Process -FilePath (Join-Path $destination 'MakiTikFinity.exe') -WorkingDirectory $destination
Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue
'''.replace("__PID__", str(os.getpid()))
                    script = script.replace("__SOURCE__", "'" + extracted_dir.replace("'", "''") + "'")
                    script = script.replace("__DEST__", "'" + install_dir.replace("'", "''") + "'")
                    with open(update_script, "w", encoding="utf-8") as stream:
                        stream.write(script)
                    subprocess.Popen(["powershell.exe", "-NoProfile", "-WindowStyle", "Hidden",
                                      "-ExecutionPolicy", "Bypass", "-File", update_script],
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                else:
                    subprocess.Popen([executable], cwd=os.path.dirname(executable),
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            else:
                subprocess.Popen([new_file], cwd=app_folder,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.root.destroy()
        except Exception as exc:
            self.messages.put(("update_install_error", str(exc)))

    def connect(self):
        if self.connected: return
        if websocket is None:
            self.add_event("aviso", {"message": "Instala dependencias con instalar.bat y vuelve a abrir la app"})
            return
        self.state_value.config(text="Conectando…")
        self.state_caption.config(text="ABRIENDO CANAL LOCAL", fg=ACCENT)
        threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        try:
            ws = websocket.create_connection(URL, timeout=4)
            self.ws = ws
            self.messages.put(("connected", None))
            ws.settimeout(1)
            while True:
                try:
                    message = ws.recv()
                    if message:
                        try: data = json.loads(message)
                        except json.JSONDecodeError: data = {"message": message}
                        self.messages.put(("event", data))
                except websocket.WebSocketTimeoutException: continue
                except Exception: break
        except Exception as e:
            self.messages.put(("error", str(e)))
        finally:
            self.messages.put(("disconnected", None))

    def disconnect(self):
        if self.ws:
            try: self.ws.close()
            except Exception: pass

    def poll(self):
        while not self.messages.empty():
            kind, data = self.messages.get()
            if kind == "connected":
                self.connected = True
                self.status.config(text="●  CONECTADO", bg="#14271f", fg=GREEN)
                self.state_value.config(text="Conectado")
                self.state_caption.config(text="CANAL LOCAL ACTIVO", fg=GREEN)
                self.add_event("sistema", {"message": "Conexión con TikFinity establecida"})
            elif kind == "event": self.add_event(data.get("event", "evento"), data.get("data", data))
            elif kind == "update_info":
                self.update_checking = False
                self.update_button.config(text="↻  Buscar actualizaciones", state="normal")
                message = data.get("message", "No se pudo comprobar la versión de Maki.")
                if data.get("notify", True):
                    self.show_notification("No se pudo comprobar", message, MUTED)
                self.add_event("actualización", {"message": message})
            elif kind == "update_install_error":
                self.update_button.config(text="⬇  Actualizar", state="normal")
                self.show_notification("No se pudo instalar", data, "#ff9b91", 8000)
                self.add_event("actualización", {"message": f"No se pudo instalar: {data}"})
            elif kind == "up_to_date":
                self.update_checking = False
                self.latest_update = None
                self.update_button.config(text="↻  Buscar actualizaciones", state="normal")
                if data:
                    self.show_notification("Maki está actualizada", f"Ya tienes la versión {APP_VERSION}.", GREEN)
                    self.add_event("actualización", {"message": f"Maki {APP_VERSION} está actualizada."})
            elif kind == "update_available":
                self.update_checking = False
                self.latest_update = data
                self.update_button.config(text="⬇  Actualizar", state="normal")
                if data.get("notify", True):
                    self.show_notification("Actualización disponible", f"Maki {data['version']} está lista. Pulsa Actualizar para instalarla.", GREEN, 8000)
                self.add_event("actualización", {"message": f"Maki {data['version']} está disponible. Pulsa Actualizar para instalarla."})
            elif kind == "error":
                self.state_value.config(text="Sin conexión")
                self.state_caption.config(text="TIKFINITY NO RESPONDE", fg="#ff9b91")
                self.add_event("conexión", {"message": "No se pudo conectar. Comprueba que TikFinity Desktop esté abierto."})
            elif kind == "disconnected":
                self.connected = False
                self.status.config(text="●  DESCONECTADO", bg="#26191f", fg="#ff8c9b")
                if self.state_value.cget("text") in ("Conectado", "Conectando…"):
                    self.state_value.config(text="Desconectado")
                    self.state_caption.config(text="ESPERANDO CONEXIÓN", fg=MUTED)
        self.root.after(120, self.poll)

    def add_event(self, name, data):
        self.events += 1
        self.events_value.config(text=str(self.events))
        detail = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
        self.table.insert("", 0, values=(datetime.now().strftime("%H:%M:%S"), str(name), detail[:180]))
        children = self.table.get_children()
        for item in children[40:]: self.table.delete(item)

    def close(self):
        self.disconnect(); self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    try:
        icon_path = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(__file__)), "maki.ico")
        root.iconbitmap(icon_path)
    except tk.TclError:
        pass
    TikfinityDesk(root)
    root.mainloop()
