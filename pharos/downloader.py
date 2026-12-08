"""
downloader.py
=============
Lógica de descarga usando yt-dlp y ffmpeg.

Principios SOLID aplicados:
  S – Single Responsibility: SOLO ejecuta yt-dlp y emite líneas de salida.
      No sabe nada de tkinter, ventanas ni botones.
  D – Dependency Inversion: en lugar de escribir directamente en un
      widget de texto, llama a callbacks inyectados:
        on_line(text)   → recibe cada línea de salida de yt-dlp
        on_done(ok)     → señala si terminó bien (True) o con error (False)
        on_cancelled()  → señala si la descarga fue cancelada por el usuario
      Así la UI puede conectar cualquier destino de log sin cambiar Downloader.
"""

import os
import subprocess
import sys
import threading
from typing import Callable, Optional

from pharos.constants import QUALITY_FLAGS


def _base_dir() -> str:
    """Devuelve la carpeta del ejecutable o del script."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Downloader:
    """
    Ejecuta yt-dlp en un hilo separado y notifica el progreso
    mediante callbacks, sin depender de la interfaz gráfica.

    Uso:
        dl = Downloader(
            on_line=lambda text: print(text, end=""),
            on_done=lambda ok:  print("OK" if ok else "ERROR"),
        )
        dl.start(url="https://...", quality_key="1080p", save_dir="/ruta")
    """

    def __init__(
        self,
        on_line: Callable[[str], None],
        on_done: Callable[[bool], None],
        on_cancelled: Optional[Callable[[], None]] = None,
    ) -> None:
        self._on_line = on_line
        self._on_done = on_done
        self._on_cancelled = on_cancelled
        self._lock = threading.Lock()
        self._process: Optional[subprocess.Popen] = None
        self._cancelled = False

    # ── Interfaz pública ──────────────────────────────────────────────────────
    def start(self, url: str, quality_key: str, save_dir: str) -> None:
        """Lanza la descarga en un hilo demonio usando una clave de calidad."""
        with self._lock:
            self._cancelled = False
        thread = threading.Thread(
            target=self._run,
            args=(url, quality_key, save_dir),
            daemon=True,
        )
        thread.start()

    def start_with_args(
        self,
        url: str,
        extra_args: list[str],
        save_dir: str,
        fallback_args: Optional[list[str]] = None,
        retry_msg: str = "\n⚠  La combinación exacta falló; reintentando con respaldo (-S)…\n",
    ) -> None:
        """Lanza la descarga con flags arbitrarios (para FormatPanel) y respaldo opcional."""
        with self._lock:
            self._cancelled = False
        thread = threading.Thread(
            target=self._run_with_args,
            args=(url, extra_args, save_dir, fallback_args, retry_msg),
            daemon=True,
        )
        thread.start()

    def cancel(self) -> None:
        """Cancela la descarga en curso terminando yt-dlp y sus subprocesos."""
        with self._lock:
            self._cancelled = True
            proc = self._process

        if proc is not None and proc.poll() is None:
            self._terminate_tree(proc)

    # ── Privado ───────────────────────────────────────────────────────────────
    def _is_cancelled(self) -> bool:
        with self._lock:
            return self._cancelled

    def _notify_cancelled(self) -> None:
        if self._on_cancelled:
            self._on_cancelled()
        else:
            self._on_done(False)

    @staticmethod
    def _terminate_tree(proc: subprocess.Popen) -> None:
        """Termina el proceso y sus hijos (ej. ffmpeg lanzado por yt-dlp)."""
        if os.name == "nt":
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                    capture_output=True,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                    timeout=5,
                )
                return
            except Exception:
                pass
        try:
            proc.terminate()
        except Exception:
            pass

    def _run(self, url: str, quality_key: str, save_dir: str) -> None:
        base  = _base_dir()
        ytdlp = self._find_ytdlp(base)
        cmd   = self._build_command(ytdlp, quality_key, save_dir, base, url)
        ok = self._execute(cmd)
        if self._is_cancelled():
            self._notify_cancelled()
        else:
            self._on_done(ok)

    def _run_with_args(
        self,
        url: str,
        extra_args: list[str],
        save_dir: str,
        fallback_args: Optional[list[str]] = None,
        retry_msg: str = "\n⚠  La combinación exacta falló; reintentando con respaldo (-S)…\n",
    ) -> None:
        """Ejecuta yt-dlp con flags personalizados y reintento opcional con -S."""
        base = _base_dir()
        ytdlp = self._find_ytdlp(base)

        def _make_cmd(args: list[str]) -> list[str]:
            cmd = [
                ytdlp, *args, "--newline", "--no-playlist",
                "-P", save_dir, "-o", "%(title)s.%(ext)s",
            ]
            ffmpeg_local = os.path.join(base, "ffmpeg.exe")
            if os.path.exists(ffmpeg_local):
                cmd += ["--ffmpeg-location", base]
            cmd.append(url)
            return cmd

        ok = self._execute(_make_cmd(extra_args))
        if not ok and not self._is_cancelled() and fallback_args and fallback_args != extra_args:
            self._on_line(retry_msg)
            ok = self._execute(_make_cmd(fallback_args))

        if self._is_cancelled():
            self._notify_cancelled()
        else:
            self._on_done(ok)

    def _execute(self, cmd: list[str]) -> bool:
        """Ejecuta un comando y emite las líneas via callback. Devuelve True si returncode==0."""
        self._on_line(f"> {' '.join(cmd)}\n")
        try:
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            with self._lock:
                if self._cancelled:
                    return False
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    creationflags=flags,
                )
                self._process = process

            if process.stdout is not None:
                for line in process.stdout:
                    if self._is_cancelled():
                        break
                    self._on_line(line)

            process.wait()
            return (not self._is_cancelled()) and (process.returncode == 0)
        except FileNotFoundError:
            self._on_line("\n⚠  yt-dlp no encontrado.\n")
            return False
        finally:
            with self._lock:
                self._process = None

    @staticmethod
    def _find_ytdlp(base_dir: str) -> str:
        """Busca yt-dlp.exe junto al programa; si no, usa el del PATH."""
        local = os.path.join(base_dir, "yt-dlp.exe")
        return local if os.path.exists(local) else "yt-dlp"

    @staticmethod
    def _build_command(
        ytdlp: str,
        quality_key: str,
        save_dir: str,
        base_dir: str,
        url: str,
    ) -> list[str]:
        """Construye el comando completo de yt-dlp."""
        flags = QUALITY_FLAGS.get(quality_key, QUALITY_FLAGS["1080p"])
        cmd = [
            ytdlp, *flags,
            "--newline", "--no-playlist",
            "-P", save_dir,
            "-o", "%(title)s.%(ext)s",
        ]
        ffmpeg_local = os.path.join(base_dir, "ffmpeg.exe")
        if os.path.exists(ffmpeg_local):
            cmd += ["--ffmpeg-location", base_dir]
        cmd.append(url)
        return cmd
