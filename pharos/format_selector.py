"""
format_selector.py
==================
Lógica pura de filtrado, compatibilidad y selección de formatos reales
a partir de un VideoInfo analizado por yt-dlp.

Principios SOLID aplicados:
  S – Single Responsibility: solo filtra, valida compatibilidad y construye
      argumentos de yt-dlp. No sabe nada de tkinter ni ejecuta subprocesos.
  O – Open/Closed: las reglas de compatibilidad contenedor ↔ códec viven en
      tablas declarativas fáciles de extender.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from pharos.models import Format, VideoInfo

MODE_VIDEO_AUDIO = 0
MODE_VIDEO_ONLY  = 1
MODE_AUDIO_ONLY  = 2

# Reglas de compatibilidad contenedor ↔ códecs
CONTAINER_VIDEO_CODECS: dict[str, set[str]] = {
    "mp4":  {"H.264", "VP9", "AV1", "H.265"},
    "mkv":  {"H.264", "VP9", "AV1", "H.265"},
    "webm": {"VP9", "AV1"},
}

CONTAINER_AUDIO_CODECS: dict[str, set[str]] = {
    "mp4":  {"AAC", "MP3", "Opus"},
    "mkv":  {"AAC", "Opus", "Vorbis", "MP3"},
    "webm": {"Opus", "Vorbis"},
}

_VCODEC_ORDER = ["H.264", "VP9", "AV1", "H.265"]
_ACODEC_ORDER = ["AAC", "Opus", "Vorbis", "MP3"]


@dataclass
class SelectionState:
    """Representa la selección actual del usuario en el FormatPanel."""

    mode:          int = MODE_VIDEO_AUDIO
    resolution:    Optional[int] = None
    fps:           Optional[int] = None
    dynamic_range: str = "SDR"
    container:     str = "mp4"
    video_codec:   Optional[str] = None
    audio_lang:    Optional[str] = None
    audio_codec:   Optional[str] = None
    audio_abr:     Optional[int] = None   # None = Mejor automática
    drc:           bool = False
    audio_format:  str = "mp3"
    mp3_quality:   str = "192"


class FormatSelector:
    """Motor sin estado para consultar opciones válidas y construir comandos yt-dlp."""

    # ── Fuentes de video/audio ────────────────────────────────────────────────
    @staticmethod
    def _video_candidates(info: VideoInfo, resolution: Optional[int] = None) -> list[Format]:
        pool = [
            f for f in info.video_formats
            if resolution is None or f.height == resolution
        ]
        if pool:
            return pool
        return [
            f for f in info.combined_formats
            if resolution is None or f.height == resolution
        ]

    @staticmethod
    def _audio_candidates(info: VideoInfo, audio_lang: Optional[str]) -> list[Format]:
        if audio_lang and audio_lang in info.language_info:
            return list(info.language_info[audio_lang].formats)
        return list(info.audio_formats)

    # ── Consultas de opciones disponibles para el video analizado ─────────────
    @classmethod
    def available_fps(cls, info: VideoInfo, resolution: Optional[int]) -> list[int]:
        fmts = cls._video_candidates(info, resolution)
        return sorted({f.fps_int for f in fmts if f.fps_int}, reverse=True)

    @classmethod
    def available_dynamic_ranges(
        cls,
        info: VideoInfo,
        resolution: Optional[int],
        fps: Optional[int],
    ) -> list[str]:
        fmts = cls._video_candidates(info, resolution)
        if fps is not None:
            fps_fmts = [f for f in fmts if f.fps_int == fps]
            if fps_fmts:
                fmts = fps_fmts
        hdrs = sorted(
            {f.dynamic_range for f in fmts if f.is_hdr and f.dynamic_range},
            reverse=True,
        )
        has_sdr = any(not f.is_hdr for f in fmts)
        result: list[str] = []
        if has_sdr or not hdrs:
            result.append("SDR")
        result.extend(hdrs)
        return result

    @classmethod
    def available_containers(
        cls,
        info: VideoInfo,
        mode: int,
        resolution: Optional[int],
        fps: Optional[int],
        dynamic_range: str,
        audio_lang: Optional[str] = None,
    ) -> list[str]:
        v_fmts = cls._filter_video_base(info, resolution, fps, dynamic_range)
        a_fmts = cls._audio_candidates(info, audio_lang)
        needs_sep_audio = (mode == MODE_VIDEO_AUDIO) and bool(info.audio_formats)

        valid: list[str] = []
        for cont in ("mp4", "mkv", "webm"):
            allowed_v = CONTAINER_VIDEO_CODECS[cont]
            has_v = any(
                (f.video_codec_label in allowed_v) or not f.video_codec_label
                for f in v_fmts
            )
            if not has_v:
                continue
            if needs_sep_audio:
                allowed_a = CONTAINER_AUDIO_CODECS[cont]
                has_a = any(
                    (f.audio_codec_label in allowed_a) or not f.audio_codec_label
                    for f in a_fmts
                )
                if not has_a:
                    continue
            valid.append(cont)
        return valid or ["mkv"]

    @classmethod
    def available_vcodecs(
        cls,
        info: VideoInfo,
        resolution: Optional[int],
        fps: Optional[int],
        dynamic_range: str,
        container: str,
    ) -> list[str]:
        v_fmts = cls._filter_video_base(info, resolution, fps, dynamic_range)
        allowed = CONTAINER_VIDEO_CODECS.get(container, CONTAINER_VIDEO_CODECS["mkv"])
        present = {
            f.video_codec_label
            for f in v_fmts
            if f.video_codec_label and f.video_codec_label in allowed
        }
        return [c for c in _VCODEC_ORDER if c in present] + sorted(
            c for c in present if c not in _VCODEC_ORDER
        )

    @classmethod
    def has_drc_for_selection(
        cls,
        info: VideoInfo,
        audio_lang: Optional[str],
        mode: int,
        container: str,
    ) -> bool:
        fmts = [f for f in cls._audio_candidates(info, audio_lang) if f.is_drc]
        if not fmts:
            return False
        if mode == MODE_VIDEO_AUDIO:
            allowed = CONTAINER_AUDIO_CODECS.get(container, CONTAINER_AUDIO_CODECS["mkv"])
            return any(f.audio_codec_label in allowed for f in fmts)
        return True

    @classmethod
    def available_acodecs(
        cls,
        info: VideoInfo,
        audio_lang: Optional[str],
        mode: int,
        container: str,
        drc: bool,
    ) -> list[str]:
        fmts = cls._audio_candidates(info, audio_lang)
        drc_fmts = [f for f in fmts if f.is_drc == drc]
        if drc_fmts:
            fmts = drc_fmts

        if mode == MODE_VIDEO_AUDIO:
            allowed = CONTAINER_AUDIO_CODECS.get(container, CONTAINER_AUDIO_CODECS["mkv"])
            compat = [f for f in fmts if f.audio_codec_label in allowed]
            if compat:
                fmts = compat

        present = {f.audio_codec_label for f in fmts if f.audio_codec_label}
        return [c for c in _ACODEC_ORDER if c in present] + sorted(
            c for c in present if c not in _ACODEC_ORDER
        )

    @classmethod
    def available_aqualities(
        cls,
        info: VideoInfo,
        audio_lang: Optional[str],
        audio_codec: Optional[str],
        drc: bool,
    ) -> list[int]:
        fmts = cls._audio_candidates(info, audio_lang)
        drc_fmts = [f for f in fmts if f.is_drc == drc]
        if drc_fmts:
            fmts = drc_fmts
        if audio_codec:
            codec_fmts = [f for f in fmts if f.audio_codec_label == audio_codec]
            if codec_fmts:
                fmts = codec_fmts
        return sorted({f.abr_int for f in fmts if f.abr_int}, reverse=True)

    # ── Selección de Format concreto ──────────────────────────────────────────
    @classmethod
    def select_video_format(cls, info: VideoInfo, state: SelectionState) -> Optional[Format]:
        fmts = cls._filter_video_base(info, state.resolution, state.fps, state.dynamic_range)
        if not fmts:
            fmts = cls._video_candidates(info, state.resolution)
        if not fmts:
            return None

        allowed = CONTAINER_VIDEO_CODECS.get(state.container, CONTAINER_VIDEO_CODECS["mkv"])
        compat = [f for f in fmts if f.video_codec_label in allowed]
        if compat:
            fmts = compat

        if state.video_codec:
            by_codec = [f for f in fmts if f.video_codec_label == state.video_codec]
            if by_codec:
                fmts = by_codec

        return max(
            fmts,
            key=lambda f: (
                1 if f.ext == state.container else 0,
                f.tbr or f.vbr or 0.0,
            ),
        )

    @classmethod
    def select_audio_format(cls, info: VideoInfo, state: SelectionState) -> Optional[Format]:
        fmts = cls._audio_candidates(info, state.audio_lang)
        if not fmts:
            return None

        drc_fmts = [f for f in fmts if f.is_drc == state.drc]
        if drc_fmts:
            fmts = drc_fmts

        if state.mode == MODE_VIDEO_AUDIO:
            allowed = CONTAINER_AUDIO_CODECS.get(state.container, CONTAINER_AUDIO_CODECS["mkv"])
            compat = [f for f in fmts if f.audio_codec_label in allowed]
            if compat:
                fmts = compat

        if state.audio_codec:
            by_codec = [f for f in fmts if f.audio_codec_label == state.audio_codec]
            if by_codec:
                fmts = by_codec

        if state.audio_abr is not None:
            exact = [f for f in fmts if f.abr_int == state.audio_abr]
            if exact:
                return max(exact, key=lambda f: f.abr or f.tbr or 0.0)
            return min(fmts, key=lambda f: abs((f.abr_int or 0) - state.audio_abr))

        return max(fmts, key=lambda f: f.abr or f.tbr or 0.0)

    # ── Construcción de argumentos yt-dlp ─────────────────────────────────────
    @classmethod
    def build_download_args(
        cls,
        info: Optional[VideoInfo],
        state: SelectionState,
    ) -> tuple[list[str], list[str]]:
        """
        Devuelve (args_primarios, args_respaldo) para yt-dlp basados en los
        format_id reales elegidos en FormatPanel.
        """
        if info is None:
            return (["-S", "res:1080,ext:mp4:m4a", "--merge-output-format", "mp4"], [])

        if state.mode == MODE_AUDIO_ONLY:
            audio_fmt = cls.select_audio_format(info, state)
            fallback = ["-x", "--audio-format", state.audio_format]
            if state.audio_format == "mp3":
                fallback += ["--audio-quality", f"{state.mp3_quality or '192'}k"]
            if audio_fmt:
                primary = ["-f", audio_fmt.format_id, *fallback]
            else:
                primary = list(fallback)
            return primary, fallback

        video_fmt = cls.select_video_format(info, state)

        if state.mode == MODE_VIDEO_ONLY:
            res = state.resolution or 1080
            fallback = ["-f", f"bestvideo[height<={res}]"]
            if state.container:
                fallback += ["--remux-video", state.container]
            if video_fmt:
                primary = ["-f", video_fmt.format_id]
                if state.container and video_fmt.ext != state.container:
                    primary += ["--remux-video", state.container]
                return primary, fallback
            return fallback, fallback

        # MODE_VIDEO_AUDIO
        res = state.resolution or 1080
        cont = state.container or "mp4"
        fallback = ["-S", f"res:{res}", "--merge-output-format", cont]

        if video_fmt and video_fmt.is_combined:
            primary = ["-f", video_fmt.format_id]
            if video_fmt.ext != cont:
                primary += ["--remux-video", cont]
            return primary, fallback

        audio_fmt = cls.select_audio_format(info, state)
        if video_fmt and audio_fmt:
            primary = [
                "-f", f"{video_fmt.format_id}+{audio_fmt.format_id}",
                "--merge-output-format", cont,
            ]
            return primary, fallback

        if video_fmt:
            primary = ["-f", f"{video_fmt.format_id}+bestaudio", "--merge-output-format", cont]
            return primary, fallback

        return fallback, fallback

    # ── Presets de un clic ────────────────────────────────────────────────────
    @classmethod
    def compute_preset(cls, info: VideoInfo, preset: str, current: SelectionState) -> SelectionState:
        """Calcula una SelectionState 100% compatible para un preset dado."""
        state = SelectionState(
            mode=MODE_VIDEO_AUDIO,
            audio_lang=current.audio_lang or (info.languages[0] if info.languages else None),
            audio_format=current.audio_format,
            mp3_quality=current.mp3_quality,
        )

        if preset == "best":
            state.resolution = info.resolutions[0] if info.resolutions else None
            fps_list = cls.available_fps(info, state.resolution)
            state.fps = fps_list[0] if fps_list else None
            dr_list = cls.available_dynamic_ranges(info, state.resolution, state.fps)
            # Elegir HDR si está disponible, si no SDR
            hdrs = [d for d in dr_list if d != "SDR"]
            state.dynamic_range = hdrs[0] if hdrs else dr_list[0]
            conts = cls.available_containers(
                info, MODE_VIDEO_AUDIO, state.resolution, state.fps,
                state.dynamic_range, state.audio_lang,
            )
            state.container = "mp4" if "mp4" in conts else conts[0]
            vcodecs = cls.available_vcodecs(
                info, state.resolution, state.fps, state.dynamic_range, state.container
            )
            for pref in ("AV1", "VP9", "H.264"):
                if pref in vcodecs:
                    state.video_codec = pref
                    break
            else:
                state.video_codec = vcodecs[0] if vcodecs else None

        elif preset == "light":
            candidates = [h for h in info.resolutions if h <= 720]
            state.resolution = candidates[0] if candidates else (
                info.resolutions[-1] if info.resolutions else None
            )
            fps_list = cls.available_fps(info, state.resolution)
            state.fps = fps_list[-1] if fps_list else None
            state.dynamic_range = "SDR"
            conts = cls.available_containers(
                info, MODE_VIDEO_AUDIO, state.resolution, state.fps,
                state.dynamic_range, state.audio_lang,
            )
            # Preferir mp4 o webm si hay AV1/VP9 + Opus
            state.container = "mp4" if "mp4" in conts else conts[0]
            vcodecs = cls.available_vcodecs(
                info, state.resolution, state.fps, state.dynamic_range, state.container
            )
            for pref in ("AV1", "VP9", "H.264"):
                if pref in vcodecs:
                    state.video_codec = pref
                    break
            else:
                state.video_codec = vcodecs[0] if vcodecs else None

        elif preset == "compat":
            # Elegir la mayor resolución que tenga H.264
            chosen_res = info.resolutions[0] if info.resolutions else None
            for h in info.resolutions:
                if "H.264" in cls.available_vcodecs(info, h, None, "SDR", "mp4"):
                    chosen_res = h
                    break
            state.resolution = chosen_res
            fps_list = cls.available_fps(info, state.resolution)
            state.fps = 30 if 30 in fps_list else (fps_list[-1] if fps_list else None)
            state.dynamic_range = "SDR"
            conts = cls.available_containers(
                info, MODE_VIDEO_AUDIO, state.resolution, state.fps,
                state.dynamic_range, state.audio_lang,
            )
            state.container = "mp4" if "mp4" in conts else conts[0]
            vcodecs = cls.available_vcodecs(
                info, state.resolution, state.fps, state.dynamic_range, state.container
            )
            state.video_codec = "H.264" if "H.264" in vcodecs else (vcodecs[0] if vcodecs else None)

        elif preset == "es":
            state.resolution = info.resolutions[0] if info.resolutions else None
            fps_list = cls.available_fps(info, state.resolution)
            state.fps = fps_list[0] if fps_list else None
            state.dynamic_range = "SDR"
            for code in info.languages:
                if code.startswith("es"):
                    state.audio_lang = code
                    break
            conts = cls.available_containers(
                info, MODE_VIDEO_AUDIO, state.resolution, state.fps,
                state.dynamic_range, state.audio_lang,
            )
            state.container = "mp4" if "mp4" in conts else conts[0]
            vcodecs = cls.available_vcodecs(
                info, state.resolution, state.fps, state.dynamic_range, state.container
            )
            state.video_codec = vcodecs[0] if vcodecs else None

        # Códec de audio compatible con el contenedor elegido
        acodecs = cls.available_acodecs(
            info, state.audio_lang, MODE_VIDEO_AUDIO, state.container, False
        )
        if preset == "compat" and "AAC" in acodecs:
            state.audio_codec = "AAC"
        else:
            state.audio_codec = acodecs[0] if acodecs else None
        state.audio_abr = None
        state.drc = False
        return state

    # ── Privado ───────────────────────────────────────────────────────────────
    @classmethod
    def _filter_video_base(
        cls,
        info: VideoInfo,
        resolution: Optional[int],
        fps: Optional[int],
        dynamic_range: Optional[str],
    ) -> list[Format]:
        fmts = cls._video_candidates(info, resolution)
        if fps is not None:
            by_fps = [f for f in fmts if f.fps_int == fps]
            if by_fps:
                fmts = by_fps
        if dynamic_range:
            by_dr = [f for f in fmts if f.dynamic_range_label == dynamic_range]
            if by_dr:
                fmts = by_dr
        return fmts
