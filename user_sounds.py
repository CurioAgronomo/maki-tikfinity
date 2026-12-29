"""Local sound rules for TikFinity viewer events."""
import ctypes
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import re
import secrets
import shutil
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import uuid
from urllib.parse import unquote, urlsplit


def username_key(value):
    return str(value or "").strip().lstrip("@").casefold()


def event_username(data):
    if not isinstance(data, dict):
        return ""
    for obj in (data, data.get("user"), data.get("userInfo")):
        if isinstance(obj, dict):
            for key in ("uniqueId", "unique_id", "displayId", "username", "userName"):
                if isinstance(obj.get(key), str) and obj[key].strip():
                    return username_key(obj[key])
    return ""


class SoundLibrary:
    def __init__(self, directory, messages=None):
        self.directory = Path(directory)
        self.messages = messages
        self.config = self.directory / "rules.json"
        self.rules = []
        try:
            data = json.loads(self.config.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self.rules = [r for r in data if isinstance(r, dict) and
                              re.fullmatch(r"[a-f0-9]{32}", str(r.get("id", ""))) and
                              r.get("extension") in (".wav", ".mp3") and
                              username_key(r.get("username")) and r.get("trigger") in ("join", "chat")]
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            # Keep an unreadable configuration intact.
            self.load_error = True
        self.load_error = getattr(self, "load_error", False)
        self.seen = set()
        self.audio_queue = queue.Queue(maxsize=16)
        threading.Thread(target=self._play_loop, daemon=True).start()

    def save(self):
        if self.load_error:
            raise OSError("No se pudo leer la configuración existente. Conserva una copia antes de reemplazarla.")
        self.directory.mkdir(parents=True, exist_ok=True)
        temp = self.config.with_suffix(".tmp")
        temp.write_text(json.dumps(self.rules, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.config)

    def path(self, rule):
        return self.directory / (rule["id"] + rule["extension"])

    def import_audio(self, filename):
        source = Path(filename)
        ext = source.suffix.lower()
        if ext not in (".wav", ".mp3") or not source.is_file():
            raise ValueError("Elige un archivo WAV o MP3 válido.")
        self.directory.mkdir(parents=True, exist_ok=True)
        ident = uuid.uuid4().hex
        shutil.copy2(source, self.directory / (ident + ext))
        return ident, ext

    def reset_session(self):
        self.seen.clear()
        while True:
            try:
                self.audio_queue.get_nowait()
            except queue.Empty:
                break

    def handle_event(self, event, data):
        event = str(event or "").casefold()
        trigger = ("join" if event in ("member", "join", "userjoin", "memberjoin", "viewerjoin")
                   else "chat" if event == "chat" else None)
        user = event_username(data)
        if not trigger or not user:
            return
        for rule in self.rules:
            if (rule.get("enabled", True) and rule["trigger"] == trigger and
                    username_key(rule["username"]) == user and rule["id"] not in self.seen):
                if self.play(rule):
                    self.seen.add(rule["id"])

    def play(self, rule):
        path = self.path(rule)
        if not path.is_file():
            return False
        try:
            self.audio_queue.put_nowait(path)
            return True
        except queue.Full:
            return False

    def _play_loop(self):
        try:
            send = ctypes.windll.winmm.mciSendStringW
            send.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
            send.restype = ctypes.c_uint
        except (AttributeError, OSError):
            return
        while True:
            path = self.audio_queue.get()
            if path is None:
                return
            alias = "maki" + uuid.uuid4().hex
            try:
                device = "mpegvideo" if path.suffix == ".mp3" else "waveaudio"
                result = send(f'open "{path}" type {device} alias {alias}', None, 0, None)
                if result == 0:
                    result = send(f"play {alias} wait", None, 0, None)
                if result and self.messages:
                    self.messages.put(("sound_error", "Windows no pudo reproducir el archivo de audio seleccionado."))
            finally:
                send(f"close {alias}", None, 0, None)


class JoinListener:
    """A loopback-only endpoint for TikFinity's user-joined webhook action."""
    PORT = 21314

    def __init__(self, directory, messages):
        self.directory = Path(directory)
        self.token_file = self.directory / "join-token"
        self.messages = messages
        self.server = None
        self.token = None

    def start(self):
        if self.server:
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        if self.token_file.exists():
            self.token = self.token_file.read_text(encoding="ascii").strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{32}", self.token):
                raise OSError("La clave local de entradas no es válida.")
        else:
            self.token = secrets.token_urlsafe(24)
            self.token_file.write_text(self.token, encoding="ascii")
        token, messages = self.token, self.messages

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                parts = urlsplit(self.path).path.split("/")
                valid = (len(parts) == 4 and parts[1] == "join" and
                         hmac.compare_digest(parts[2], token))
                name = username_key(unquote(parts[3])) if valid else ""
                if not valid or not re.fullmatch(r"[a-z0-9_.]{1,64}", name):
                    self.send_response(404)
                    self.end_headers()
                    return
                messages.put(("sound_join", name))
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"OK")

        self.server = ThreadingHTTPServer(("127.0.0.1", self.PORT), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def url_template(self):
        if not self.server:
            raise RuntimeError("La conexión de entradas está apagada.")
        return f"http://127.0.0.1:{self.PORT}/join/{self.token}/{{username}}"

    def close(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None


class SoundPanel:
    def __init__(self, parent, library, colors, notify, configure_joins):
        self.library = library
        self.notify = notify
        self.bg, self.panel, self.card, self.text, self.muted, self.gold, self.green = colors
        self.frame = tk.Frame(parent, bg=self.bg)
        top = tk.Frame(self.frame, bg=self.panel, padx=18, pady=16)
        top.pack(fill="x", pady=(0, 12))
        tk.Label(top, text="SONIDOS POR USUARIO", bg=self.panel, fg=self.gold,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(top, text="Asigna un audio a cada username de TikTok.", bg=self.panel,
                 fg=self.text, font=("Segoe UI", 13, "bold")).pack(anchor="w", pady=(5, 4))
        tk.Label(top, text="Entrada requiere que TikFinity envíe el evento individual. Si no lo envía, usa Primer mensaje.",
                 bg=self.panel, fg=self.muted, wraplength=600, justify="left",
                 font=("Segoe UI", 9)).pack(anchor="w")
        self.button(top, "Configurar entradas en TikFinity", configure_joins).pack(anchor="w", pady=(9, 0))
        wrap = tk.Frame(self.frame, bg=self.bg)
        wrap.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(wrap, columns=("user", "trigger", "audio", "status"), show="headings")
        for col, title, width in (("user", "Username", 155), ("trigger", "Activación", 130),
                                  ("audio", "Audio", 185), ("status", "Estado", 85)):
            self.tree.heading(col, text=title)
            self.tree.column(col, width=width, minwidth=65)
        scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        actions = tk.Frame(self.frame, bg=self.bg)
        actions.pack(fill="x", pady=(12, 0))
        for text, command in (("Añadir", self.edit), ("Editar", self.edit_selected),
                              ("Probar sonido", self.preview), ("Activar / Pausar", self.toggle),
                              ("Eliminar", self.delete)):
            self.button(actions, text, command).pack(side="left", padx=(0, 6))
        self.refresh()

    def button(self, parent, text, command):
        return tk.Button(parent, text=text, command=command, bg=self.card, fg=self.text,
                         activebackground=self.panel, activeforeground=self.gold, relief="flat",
                         padx=10, pady=8, cursor="hand2", font=("Segoe UI", 9))

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for rule in self.library.rules:
            self.tree.insert("", "end", iid=rule["id"], values=(
                "@" + rule["username"], "Entrada" if rule["trigger"] == "join" else "Primer mensaje",
                rule.get("label", self.library.path(rule).name), "Activo" if rule.get("enabled", True) else "Pausado"))

    def selected(self):
        selection = self.tree.selection()
        return next((r for r in self.library.rules if selection and r["id"] == selection[0]), None)

    def persist(self, previous):
        try:
            self.library.save()
            self.refresh()
            return True
        except OSError as exc:
            self.library.rules = previous
            self.refresh()
            messagebox.showerror("No se pudo guardar", str(exc), parent=self.frame)
            return False

    def edit_selected(self):
        rule = self.selected()
        if rule:
            self.edit(rule)

    def edit(self, rule=None):
        dialog = tk.Toplevel(self.frame)
        dialog.title("Editar sonido" if rule else "Añadir sonido")
        dialog.configure(bg=self.panel)
        dialog.transient(self.frame.winfo_toplevel())
        dialog.resizable(False, False)
        user = tk.StringVar(value=rule["username"] if rule else "")
        trigger = tk.StringVar(value=("Entrada" if not rule or rule["trigger"] == "join" else "Primer mensaje"))
        file = tk.StringVar(value=rule.get("label", "") if rule else "")
        chosen = []

        def label(text):
            tk.Label(dialog, text=text, bg=self.panel, fg=self.text, font=("Segoe UI", 10)).pack(
                anchor="w", padx=18, pady=(10, 3))

        label("Username de TikTok")
        entry = tk.Entry(dialog, textvariable=user, width=38)
        entry.pack(padx=18, fill="x")
        label("Reproducir cuando")
        ttk.Combobox(dialog, textvariable=trigger, values=("Entrada", "Primer mensaje"),
                     state="readonly").pack(padx=18, fill="x")
        label("Archivo WAV o MP3")
        tk.Label(dialog, textvariable=file, bg=self.panel, fg=self.muted, wraplength=310).pack(anchor="w", padx=18)

        def browse():
            path = filedialog.askopenfilename(parent=dialog, filetypes=[("Audio WAV o MP3", "*.wav *.mp3")])
            if path:
                chosen[:] = [path]
                file.set(Path(path).name)

        self.button(dialog, "Elegir archivo", browse).pack(anchor="w", padx=18, pady=5)

        def save():
            name = username_key(user.get())
            if not re.fullmatch(r"[a-z0-9_.]{1,64}", name):
                messagebox.showerror("Username inválido", "Escribe el @username de TikTok.", parent=dialog)
                return
            if any(r["username"] == name and (not rule or r["id"] != rule["id"]) for r in self.library.rules):
                messagebox.showerror("Username existente", "Edita la regla de ese usuario.", parent=dialog)
                return
            if not rule and not chosen:
                messagebox.showerror("Falta audio", "Selecciona un WAV o MP3.", parent=dialog)
                return
            previous = [r.copy() for r in self.library.rules]
            try:
                if chosen:
                    ident, ext = self.library.import_audio(chosen[0])
                else:
                    ident, ext = rule["id"], rule["extension"]
                updated = {"id": ident, "extension": ext, "username": name,
                           "trigger": "join" if trigger.get() == "Entrada" else "chat",
                           "label": file.get(), "enabled": rule.get("enabled", True) if rule else True}
                # Keep the old rule identity when replacing audio.
                if rule:
                    self.library.rules[self.library.rules.index(rule)] = updated
                else:
                    self.library.rules.append(updated)
                if not self.persist(previous):
                    return
            except (OSError, ValueError) as exc:
                messagebox.showerror("No se pudo guardar", str(exc), parent=dialog)
                return
            dialog.destroy()
            self.notify("Sonido guardado", "La regla está disponible en Maki.", self.green)

        row = tk.Frame(dialog, bg=self.panel)
        row.pack(padx=18, pady=16)
        self.button(row, "Guardar", save).pack(side="left", padx=4)
        self.button(row, "Cancelar", dialog.destroy).pack(side="left", padx=4)
        dialog.grab_set()
        entry.focus_set()

    def preview(self):
        rule = self.selected()
        if rule and not self.library.play(rule):
            self.notify("Audio no disponible", "Revisa el archivo de la regla.", self.muted)

    def toggle(self):
        rule = self.selected()
        if rule:
            previous = [r.copy() for r in self.library.rules]
            rule["enabled"] = not rule.get("enabled", True)
            self.persist(previous)

    def delete(self):
        rule = self.selected()
        if rule and messagebox.askyesno("Eliminar sonido", f"¿Eliminar la regla de @{rule['username']}?", parent=self.frame):
            previous = [r.copy() for r in self.library.rules]
            self.library.rules.remove(rule)
            if self.persist(previous):
                self.library.seen.discard(rule["id"])
