from typing import Tuple, Union
import customtkinter as ctk

# Obsidian Telemetry Palette (Mode: Operate)
COLORS = {
    "bg_canvas": "#0B0D11",
    "bg_rail": "#10131A",
    "bg_surface": "#151922",
    "bg_elevated": "#1B202C",
    "bg_input": "#11151E",
    "bg_hover": "#232A3A",
    "border_subtle": "#242B3B",
    "border_control": "#333C52",
    "border_focus": "#38BDF8",
    "text_primary": "#F3F5FA",
    "text_secondary": "#B2BCD0",
    "text_muted": "#8A95AB",
    "accent": "#38BDF8",
    "accent_hover": "#7DD3FC",
    "accent_ink": "#07131D",
    "accent_muted": "#132A3A",
    "accent_segment": "#0369A1",
    "accent_segment_hover": "#0284C7",
    "success": "#34D399",
    "success_ink": "#062016",
    "success_muted": "#0F2922",
    "warning": "#FBBF24",
    "warning_muted": "#292111",
    "danger": "#F87171",
    "danger_muted": "#2C1519",
    "purple": "#C084FC",
    "purple_muted": "#251A33",
}

RADII = {
    "overlay": 10,
    "surface": 8,
    "control": 6,
    "pill": 4,
}


def ui_font(size: int = 13, weight: str = "normal") -> ctk.CTkFont:
    """Fuente principal de interfaz para etiquetas, encabezados y controles."""
    return ctk.CTkFont(family="Segoe UI", size=size, weight=weight)


def mono_font(size: int = 12, weight: str = "normal") -> ctk.CTkFont:
    """Fuente monoespaciada tabular reservada para métricas, sensibilidades, rutas y logs."""
    return ctk.CTkFont(family="Consolas", size=size, weight=weight)


def create_divider(
    parent: ctk.CTkBaseClass,
    pady: Union[int, Tuple[int, int]] = (0, 0),
    padx: Union[int, Tuple[int, int]] = 0,
    pack: bool = True,
) -> ctk.CTkFrame:
    """Crea una línea divisoria horizontal de 1px entre secciones sin anidar tarjetas."""
    divider = ctk.CTkFrame(
        parent,
        height=1,
        corner_radius=0,
        fg_color=COLORS["border_subtle"],
    )
    if pack:
        divider.pack(fill="x", padx=padx, pady=pady)
    return divider


def bind_focus_ring(entry: ctk.CTkEntry) -> None:
    """Ilumina el borde del campo de entrada al recibir foco de teclado/ratón."""
    def _on_focus_in(_event):
        if entry.winfo_exists():
            entry.configure(border_color=COLORS["border_focus"])

    def _on_focus_out(_event):
        if entry.winfo_exists():
            entry.configure(border_color=COLORS["border_control"])

    entry.bind("<FocusIn>", _on_focus_in, add="+")
    entry.bind("<FocusOut>", _on_focus_out, add="+")


def write_readonly_textbox(textbox: ctk.CTkTextbox, text: str, clear: bool = False) -> None:
    """Actualiza de forma segura un CTkTextbox de solo lectura manteniendo state='disabled'."""
    textbox.configure(state="normal")
    if clear:
        textbox.delete("1.0", "end")
    if text:
        textbox.insert("end", text)
        textbox.see("end")
    textbox.configure(state="disabled")


def truncate_text(text: str, max_chars: int = 48) -> str:
    """Trunca textos largos con elipsis elegante para evitar desbordes horizontales."""
    if not text or len(text) <= max_chars:
        return text
    return text[: max(1, max_chars - 1)].rstrip() + "…"
