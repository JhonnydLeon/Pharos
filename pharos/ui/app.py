"""
ui/app.py
=========
Ventana principal de Pharos. Orquesta todos los módulos.

Cambios v1.2 (Fase 1):
  - Panel de análisis de video con yt-dlp -J
  - Selector de modo: Video+Audio / Solo Video / Solo Audio
  - Comboboxes dinámicos: resolución, FPS, HDR, códec, contenedor,
    idioma (con detección de doblaje IA), códec audio, calidad audio, DRC
  - Presets de un clic: Mejor calidad, Más ligero, Más compatible, Español IA
  - Botón "Analizar" junto a la URL
  - Miniatura cargada automáticamente tras el análisis
  - Selector de idioma (combobox) visible en la barra superior
  - 5 idiomas: es, en, pt, fr, de
"""

import os
import subprocess
import threading
import tkinter as tk
import urllib.request
import webbrowser
from tkinter import filedialog, ttk
from typing import Optional

from pharos.analyzer import VideoAnalyzer
from pharos.constants import COLORS as C, QUALITY_FLAGS, VERSION
from pharos.downloader import Downloader
from pharos.i18n import LANGUAGE_DISPLAY, LANGUAGE_NAMES, Translator
from pharos.models import VideoInfo
from pharos.settings import SettingsManager
from pharos.updater import Updater
from pharos.ui.dialog import ask_yes_no, show_info, show_warning
from pharos.ui.dropdown import DropdownButton
from pharos.ui.format_panel import FormatPanel
from pharos.ui.log_window import LogWindow
from pharos.ui.settings_window import SettingsWindow
from pharos.ui.styles import ThemeManager

# Rutas comunes de VLC en Windows
_VLC_PATHS = [
    r"C:\Program Files\VideoLAN\VLC\vlc.exe",
    r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
]


def _find_vlc() -> Optional[str]:
    """Devuelve la ruta a VLC si está instalado, o None."""
    for path in _VLC_PATHS:
        if os.path.exists(path):
            return path
    return None


def _base_dir() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class App:
    """
    Ventana principal de Pharos.
    Recibe todas las dependencias por constructor (Dependency Injection).
    """

    def __init__(
        self,
        root: tk.Tk,
        settings: SettingsManager,
        translator: Translator,
    ) -> None:
        self._root       = root
        self._settings   = settings
        self._t          = translator
        self._log_win: Optional[LogWindow] = None
        self._is_fullscreen = False
        self._current_video_info: Optional[VideoInfo] = None

        self._save_dir = tk.StringVar(
            value=os.path.join(os.path.expanduser("~"), "Downloads")
        )
        self._status = tk.StringVar(value=self._t("status_ready"))

        ThemeManager(root).apply()
        self._build_ui()

        self._downloader = Downloader(
            on_line=self._on_download_line,
            on_done=self._on_download_done,
            on_cancelled=self._on_download_cancelled,
        )
        self._analyzer = VideoAnalyzer(
            on_info=self._on_analysis_done,
            on_error=self._on_analysis_error,
            on_progress=self._on_analysis_progress,
        )
        self._updater = Updater(
            on_update_found=self._on_update_found,
            on_no_update=self._on_no_update,
            on_error=self._on_update_error,
        )

        if self._settings.get("check_updates_on_startup", True):
            self._updater.check(startup=True)

    # ══════════════════════════════════════════════════════════════════════════
    # Construcción de la UI
    # ══════════════════════════════════════════════════════════════════════════
    def _build_ui(self) -> None:
        self._root.title(self._t("title"))
        self._root.geometry("800x600")
        self._root.minsize(640, 500)
        self._root.resizable(True, True)

        self._build_topbar()
        self._build_body()
        self._build_statusbar()

        self._root.bind("<F11>",    lambda _: self.toggle_fullscreen())
        self._root.bind("<Escape>", lambda _: self._exit_fullscreen())

    # ── Barra superior ────────────────────────────────────────────────────────
    def _build_topbar(self) -> None:
        bar = tk.Frame(self._root, bg=C["accent"], height=48)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        # Logo + versión
        tk.Label(
            bar, text="⚡ PHAROS",
            bg=C["accent"], fg="white",
            font=("Segoe UI Black", 14, "bold"),
        ).pack(side="left", padx=16)
        tk.Label(
            bar, text=f"v{VERSION}",
            bg=C["accent"], fg="#ffcccc",
            font=("Segoe UI", 9),
        ).pack(side="left")

        # Controles derecha: Minimizar + Pantalla completa
        ctrl = tk.Frame(bar, bg=C["accent"])
        ctrl.pack(side="right", padx=6)
        self._btn_minimize    = self._make_bar_btn(ctrl, "minimize",   self._root.iconify)
        self._btn_fullscreen  = self._make_bar_btn(ctrl, "fullscreen", self.toggle_fullscreen)
        self._btn_minimize.pack(side="left",   padx=2)
        self._btn_fullscreen.pack(side="left", padx=2)

        # Selector de idioma (centro-derecha)
        lang_frame = tk.Frame(bar, bg=C["accent"])
        lang_frame.pack(side="right", padx=12)

        self._lbl_lang = tk.Label(
            lang_frame, text=self._t("language"),
            bg=C["accent"], fg="#ffcccc",
            font=("Segoe UI", 9),
        )
        self._lbl_lang.pack(side="left", padx=(0, 4))

        display_names = list(LANGUAGE_NAMES.keys())   # ["Español","English",...]
        current_display = LANGUAGE_DISPLAY.get(self._t.language, "Español")

        self._lang_var = tk.StringVar(value=current_display)
        self._cb_lang = ttk.Combobox(
            lang_frame,
            textvariable=self._lang_var,
            values=display_names,
            state="readonly",
            width=10,
            font=("Segoe UI", 9),
        )
        self._cb_lang.pack(side="left")
        self._cb_lang.bind("<<ComboboxSelected>>", self._on_language_changed)

    def _make_bar_btn(self, parent, key: str, cmd) -> tk.Button:
        return tk.Button(
            parent, text=self._t(key),
            bg=C["accent_dark"], fg="white",
            activebackground=C["accent_hover"], activeforeground="white",
            relief="flat", bd=0, padx=10, pady=6,
            font=("Segoe UI", 9),
            command=cmd,
        )

    # ── Cuerpo ────────────────────────────────────────────────────────────────
    def _build_body(self) -> None:
        body = tk.Frame(self._root, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=20, pady=16)
        self._build_link_row(body)
        self._build_format_panel(body)
        self._build_save_row(body)
        self._build_preview_panel(body)
        self._build_progress(body)
        self._build_action_row(body)

    def _build_link_row(self, parent: tk.Frame) -> None:
        self._lbl_link = tk.Label(
            parent, text=self._t("video_link"),
            bg=C["bg"], fg=C["text_dim"],
            font=("Segoe UI", 9, "bold"),
        )
        self._lbl_link.pack(anchor="w")

        frame = tk.Frame(parent, bg=C["border"])
        frame.pack(fill="x", pady=(4, 8))

        self._entry_url = tk.Entry(
            frame,
            bg=C["surface2"], fg=C["text"],
            insertbackground=C["text"],
            relief="flat", bd=8,
            font=("Segoe UI", 11),
        )
        self._entry_url.pack(side="left", fill="x", expand=True)

        # Botón "Analizar" junto al campo URL
        self._btn_analyze = tk.Button(
            frame,
            text=self._t("analyze"),
            bg=C["accent"], fg="white",
            activebackground=C["accent_hover"], activeforeground="white",
            relief="flat", bd=0, padx=14, pady=0,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            command=self._start_analyze,
        )
        self._btn_analyze.pack(side="left", fill="y", padx=(4, 0))

    def _build_format_panel(self, parent: tk.Frame) -> None:
        """Panel de selección de formato avanzado (Fase 1)."""
        self._format_panel = FormatPanel(
            parent,
            translator=self._t,
        )
        self._format_panel.pack(fill="x", pady=(0, 10))
        self._format_panel.show_idle()

    def _build_save_row(self, parent: tk.Frame) -> None:
        """Fila de selección de carpeta de guardado."""
        row = tk.Frame(parent, bg=C["bg"])
        row.pack(fill="x", pady=(0, 10))

        self._lbl_save = tk.Label(
            row, text=self._t("save_in"),
            bg=C["bg"], fg=C["text_dim"],
            font=("Segoe UI", 9, "bold"),
        )
        self._lbl_save.pack(anchor="w")

        row_save = tk.Frame(row, bg=C["bg"])
        row_save.pack(fill="x", pady=(4, 0))
        tk.Entry(
            row_save, textvariable=self._save_dir,
            bg=C["surface2"], fg=C["text"],
            insertbackground=C["text"],
            relief="flat", bd=6,
            font=("Segoe UI", 10),
        ).pack(side="left", fill="x", expand=True)
        self._btn_choose = tk.Button(
            row_save, text=self._t("choose"),
            bg=C["surface2"], fg=C["text_dim"],
            activebackground=C["surface"], activeforeground=C["text"],
            relief="flat", bd=0, padx=10, pady=5,
            font=("Segoe UI", 9),
            command=self._choose_folder,
        )
        self._btn_choose.pack(side="left", padx=(6, 0))

    def _build_preview_panel(self, parent: tk.Frame) -> None:
        frame = tk.Frame(parent, bg=C["surface"])
        frame.pack(fill="x", pady=(0, 14))

        self._canvas = tk.Canvas(
            frame, bg=C["surface"],
            width=300, height=168, highlightthickness=0,
        )
        self._canvas.pack(side="left", padx=12, pady=12)
        self._draw_placeholder()

        info = tk.Frame(frame, bg=C["surface"])
        info.pack(side="left", fill="both", expand=True, pady=12, padx=(0, 12))

        self._lbl_title = tk.Label(
            info, text="—",
            bg=C["surface"], fg=C["text"],
            font=("Segoe UI", 10, "bold"),
            wraplength=340, justify="left", anchor="w",
        )
        self._lbl_title.pack(anchor="w")

        self._lbl_meta = tk.Label(
            info, text="",
            bg=C["surface"], fg=C["text_dim"],
            font=("Segoe UI", 9),
            wraplength=340, justify="left", anchor="w",
        )
        self._lbl_meta.pack(anchor="w", pady=(4, 0))

        # Dos botones de preview: reproductor y navegador
        btn_row = tk.Frame(info, bg=C["surface"])
        btn_row.pack(anchor="w", pady=(10, 0))

        self._btn_play = tk.Button(
            btn_row, text=self._t("open_in_player"),
            bg=C["accent"], fg="white",
            activebackground=C["accent_hover"], activeforeground="white",
            relief="flat", bd=0, padx=12, pady=6,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            command=self._open_in_player,
        )
        self._btn_play.pack(side="left", padx=(0, 6))

        self._btn_browser = tk.Button(
            btn_row, text=self._t("open_in_browser"),
            bg=C["surface2"], fg=C["text_dim"],
            activebackground=C["surface"], activeforeground=C["text"],
            relief="flat", bd=0, padx=12, pady=6,
            font=("Segoe UI", 9),
            command=self._open_in_browser,
        )
        self._btn_browser.pack(side="left")

    def _build_progress(self, parent: tk.Frame) -> None:
        self._progress = ttk.Progressbar(
            parent, orient="horizontal", mode="indeterminate",
        )
        self._progress.pack(fill="x", pady=(0, 10))

    def _build_action_row(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg=C["bg"])
        row.pack(fill="x")

        self._btn_download = tk.Button(
            row, text=self._t("download"),
            bg=C["accent"], fg="white",
            activebackground=C["accent_hover"], activeforeground="white",
            relief="flat", bd=0, padx=22, pady=10,
            font=("Segoe UI", 11, "bold"),
            cursor="hand2",
            command=self._start_download,
        )
        self._btn_download.pack(side="left", padx=(0, 10))

        self._btn_logs     = self._make_sec_btn(row, "logs",          self._open_logs)
        self._btn_updates  = self._make_sec_btn(row, "check_updates", self._manual_update)
        self._btn_cancel   = tk.Button(
            row, text=self._t("cancel"),
            bg=C["accent"], fg="white",
            activebackground=C["accent_hover"], activeforeground="white",
            relief="flat", bd=0, padx=14, pady=10,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            command=self._cancel_download,
        )
        self._btn_settings = self._make_sec_btn(row, "settings",     self._open_settings)
        self._btn_logs.pack(side="left",    padx=(0, 6))
        self._btn_updates.pack(side="left", padx=(0, 6))
        self._btn_settings.pack(side="right")

    def _make_sec_btn(self, parent, key: str, cmd) -> tk.Button:
        return tk.Button(
            parent, text=self._t(key),
            bg=C["surface2"], fg=C["text_dim"],
            activebackground=C["surface"], activeforeground=C["text"],
            relief="flat", bd=0, padx=14, pady=10,
            font=("Segoe UI", 10),
            command=cmd,
        )

    # ── Barra de estado ───────────────────────────────────────────────────────
    def _build_statusbar(self) -> None:
        bar = tk.Frame(self._root, bg=C["surface2"], height=24)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)
        tk.Label(
            bar, textvariable=self._status,
            bg=C["surface2"], fg=C["text_dim"],
            font=("Segoe UI", 8), anchor="w",
        ).pack(side="left", padx=10, fill="y")
        tk.Label(
            bar, text=f"Pharos v{VERSION}",
            bg=C["surface2"], fg=C["text_dim"],
            font=("Segoe UI", 8), anchor="e",
        ).pack(side="right", padx=10, fill="y")

    # ══════════════════════════════════════════════════════════════════════════
    # Acciones del usuario
    # ══════════════════════════════════════════════════════════════════════════
    def _choose_folder(self) -> None:
        path = filedialog.askdirectory(initialdir=self._save_dir.get())
        if path:
            self._save_dir.set(path)

    def _open_logs(self) -> None:
        if self._log_win and self._log_win.winfo_exists():
            self._log_win.lift()
            return
        self._log_win = LogWindow(self._root, self._t)
        self._log_win.write(f"Pharos v{VERSION} – log\n{'─' * 60}\n")

    def _open_settings(self) -> None:
        SettingsWindow(
            parent=self._root,
            settings=self._settings,
            translator=self._t,
        )

    def toggle_fullscreen(self) -> None:
        self._is_fullscreen = not self._is_fullscreen
        self._root.attributes("-fullscreen", self._is_fullscreen)
        label = self._t("minimize") if self._is_fullscreen else self._t("fullscreen")
        self._btn_fullscreen.configure(text=label)

    def _exit_fullscreen(self) -> None:
        if self._is_fullscreen:
            self._is_fullscreen = False
            self._root.attributes("-fullscreen", False)
            self._btn_fullscreen.configure(text=self._t("fullscreen"))

    # ── Selector de idioma (topbar) ───────────────────────────────────────────
    def _on_language_changed(self, _event=None) -> None:
        display = self._lang_var.get()
        lang_code = LANGUAGE_NAMES.get(display, "es")
        self._settings["language"] = lang_code
        self._settings.save()
        self._apply_language(lang_code)

    # ── Vista previa ──────────────────────────────────────────────────────────
    def _get_url(self) -> Optional[str]:
        url = self._entry_url.get().strip()
        if not url:
            show_warning(
                self._root,
                self._t("no_link_title"),
                self._t("no_link"),
                ok_label=self._t("ok"),
            )
        return url or None

    def _open_in_player(self) -> None:
        """
        Intenta abrir el video en VLC (si está instalado).
        VLC acepta URLs de YouTube directamente.
        Si no hay VLC, abre en el navegador.
        """
        url = self._get_url()
        if not url:
            return
        # Cargar metadatos en background también
        self._draw_placeholder()
        self._lbl_title.configure(text=self._t("preview_loading"))
        self._lbl_meta.configure(text="")
        threading.Thread(target=self._fetch_meta, args=(url,), daemon=True).start()

        vlc = _find_vlc()
        if vlc:
            subprocess.Popen([vlc, url])
            self._status.set(self._t("opening_player"))
        else:
            webbrowser.open(url)
            self._status.set(self._t("player_fallback"))

    def _open_in_browser(self) -> None:
        url = self._get_url()
        if not url:
            return
        webbrowser.open(url)
        self._draw_placeholder()
        self._lbl_title.configure(text=self._t("preview_loading"))
        self._lbl_meta.configure(text="")
        threading.Thread(target=self._fetch_meta, args=(url,), daemon=True).start()

    def _fetch_meta(self, url: str) -> None:
        """Obtiene título, canal, duración y miniatura con yt-dlp."""
        base  = _base_dir()
        ytdlp = os.path.join(base, "yt-dlp.exe")
        if not os.path.exists(ytdlp):
            ytdlp = "yt-dlp"
        try:
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            result = subprocess.run(
                [ytdlp, "--print",
                 "%(title)s|||%(uploader)s|||%(duration_string)s|||%(thumbnail)s",
                 "--no-playlist", url],
                capture_output=True, text=True, encoding="utf-8",
                errors="replace", timeout=15, creationflags=flags,
            )
            parts = result.stdout.strip().split("\n")[0].split("|||")
            title    = parts[0] if len(parts) > 0 else "—"
            uploader = parts[1] if len(parts) > 1 else ""
            duration = parts[2] if len(parts) > 2 else ""
            thumb    = parts[3] if len(parts) > 3 else ""
            meta = f"📺 {uploader}  •  ⏱ {duration}" if uploader else duration

            self._root.after(0, self._lbl_title.configure, {"text": title[:80]})
            self._root.after(0, self._lbl_meta.configure,  {"text": meta})

            if thumb:
                self._load_thumbnail(thumb)
        except Exception:
            pass

    def _load_thumbnail(self, thumb_url: str) -> None:
        try:
            from PIL import Image, ImageTk
            import io
            req = urllib.request.Request(thumb_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as r:
                img_data = r.read()
            img   = Image.open(io.BytesIO(img_data)).resize((300, 168), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)

            def _show():
                self._canvas.image = photo
                self._canvas.create_image(0, 0, anchor="nw", image=photo)

            self._root.after(0, _show)
        except Exception:
            pass

    def _draw_placeholder(self) -> None:
        self._canvas.delete("all")
        self._canvas.create_rectangle(0, 0, 300, 168, fill=C["surface2"], outline="")
        self._canvas.create_polygon(110, 56, 110, 112, 190, 84, fill=C["border"], outline="")
        self._canvas.create_text(
            150, 140,
            text=self._t("preview_placeholder"),
            fill=C["text_dim"], font=("Segoe UI", 9),
        )

    # ── Análisis de video ─────────────────────────────────────────────────────
    def _start_analyze(self) -> None:
        """Dispara el análisis con yt-dlp -J en background."""
        url = self._entry_url.get().strip()
        if not url:
            show_warning(
                self._root,
                self._t("no_link_title"),
                self._t("no_link"),
                ok_label=self._t("ok"),
            )
            return
        self._open_logs()
        self._btn_analyze.configure(state="disabled", bg=C["accent_dark"])
        self._progress.start(10)
        self._format_panel.show_analyzing()
        self._status.set(self._t("analyzing"))
        self._analyzer.analyze(url)

    def _on_analysis_done(self, info: VideoInfo) -> None:
        """Callback: análisis completado exitosamente."""
        self._current_video_info = info

        def _update():
            self._format_panel.load(info)
            self._btn_analyze.configure(state="normal", bg=C["accent"])
            self._progress.stop()
            self._status.set(self._t("analysis_ready"))
            # Actualizar preview con los datos del análisis
            self._lbl_title.configure(text=info.title[:80])
            meta = f"📺 {info.uploader}  •  ⏱ {info.duration_str}" if info.uploader else info.duration_str
            self._lbl_meta.configure(text=meta)
            # Cargar miniatura en background
            if info.thumbnail:
                threading.Thread(
                    target=self._load_thumbnail,
                    args=(info.thumbnail,),
                    daemon=True,
                ).start()

        self._root.after(0, _update)

    def _on_analysis_error(self, error: str) -> None:
        """Callback: error en el análisis."""
        def _update():
            self._format_panel.show_error(error)
            self._btn_analyze.configure(state="normal", bg=C["accent"])
            self._progress.stop()
            self._status.set(f"❌ {error[:100]}")
        self._root.after(0, _update)

    def _on_analysis_progress(self, msg: str) -> None:
        """Callback: mensajes intermedios del analyzer → al log."""
        if self._log_win and self._log_win.winfo_exists():
            self._root.after(0, self._log_win.write, msg)

    # ── Descarga ──────────────────────────────────────────────────────────────
    def _start_download(self) -> None:
        url = self._entry_url.get().strip()
        if not url:
            show_warning(
                self._root,
                self._t("no_link_title"),
                self._t("no_link"),
                ok_label=self._t("ok"),
            )
            return
        self._open_logs()
        self._btn_download.configure(state="disabled", bg=C["accent_dark"])
        self._btn_cancel.configure(state="normal", text=self._t("cancel"))
        self._btn_cancel.pack(side="left", padx=(0, 6), after=self._btn_updates)
        self._progress.start(12)

        # Obtener args exactos + respaldo desde el FormatPanel
        extra_args, fallback_args = self._format_panel.get_download_plan()

        # Construir el comando directamente con los args del panel
        self._downloader.start_with_args(
            url=url,
            extra_args=extra_args,
            save_dir=self._save_dir.get(),
            fallback_args=fallback_args,
            retry_msg=self._t("retrying_fallback"),
        )

    def _cancel_download(self) -> None:
        self._btn_cancel.configure(state="disabled")
        self._status.set(self._t("cancelling"))
        self._downloader.cancel()

    def _on_download_line(self, text: str) -> None:
        line = text.strip().split("\n")[0]
        if line:
            self._root.after(0, self._status.set, line[:120])
        if self._log_win and self._log_win.winfo_exists():
            self._root.after(0, self._log_win.write, text)

    def _on_download_done(self, success: bool) -> None:
        msg = self._t("done") if success else self._t("error_download")
        self._on_download_line(msg)
        self._root.after(0, self._reset_download_ui)

    def _on_download_cancelled(self) -> None:
        if self._log_win and self._log_win.winfo_exists():
            self._root.after(0, self._log_win.write, self._t("download_cancelled"))
        self._root.after(0, self._reset_download_ui)

    def _reset_download_ui(self) -> None:
        self._btn_cancel.pack_forget()
        self._btn_download.configure(state="normal", bg=C["accent"])
        self._progress.stop()
        self._status.set(self._t("status_ready"))

    # ── Actualizaciones (diálogos modernos) ───────────────────────────────────
    def _manual_update(self) -> None:
        self._status.set(self._t("update_checking"))
        self._updater.check(startup=False)

    def _on_update_found(self, ver: str, url: str) -> None:
        def _ask():
            confirmed = ask_yes_no(
                self._root,
                title=self._t("update_found"),
                message=self._t("update_found_body", ver=ver, cur=VERSION),
                icon="🎉",
                yes_label=self._t("go_to_download"),
                no_label=self._t("cancel"),
            )
            if confirmed:
                webbrowser.open(url)
            self._status.set(self._t("status_ready"))
        self._root.after(0, _ask)

    def _on_no_update(self, ver: str) -> None:
        def _show():
            show_info(
                self._root,
                title=self._t("update_none"),
                message=self._t("update_none_body", ver=ver),
                icon="✅",
                ok_label=self._t("ok"),
            )
            self._status.set(self._t("status_ready"))
        self._root.after(0, _show)

    def _on_update_error(self, error: str) -> None:
        def _show():
            show_warning(
                self._root,
                title=self._t("update_error"),
                message=self._t("update_error_body", err=error),
                ok_label=self._t("ok"),
            )
            self._status.set(self._t("status_ready"))
        self._root.after(0, _show)

    # ── Idioma ────────────────────────────────────────────────────────────────
    def _apply_language(self, lang: str) -> None:
        self._t.set_language(lang)
        self._refresh_labels()

    def _refresh_labels(self) -> None:
        """Re-aplica todos los textos traducibles de la UI."""
        self._root.title(self._t("title"))
        self._lbl_link.configure(text=self._t("video_link"))
        self._lbl_save.configure(text=self._t("save_in"))
        self._btn_choose.configure(text=self._t("choose"))
        self._btn_analyze.configure(text=self._t("analyze"))
        self._btn_play.configure(text=self._t("open_in_player"))
        self._btn_browser.configure(text=self._t("open_in_browser"))
        self._btn_download.configure(text=self._t("download"))
        self._btn_logs.configure(text=self._t("logs"))
        self._btn_updates.configure(text=self._t("check_updates"))
        self._btn_cancel.configure(text=self._t("cancel"))
        self._btn_settings.configure(text=self._t("settings"))
        self._btn_fullscreen.configure(text=self._t("fullscreen"))
        self._btn_minimize.configure(text=self._t("minimize"))
        # FormatPanel
        self._format_panel.refresh_language(self._t)
        # Combobox idioma de la topbar: actualizar label pero no cambiar selección
        from pharos.i18n import LANGUAGE_DISPLAY
        self._lbl_lang.configure(text=self._t("language"))
        self._cb_lang["values"] = list(LANGUAGE_NAMES.keys())
        self._lang_var.set(LANGUAGE_DISPLAY.get(self._t.language, "Español"))
        self._draw_placeholder()
