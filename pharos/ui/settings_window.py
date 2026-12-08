"""
ui/settings_window.py
=====================
Ventana modal de Preferencias con el diseño moderno de PharosDialog.

Principios SOLID aplicados:
  S – Single Responsibility: SOLO muestra y recoge preferencias del usuario.
  O – Extiende PharosDialog mediante _build_extra y _close sin duplicar chrome.
  D – Dependency Inversion: recibe SettingsManager y Translator ya
      construidos; no los crea internamente.
"""

import tkinter as tk
from typing import Any, Callable, Optional

from pharos.constants import COLORS as C
from pharos.i18n import Translator
from pharos.settings import SettingsManager
from pharos.ui.dialog import PharosDialog


class SettingsWindow(PharosDialog):
    """
    Ventana modal de configuración sin decoración del SO.

    Parámetros:
        parent      : ventana padre (tk.Tk).
        settings    : instancia de SettingsManager.
        translator  : instancia de Translator.
        on_save     : callback opcional que se llama al guardar.
    """

    def __init__(
        self,
        parent: tk.Tk,
        settings: SettingsManager,
        translator: Translator,
        on_save: Optional[Callable[[], None]] = None,
    ) -> None:
        self._settings = settings
        self._t = translator
        self._on_save = on_save
        self._startup_var = tk.BooleanVar(
            value=self._settings.get("check_updates_on_startup", True)
        )
        super().__init__(
            parent=parent,
            title=self._t("settings"),
            buttons=[
                (self._t("cancel"), False),
                (self._t("pref_save"), True),
            ],
            title_in_header=True,
        )

    def _build_extra(self, body: tk.Frame) -> None:
        """Construye las opciones de preferencias dentro del cuerpo del diálogo."""
        tk.Checkbutton(
            body,
            text=self._t("pref_startup_update"),
            variable=self._startup_var,
            bg=C["bg"], fg=C["text"],
            activebackground=C["bg"], activeforeground=C["text"],
            selectcolor=C["surface2"],
            font=("Segoe UI", 10),
            cursor="hand2",
            bd=0, highlightthickness=0,
        ).pack(anchor="w", pady=4)

    def _close(self, value: Any) -> None:
        if value:
            self._save()
        super()._close(value)

    def _save(self) -> None:
        self._settings["check_updates_on_startup"] = self._startup_var.get()
        self._settings.save()
        if self._on_save:
            self._on_save()
