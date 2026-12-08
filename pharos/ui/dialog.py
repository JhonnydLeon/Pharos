"""
ui/dialog.py
============
Diálogos modernos de Pharos que reemplazan a tkinter.messagebox.

FIX v1.1.1:
  - grab_set() / focus_force() ahora se llaman DESPUÉS de que la ventana
    está construida y visible (antes causaba freeze al buscar actualizaciones).
  - Se elimina transient() que conflictuaba con overrideredirect en Windows.
  - Se agrega -topmost y lift() para garantizar visibilidad.
  - Centrado real usando withdraw() -> update_idletasks() -> geometry() -> deiconify().
"""

import tkinter as tk
from typing import Any, Optional

from pharos.constants import APP_NAME, COLORS as C, VERSION


class PharosDialog(tk.Toplevel):
    """
    Diálogo modal con estética Pharos (sin chrome de tkinter).

    El flujo correcto es:
      1. Ocultar temporalmente (withdraw)
      2. Construir widgets   (_build)
      3. Calcular tamaño y centrar (_center)
      4. Mostrar y renderizar (deiconify / update)
      5. Colocar encima      (lift / -topmost)
      6. Capturar eventos    (grab_set / focus_force)
    """

    def __init__(
        self,
        parent: tk.Tk,
        title: str,
        message: str = "",
        submsg: str = "",
        buttons: Optional[list[tuple[str, Any]]] = None,
        icon: str = "",
        title_in_header: bool = False,
    ) -> None:
        super().__init__(parent)
        self.result: Any = None
        self._buttons_cfg = buttons or [("OK", True)]
        self._drag_x = self._drag_y = 0

        # 1. Ocultar mientras se construye y posiciona para evitar parpadeo en (0, 0)
        self.withdraw()
        self.overrideredirect(True)
        self.configure(bg=C["bg"])
        self.resizable(False, False)

        # 2. Construir la UI primero
        self._build(title, message, submsg, icon, title_in_header)

        # 3. Medir y centrar sobre el padre antes de mostrar
        self._center(parent)

        # 4. Mostrar ya centrada y renderizar
        self.deiconify()
        self.update()

        # 5. Garantizar visibilidad
        self.lift()
        self.attributes("-topmost", True)

        # 6. AHORA sí capturar eventos (en este orden)
        self.grab_set()
        self.focus_force()

    # ── Construcción ──────────────────────────────────────────────────────────
    def _build(
        self,
        title: str,
        message: str,
        submsg: str,
        icon: str,
        title_in_header: bool = False,
    ) -> None:
        # Barra de título (roja, arrastrable)
        titlebar = tk.Frame(self, bg=C["accent"], height=38)
        titlebar.pack(fill="x")
        titlebar.pack_propagate(False)
        titlebar.bind("<ButtonPress-1>", self._drag_start)
        titlebar.bind("<B1-Motion>",     self._drag_move)

        if title_in_header:
            lbl_hdr = tk.Label(
                titlebar, text=title,
                bg=C["accent"], fg="white",
                font=("Segoe UI", 11, "bold"),
            )
            lbl_hdr.pack(side="left", padx=14, pady=6)
            lbl_hdr.bind("<ButtonPress-1>", self._drag_start)
            lbl_hdr.bind("<B1-Motion>",     self._drag_move)
        else:
            lbl_app = tk.Label(
                titlebar, text=f"⚡ {APP_NAME}",
                bg=C["accent"], fg="white",
                font=("Segoe UI Black", 11, "bold"),
            )
            lbl_app.pack(side="left", padx=12, pady=6)
            lbl_app.bind("<ButtonPress-1>", self._drag_start)
            lbl_app.bind("<B1-Motion>",     self._drag_move)

            lbl_ver = tk.Label(
                titlebar, text=f"v{VERSION}",
                bg=C["accent"], fg="#ffcccc",
                font=("Segoe UI", 8),
            )
            lbl_ver.pack(side="left")
            lbl_ver.bind("<ButtonPress-1>", self._drag_start)
            lbl_ver.bind("<B1-Motion>",     self._drag_move)

        # Separador
        tk.Frame(self, bg=C["border"], height=1).pack(fill="x")

        # Cuerpo
        body = tk.Frame(self, bg=C["bg"], padx=28, pady=20)
        body.pack(fill="both", expand=True)

        if icon:
            tk.Label(
                body, text=icon,
                bg=C["bg"], fg=C["text"],
                font=("Segoe UI", 30),
            ).pack(pady=(0, 10))

        if not title_in_header:
            tk.Label(
                body, text=title,
                bg=C["bg"], fg=C["text"],
                font=("Segoe UI", 13, "bold"),
                wraplength=340, justify="center",
            ).pack()

        if message:
            tk.Label(
                body, text=message,
                bg=C["bg"], fg=C["text_dim"],
                font=("Segoe UI", 10),
                wraplength=340, justify="center",
            ).pack(pady=(8, 0))

        if submsg:
            tk.Label(
                body, text=submsg,
                bg=C["bg"], fg=C["text_dim"],
                font=("Segoe UI", 9),
                wraplength=340, justify="center",
            ).pack(pady=(4, 0))

        self._build_extra(body)

        # Separador
        tk.Frame(self, bg=C["border"], height=1).pack(fill="x")

        # Fila de botones
        btn_row = tk.Frame(self, bg=C["surface2"], pady=12)
        btn_row.pack(fill="x")

        for i, (label, value) in enumerate(self._buttons_cfg):
            is_primary = (i == len(self._buttons_cfg) - 1)
            tk.Button(
                btn_row,
                text=label,
                bg=C["accent"]  if is_primary else C["surface"],
                fg="white"      if is_primary else C["text_dim"],
                activebackground=C["accent_hover"] if is_primary else C["surface2"],
                activeforeground="white",
                relief="flat", bd=0,
                padx=20, pady=8,
                font=("Segoe UI", 10, "bold" if is_primary else "normal"),
                cursor="hand2",
                command=lambda v=value: self._close(v),
            ).pack(side="right", padx=(0 if i else 8, 8))

    def _build_extra(self, body: tk.Frame) -> None:
        """Hook para que subclases agreguen controles dentro del cuerpo."""

    # ── Arrastre ──────────────────────────────────────────────────────────────
    def _drag_start(self, event: tk.Event) -> None:
        self._drag_x = event.x
        self._drag_y = event.y

    def _drag_move(self, event: tk.Event) -> None:
        x = self.winfo_x() + event.x - self._drag_x
        y = self.winfo_y() + event.y - self._drag_y
        self.geometry(f"+{x}+{y}")

    # ── Cierre ────────────────────────────────────────────────────────────────
    def _close(self, value: Any) -> None:
        self.result = value
        self.grab_release()
        self.destroy()

    # ── Centrado ──────────────────────────────────────────────────────────────
    def _center(self, parent: tk.Tk) -> None:
        self.update_idletasks()
        w = self.winfo_reqwidth()
        h = self.winfo_reqheight()
        parent.update_idletasks()
        if parent.winfo_viewable() and parent.winfo_width() > 1:
            px = parent.winfo_x() + (parent.winfo_width()  - w) // 2
            py = parent.winfo_y() + (parent.winfo_height() - h) // 2
        else:
            px = (self.winfo_screenwidth()  - w) // 2
            py = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{max(px, 0)}+{max(py, 0)}")


# ── Funciones de conveniencia ─────────────────────────────────────────────────

def show_info(
    parent: tk.Tk,
    title: str,
    message: str = "",
    submsg: str = "",
    icon: str = "✅",
    ok_label: str = "OK",
) -> None:
    """Diálogo informativo (un solo botón OK). Bloquea hasta que se cierra."""
    d = PharosDialog(
        parent, title, message, submsg,
        buttons=[(ok_label, True)],
        icon=icon,
    )
    parent.wait_window(d)


def show_warning(
    parent: tk.Tk,
    title: str,
    message: str = "",
    submsg: str = "",
    ok_label: str = "OK",
) -> None:
    """Diálogo de advertencia."""
    show_info(parent, title, message, submsg, icon="⚠", ok_label=ok_label)


def ask_yes_no(
    parent: tk.Tk,
    title: str,
    message: str = "",
    submsg: str = "",
    icon: str = "🎉",
    yes_label: str = "Sí",
    no_label: str = "No",
) -> bool:
    """
    Diálogo Sí / No.
    Returns True si el usuario pulsó el botón primario.
    """
    d = PharosDialog(
        parent, title, message, submsg,
        buttons=[(no_label, False), (yes_label, True)],
        icon=icon,
    )
    parent.wait_window(d)
    return bool(d.result)
