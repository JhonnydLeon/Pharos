"""
ui/format_panel.py
==================
Panel de selección de formatos avanzado.

Se muestra después de un análisis exitoso y reemplaza el combobox
simple de calidad. Muestra únicamente las opciones que el video
analizado realmente posee, evita combinaciones incompatibles (ej. webm
solo permite VP9/AV1 + Opus) y construye los flags exactos de yt-dlp.

Principios SOLID:
  S – Solo UI de selección; delega filtrado/compatibilidad/args a FormatSelector.
  O – Fácil añadir nuevas opciones sin romper el panel.
  D – Recibe VideoInfo y Translator por constructor (DI).
"""

from __future__ import annotations

import tkinter as tk
from typing import Callable, Optional

from pharos.constants import COLORS as C
from pharos.format_selector import (
    MODE_AUDIO_ONLY,
    MODE_VIDEO_AUDIO,
    MODE_VIDEO_ONLY,
    FormatSelector,
    SelectionState,
)
from pharos.i18n import Translator
from pharos.models import VideoInfo, _RESOLUTION_LABELS
from pharos.ui.dropdown import DropdownButton
from pharos.ui.segmented_button import SegmentedButton


class FormatPanel(tk.Frame):
    """
    Panel completo de selección de formatos.

    Uso:
        fp = FormatPanel(parent, translator=t, on_args_changed=callback)
        fp.pack(fill="x")
        fp.load(video_info)
        primary, fallback = fp.get_download_plan()
    """

    def __init__(
        self,
        parent,
        translator:      Translator,
        on_args_changed: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, bg=C["bg"], bd=0, highlightthickness=0)
        self._t               = translator
        self._on_args_changed = on_args_changed
        self._info:  Optional[VideoInfo] = None
        self._state = SelectionState()

        # Listas paralelas con valores reales detrás de cada dropdown
        self._fps_values:       list[int]           = []
        self._hdr_values:       list[str]           = ["SDR"]
        self._container_values: list[str]           = ["mp4", "mkv", "webm"]
        self._vcodec_values:    list[str]           = []
        self._acodec_values:    list[str]           = []
        self._aquality_values:  list[Optional[int]] = [None]

        self._build()

    # ══════════════════════════════════════════════════════════════════════════
    # API pública
    # ══════════════════════════════════════════════════════════════════════════
    def show_idle(self) -> None:
        """Estado inicial: panel colapsado (sin análisis)."""
        self._frame_analysis.pack_forget()
        self._frame_controls.pack_forget()
        self._frame_presets.pack_forget()
        self._lbl_status.configure(text="", fg=C["text_dim"])

    def show_analyzing(self) -> None:
        """Muestra 'Analizando…'."""
        self._frame_controls.pack_forget()
        self._frame_presets.pack_forget()
        self._frame_analysis.pack(fill="x", pady=(0, 4))
        self._lbl_status.configure(text=self._t("analyzing"), fg=C["warning"])

    def show_error(self, msg: str) -> None:
        """Muestra error de análisis."""
        self._frame_controls.pack_forget()
        self._frame_presets.pack_forget()
        self._frame_analysis.pack(fill="x", pady=(0, 4))
        self._lbl_status.configure(text=f"❌ {msg}", fg=C["error"])

    def load(self, info: VideoInfo) -> None:
        """Carga un VideoInfo y muestra los controles reales disponibles."""
        self._info = info
        self._state = SelectionState()
        self._frame_analysis.pack(fill="x", pady=(0, 4))
        self._lbl_status.configure(text=self._t("analysis_ready"), fg=C["success"])
        self._populate_controls()
        self._frame_controls.pack(fill="x", pady=(4, 4))
        self._frame_presets.pack(fill="x", pady=(4, 0))

    def get_download_args(self) -> list[str]:
        """Devuelve los flags principales de yt-dlp para la selección actual."""
        primary, _ = self.get_download_plan()
        return primary

    def get_download_plan(self) -> tuple[list[str], list[str]]:
        """Devuelve (flags_exactos, flags_respaldo) para yt-dlp."""
        return FormatSelector.build_download_args(self._info, self._state)

    def refresh_language(self, t: Translator) -> None:
        """Actualiza el idioma de los textos del panel."""
        self._t = t
        self._refresh_labels()

    # ══════════════════════════════════════════════════════════════════════════
    # Construcción de la UI
    # ══════════════════════════════════════════════════════════════════════════
    def _build(self) -> None:
        # ── Fila de estado (análisis / error) ─────────────────────────────────
        self._frame_analysis = tk.Frame(self, bg=C["bg"])
        self._lbl_status = tk.Label(
            self._frame_analysis,
            text="",
            bg=C["bg"], fg=C["text_dim"],
            font=("Segoe UI", 9),
            anchor="w",
        )
        self._lbl_status.pack(side="left")

        # ── Área de controles ─────────────────────────────────────────────────
        self._frame_controls = tk.Frame(self, bg=C["surface"], pady=10, padx=10)

        self._lbl_mode = tk.Label(
            self._frame_controls,
            text=self._t("mode_label"),
            bg=C["surface"], fg=C["text_dim"],
            font=("Segoe UI", 9, "bold"),
        )
        self._lbl_mode.pack(anchor="w", pady=(0, 4))

        self._seg_mode = SegmentedButton(
            self._frame_controls,
            options=[
                self._t("mode_video_audio"),
                self._t("mode_video_only"),
                self._t("mode_audio_only"),
            ],
            on_change=self._on_mode_change,
            font=("Segoe UI", 9),
            padx=14, pady=7,
        )
        self._seg_mode.pack(anchor="w", pady=(0, 10))

        # Grid de controles opcionales
        self._grid = tk.Frame(self._frame_controls, bg=C["surface"])
        self._grid.pack(fill="x")

        # Fila 0: Resolución | FPS
        self._row_res = self._make_row(self._grid, 0, row=0)
        self._lbl_res = self._make_label(self._row_res, "resolution")
        self._dd_res  = DropdownButton(
            self._row_res, values=["—"],
            on_select=self._on_res_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=130,
        )
        self._dd_res.pack(anchor="w", pady=(2, 0))

        self._row_fps = self._make_row(self._grid, 1, row=0)
        self._lbl_fps = self._make_label(self._row_fps, "fps_label")
        self._dd_fps  = DropdownButton(
            self._row_fps, values=["—"],
            on_select=self._on_fps_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=100,
        )
        self._dd_fps.pack(anchor="w", pady=(2, 0))

        # Fila 1: HDR | Contenedor
        self._row_hdr = self._make_row(self._grid, 0, row=1)
        self._lbl_hdr = self._make_label(self._row_hdr, "dynamic_range")
        self._dd_hdr  = DropdownButton(
            self._row_hdr, values=["SDR"],
            on_select=self._on_hdr_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=100,
        )
        self._dd_hdr.pack(anchor="w", pady=(2, 0))

        self._row_container = self._make_row(self._grid, 1, row=1)
        self._lbl_container = self._make_label(self._row_container, "container")
        self._dd_container  = DropdownButton(
            self._row_container, values=["mp4", "mkv", "webm"],
            on_select=self._on_container_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=100,
        )
        self._dd_container.pack(anchor="w", pady=(2, 0))

        # Fila 2: Códec de video | Idioma de audio
        self._row_vcodec = self._make_row(self._grid, 0, row=2)
        self._lbl_vcodec = self._make_label(self._row_vcodec, "video_codec")
        self._dd_vcodec  = DropdownButton(
            self._row_vcodec, values=["H.264"],
            on_select=self._on_vcodec_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=140,
        )
        self._dd_vcodec.pack(anchor="w", pady=(2, 0))

        self._row_lang = self._make_row(self._grid, 1, row=2)
        self._lbl_lang = self._make_label(self._row_lang, "audio_language")
        self._dd_lang  = DropdownButton(
            self._row_lang, values=["—"],
            on_select=self._on_lang_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=180,
        )
        self._dd_lang.pack(anchor="w", pady=(2, 0))

        # Fila 3: Códec audio | Calidad audio
        self._row_acodec = self._make_row(self._grid, 0, row=3)
        self._lbl_acodec = self._make_label(self._row_acodec, "audio_codec")
        self._dd_acodec  = DropdownButton(
            self._row_acodec, values=["AAC", "Opus"],
            on_select=self._on_acodec_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=120,
        )
        self._dd_acodec.pack(anchor="w", pady=(2, 0))

        self._row_aquality = self._make_row(self._grid, 1, row=3)
        self._lbl_aquality = self._make_label(self._row_aquality, "audio_quality")
        self._dd_aquality  = DropdownButton(
            self._row_aquality, values=[self._t("auto_best")],
            on_select=self._on_aquality_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=150,
        )
        self._dd_aquality.pack(anchor="w", pady=(2, 0))

        # Fila 4: DRC checkbox | Formato de audio (audio-only)
        self._row_drc = self._make_row(self._grid, 0, row=4)
        self._lbl_drc = self._make_label(self._row_drc, "drc_audio")
        self._drc_var = tk.BooleanVar(value=False)
        self._chk_drc = tk.Checkbutton(
            self._row_drc,
            variable=self._drc_var,
            text=self._t("drc_tooltip_short"),
            bg=C["surface"], fg=C["text_dim"],
            activebackground=C["surface"], activeforeground=C["text"],
            selectcolor=C["surface2"],
            font=("Segoe UI", 9),
            bd=0, highlightthickness=0,
            command=self._on_drc_changed,
        )
        self._chk_drc.pack(anchor="w", pady=(2, 0))

        self._row_afmt = self._make_row(self._grid, 1, row=4)
        self._lbl_afmt = self._make_label(self._row_afmt, "audio_format")
        self._dd_afmt  = DropdownButton(
            self._row_afmt, values=["mp3", "m4a", "opus", "flac", "wav"],
            on_select=self._on_afmt_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=100,
        )
        self._dd_afmt.pack(anchor="w", pady=(2, 0))

        # Fila 5: Calidad MP3 (solo cuando audio_format == mp3)
        self._row_mp3q = self._make_row(self._grid, 0, row=5)
        self._lbl_mp3q = self._make_label(self._row_mp3q, "mp3_quality")
        self._dd_mp3q  = DropdownButton(
            self._row_mp3q, values=["128 kbps", "192 kbps", "256 kbps", "320 kbps"],
            on_select=self._on_mp3q_changed,
            font=("Segoe UI", 9), padx=12, pady=6, min_width=120,
        )
        self._dd_mp3q.current(1)
        self._dd_mp3q.pack(anchor="w", pady=(2, 0))

        # Nota de compatibilidad contenedor ↔ códec
        self._lbl_compat_note = tk.Label(
            self._frame_controls,
            text="",
            bg=C["surface"], fg=C["text_dim"],
            font=("Segoe UI", 8),
            anchor="w",
        )
        self._lbl_compat_note.pack(anchor="w", pady=(2, 0))

        # ── Presets ───────────────────────────────────────────────────────────
        self._frame_presets = tk.Frame(self, bg=C["bg"])
        self._lbl_presets = tk.Label(
            self._frame_presets,
            text=self._t("presets_label"),
            bg=C["bg"], fg=C["text_dim"],
            font=("Segoe UI", 9, "bold"),
        )
        self._lbl_presets.pack(anchor="w", pady=(0, 4))

        preset_row = tk.Frame(self._frame_presets, bg=C["bg"])
        preset_row.pack(anchor="w")

        self._btn_preset_best   = self._make_preset_btn(preset_row, "preset_best",   lambda: self._apply_preset("best"))
        self._btn_preset_light  = self._make_preset_btn(preset_row, "preset_light",  lambda: self._apply_preset("light"))
        self._btn_preset_compat = self._make_preset_btn(preset_row, "preset_compat", lambda: self._apply_preset("compat"))
        self._btn_preset_es     = self._make_preset_btn(preset_row, "preset_es",     lambda: self._apply_preset("es"))

        for btn in (self._btn_preset_best, self._btn_preset_light,
                    self._btn_preset_compat, self._btn_preset_es):
            btn.pack(side="left", padx=(0, 6))

    @staticmethod
    def _make_row(grid: tk.Frame, col: int, row: int = 0) -> tk.Frame:
        f = tk.Frame(grid, bg=C["surface"])
        f.grid(row=row, column=col, sticky="nw", padx=(0, 20), pady=(0, 10))
        return f

    def _make_label(self, parent: tk.Frame, key: str) -> tk.Label:
        lbl = tk.Label(
            parent,
            text=self._t(key),
            bg=C["surface"], fg=C["text_dim"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        )
        lbl.pack(anchor="w")
        return lbl

    def _make_preset_btn(self, parent, key: str, cmd) -> tk.Button:
        return tk.Button(
            parent,
            text=self._t(key),
            bg=C["surface2"], fg=C["text_dim"],
            activebackground=C["surface"], activeforeground=C["text"],
            relief="flat", bd=0, padx=12, pady=7,
            font=("Segoe UI", 9),
            cursor="hand2",
            command=cmd,
        )

    # ══════════════════════════════════════════════════════════════════════════
    # Relleno inicial y cascada de opciones reales
    # ══════════════════════════════════════════════════════════════════════════
    def _populate_controls(self) -> None:
        info = self._info
        if info is None:
            return

        # Si el enlace solo tiene audio (sin pistas de video), pasar a Solo Audio
        if not info.resolutions and info.audio_formats:
            self._state.mode = MODE_AUDIO_ONLY
        else:
            self._state.mode = MODE_VIDEO_AUDIO
        self._seg_mode.set_index(self._state.mode)

        # Resoluciones reales
        res_labels = [_RESOLUTION_LABELS.get(h, f"{h}p") for h in info.resolutions]
        if res_labels:
            self._dd_res["values"] = res_labels
            self._dd_res.current(0)
            self._state.resolution = info.resolutions[0]
        else:
            self._dd_res["values"] = ["—"]
            self._dd_res.current(0)
            self._state.resolution = None

        # Idiomas reales
        if info.languages:
            lang_labels = [info.language_info[c].display for c in info.languages]
            self._dd_lang["values"] = lang_labels
            self._dd_lang.current(0)
            self._state.audio_lang = info.languages[0]
        else:
            self._dd_lang["values"] = ["—"]
            self._dd_lang.current(0)
            self._state.audio_lang = None

        # Cascada completa
        self._sync_video_chain()
        self._sync_audio_chain()

        # Preset español: solo activo si hay español doblado (o distinto al original)
        if info.has_spanish_dubbed:
            self._btn_preset_es.configure(state="normal", fg=C["text_dim"])
        else:
            self._btn_preset_es.configure(state="disabled", fg=C["border"])

        self._refresh_visibility()
        self._refresh_compat_note()

    def _sync_video_chain(self) -> None:
        self._refresh_fps()
        self._refresh_hdr()
        self._refresh_containers()
        self._refresh_vcodecs()

    def _sync_audio_chain(self) -> None:
        self._refresh_drc()
        self._refresh_acodecs()
        self._refresh_aqualities()

    def _refresh_fps(self) -> None:
        if self._info is None:
            return
        self._fps_values = FormatSelector.available_fps(self._info, self._state.resolution)
        if len(self._fps_values) > 1:
            self._dd_fps["values"] = [f"{v} fps" for v in self._fps_values]
            if self._state.fps in self._fps_values:
                self._dd_fps.current(self._fps_values.index(self._state.fps))
            else:
                self._dd_fps.current(0)
                self._state.fps = self._fps_values[0]
        else:
            self._state.fps = self._fps_values[0] if self._fps_values else None

    def _refresh_hdr(self) -> None:
        if self._info is None:
            return
        self._hdr_values = FormatSelector.available_dynamic_ranges(
            self._info, self._state.resolution, self._state.fps
        )
        self._dd_hdr["values"] = self._hdr_values
        if self._state.dynamic_range in self._hdr_values:
            self._dd_hdr.current(self._hdr_values.index(self._state.dynamic_range))
        else:
            self._dd_hdr.current(0)
            self._state.dynamic_range = self._hdr_values[0]

    def _refresh_containers(self) -> None:
        if self._info is None:
            return
        self._container_values = FormatSelector.available_containers(
            self._info,
            self._state.mode,
            self._state.resolution,
            self._state.fps,
            self._state.dynamic_range,
            self._state.audio_lang,
        )
        self._dd_container["values"] = self._container_values
        if self._state.container in self._container_values:
            self._dd_container.current(self._container_values.index(self._state.container))
        else:
            self._dd_container.current(0)
            self._state.container = self._container_values[0]

    def _refresh_vcodecs(self) -> None:
        if self._info is None:
            return
        self._vcodec_values = FormatSelector.available_vcodecs(
            self._info,
            self._state.resolution,
            self._state.fps,
            self._state.dynamic_range,
            self._state.container,
        )
        if self._vcodec_values:
            self._dd_vcodec["values"] = self._vcodec_values
            if self._state.video_codec in self._vcodec_values:
                self._dd_vcodec.current(self._vcodec_values.index(self._state.video_codec))
            else:
                self._dd_vcodec.current(0)
                self._state.video_codec = self._vcodec_values[0]
        else:
            self._dd_vcodec["values"] = ["—"]
            self._dd_vcodec.current(0)
            self._state.video_codec = None

    def _refresh_drc(self) -> None:
        if self._info is None or not self._state.audio_lang:
            self._chk_drc.configure(
                state="disabled", text=self._t("drc_unavailable"), fg=C["text_dim"]
            )
            self._drc_var.set(False)
            self._state.drc = False
            return

        has_drc = FormatSelector.has_drc_for_selection(
            self._info, self._state.audio_lang, self._state.mode, self._state.container
        )
        if has_drc:
            self._chk_drc.configure(
                state="normal", text=self._t("drc_tooltip_short"), fg=C["text"]
            )
            self._drc_var.set(self._state.drc)
        else:
            self._chk_drc.configure(
                state="disabled", text=self._t("drc_unavailable"), fg=C["text_dim"]
            )
            self._drc_var.set(False)
            self._state.drc = False

    def _refresh_acodecs(self) -> None:
        if self._info is None:
            return
        self._acodec_values = FormatSelector.available_acodecs(
            self._info,
            self._state.audio_lang,
            self._state.mode,
            self._state.container,
            self._state.drc,
        )
        if self._acodec_values:
            self._dd_acodec["values"] = self._acodec_values
            if self._state.audio_codec in self._acodec_values:
                self._dd_acodec.current(self._acodec_values.index(self._state.audio_codec))
            else:
                self._dd_acodec.current(0)
                self._state.audio_codec = self._acodec_values[0]
        else:
            self._dd_acodec["values"] = ["—"]
            self._dd_acodec.current(0)
            self._state.audio_codec = None

    def _refresh_aqualities(self) -> None:
        if self._info is None:
            return
        abrs = FormatSelector.available_aqualities(
            self._info, self._state.audio_lang, self._state.audio_codec, self._state.drc
        )
        self._aquality_values = [None] + abrs
        labels = [self._t("auto_best")] + [f"{b} kbps" for b in abrs]
        self._dd_aquality["values"] = labels
        if self._state.audio_abr in self._aquality_values:
            self._dd_aquality.current(self._aquality_values.index(self._state.audio_abr))
        else:
            self._dd_aquality.current(0)
            self._state.audio_abr = None

    def _refresh_visibility(self) -> None:
        """Muestra u oculta controles según el modo y lo que el video realmente tiene."""
        has_video = bool(self._info and self._info.resolutions)
        has_sep_audio = bool(self._info and self._info.audio_formats)

        is_video = has_video and self._state.mode in (MODE_VIDEO_AUDIO, MODE_VIDEO_ONLY)
        is_audio = (
            self._state.mode == MODE_AUDIO_ONLY
            or (self._state.mode == MODE_VIDEO_AUDIO and has_sep_audio)
        )
        is_only_audio = self._state.mode == MODE_AUDIO_ONLY
        has_hdr = len(self._hdr_values) > 1
        has_multi_fps = len(self._fps_values) > 1

        self._show_row(self._row_res,       is_video)
        self._show_row(self._row_fps,       is_video and has_multi_fps)
        self._show_row(self._row_hdr,       is_video and has_hdr)
        self._show_row(self._row_vcodec,    is_video)
        self._show_row(self._row_container, is_video)

        self._show_row(self._row_lang,      is_audio)
        self._show_row(self._row_acodec,    is_audio)
        self._show_row(self._row_aquality,  is_audio)
        self._show_row(self._row_drc,       is_audio)

        self._show_row(self._row_afmt,      is_only_audio)
        self._show_row(self._row_mp3q,      is_only_audio and self._state.audio_format == "mp3")

    def _refresh_compat_note(self) -> None:
        if self._state.mode == MODE_AUDIO_ONLY:
            self._lbl_compat_note.configure(text="", fg=C["text_dim"])
            return
        if self._state.container == "webm":
            self._lbl_compat_note.configure(text=self._t("note_webm"), fg=C["text_dim"])
        elif self._state.container == "mkv":
            self._lbl_compat_note.configure(text=self._t("note_mkv"), fg=C["text_dim"])
        elif (
            self._state.container == "mp4"
            and self._state.mode == MODE_VIDEO_AUDIO
            and self._state.audio_codec == "Opus"
        ):
            self._lbl_compat_note.configure(text=self._t("note_mp4_opus"), fg=C["warning"])
        else:
            self._lbl_compat_note.configure(text="", fg=C["text_dim"])

    @staticmethod
    def _show_row(row: tk.Frame, visible: bool) -> None:
        if visible:
            row.grid()
        else:
            row.grid_remove()

    # ══════════════════════════════════════════════════════════════════════════
    # Callbacks de controles
    # ══════════════════════════════════════════════════════════════════════════
    def _on_mode_change(self, idx: int) -> None:
        self._state.mode = idx
        self._refresh_containers()
        self._refresh_vcodecs()
        self._sync_audio_chain()
        self._refresh_visibility()
        self._refresh_compat_note()
        self._notify()

    def _on_res_changed(self, idx: int) -> None:
        if self._info and self._info.resolutions and idx < len(self._info.resolutions):
            self._state.resolution = self._info.resolutions[idx]
        self._sync_video_chain()
        self._sync_audio_chain()
        self._refresh_visibility()
        self._refresh_compat_note()
        self._notify()

    def _on_fps_changed(self, idx: int) -> None:
        if idx < len(self._fps_values):
            self._state.fps = self._fps_values[idx]
        self._refresh_hdr()
        self._refresh_containers()
        self._refresh_vcodecs()
        self._refresh_visibility()
        self._refresh_compat_note()
        self._notify()

    def _on_hdr_changed(self, idx: int) -> None:
        if idx < len(self._hdr_values):
            self._state.dynamic_range = self._hdr_values[idx]
        self._refresh_containers()
        self._refresh_vcodecs()
        self._refresh_compat_note()
        self._notify()

    def _on_container_changed(self, idx: int) -> None:
        if idx < len(self._container_values):
            self._state.container = self._container_values[idx]
        self._refresh_vcodecs()
        self._sync_audio_chain()
        self._refresh_compat_note()
        self._notify()

    def _on_vcodec_changed(self, idx: int) -> None:
        if idx < len(self._vcodec_values):
            self._state.video_codec = self._vcodec_values[idx]
        self._refresh_compat_note()
        self._notify()

    def _on_lang_changed(self, idx: int) -> None:
        if self._info and self._info.languages and idx < len(self._info.languages):
            self._state.audio_lang = self._info.languages[idx]
        self._refresh_containers()
        self._refresh_vcodecs()
        self._sync_audio_chain()
        self._refresh_compat_note()
        self._notify()

    def _on_acodec_changed(self, idx: int) -> None:
        if idx < len(self._acodec_values):
            self._state.audio_codec = self._acodec_values[idx]
        self._refresh_aqualities()
        self._refresh_compat_note()
        self._notify()

    def _on_aquality_changed(self, idx: int) -> None:
        if idx < len(self._aquality_values):
            self._state.audio_abr = self._aquality_values[idx]
        self._notify()

    def _on_drc_changed(self) -> None:
        self._state.drc = self._drc_var.get()
        self._refresh_acodecs()
        self._refresh_aqualities()
        self._refresh_compat_note()
        self._notify()

    def _on_afmt_changed(self, idx: int) -> None:
        vals = self._dd_afmt._values
        if vals and idx < len(vals):
            self._state.audio_format = vals[idx]
            self._refresh_visibility()
        self._notify()

    def _on_mp3q_changed(self, idx: int) -> None:
        kbps_map = {0: "128", 1: "192", 2: "256", 3: "320"}
        self._state.mp3_quality = kbps_map.get(idx, "192")
        self._notify()

    def _notify(self) -> None:
        if self._on_args_changed:
            self._on_args_changed()

    # ══════════════════════════════════════════════════════════════════════════
    # Presets
    # ══════════════════════════════════════════════════════════════════════════
    def _apply_preset(self, preset: str) -> None:
        if self._info is None:
            return
        if preset == "es" and not self._info.has_spanish_dubbed:
            return

        target = FormatSelector.compute_preset(self._info, preset, self._state)
        self._state = target
        self._seg_mode.set_index(target.mode)

        if target.resolution and target.resolution in self._info.resolutions:
            self._dd_res.current(self._info.resolutions.index(target.resolution))
        if target.audio_lang and target.audio_lang in self._info.languages:
            self._dd_lang.current(self._info.languages.index(target.audio_lang))

        self._sync_video_chain()
        self._sync_audio_chain()
        self._refresh_visibility()
        self._refresh_compat_note()
        self._notify()

    # ══════════════════════════════════════════════════════════════════════════
    # Actualización de idioma de la UI
    # ══════════════════════════════════════════════════════════════════════════
    def _refresh_labels(self) -> None:
        """Re-aplica todas las etiquetas traducibles."""
        self._lbl_mode.configure(text=self._t("mode_label"))
        self._seg_mode.set_options(
            [
                self._t("mode_video_audio"),
                self._t("mode_video_only"),
                self._t("mode_audio_only"),
            ],
            active=self._state.mode,
        )
        for lbl, key in [
            (self._lbl_res,       "resolution"),
            (self._lbl_fps,       "fps_label"),
            (self._lbl_hdr,       "dynamic_range"),
            (self._lbl_vcodec,    "video_codec"),
            (self._lbl_container, "container"),
            (self._lbl_lang,      "audio_language"),
            (self._lbl_acodec,    "audio_codec"),
            (self._lbl_aquality,  "audio_quality"),
            (self._lbl_drc,       "drc_audio"),
            (self._lbl_afmt,      "audio_format"),
            (self._lbl_mp3q,      "mp3_quality"),
        ]:
            lbl.configure(text=self._t(key))

        self._lbl_presets.configure(text=self._t("presets_label"))
        for btn, key in [
            (self._btn_preset_best,   "preset_best"),
            (self._btn_preset_light,  "preset_light"),
            (self._btn_preset_compat, "preset_compat"),
            (self._btn_preset_es,     "preset_es"),
        ]:
            btn.configure(text=self._t(key))

        # Refrescar textos dependientes de estado
        if self._info is not None:
            self._refresh_drc()
            self._refresh_aqualities()
            self._refresh_compat_note()
        else:
            self._chk_drc.configure(text=self._t("drc_tooltip_short"))
