import os
import ctypes
from ctypes import wintypes
import tkinter as tk
from typing import Optional, Dict, Any, List, Callable
import customtkinter as ctk

from core.benchmark_tracker import HighscoreResult
from core.i18n import t
from ui.icons import get_icon
from ui.theme import (
    COLORS,
    RADII,
    ui_font,
    mono_font,
    create_divider,
    truncate_text,
)

# Constantes Win32
GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
HWND_TOPMOST = -1
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
GA_ROOT = 2


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_ulong),
        ("rcMonitor", RECT),
        ("rcWork", RECT),
        ("dwFlags", ctypes.c_ulong),
        ("szDevice", ctypes.c_wchar * 32),
    ]


def get_system_monitors() -> List[Dict[str, Any]]:
    """
    Detecta y devuelve todos los monitores conectados al sistema mediante la API de Win32.
    El monitor primario siempre ocupa el índice 0, seguido de los monitores secundarios ordenados.
    """
    monitors: List[Dict[str, Any]] = []
    try:
        user32 = ctypes.windll.user32

        def enum_proc(hMonitor, hdcMonitor, lprcMonitor, dwData):
            info = MONITORINFOEXW()
            info.cbSize = ctypes.sizeof(MONITORINFOEXW)
            if user32.GetMonitorInfoW(hMonitor, ctypes.byref(info)):
                m = info.rcMonitor
                w = info.rcWork
                is_prim = bool(info.dwFlags & 1)  # MONITORINFOF_PRIMARY = 1
                monitors.append({
                    "handle": hMonitor,
                    "is_primary": is_prim,
                    "left": int(m.left),
                    "top": int(m.top),
                    "right": int(m.right),
                    "bottom": int(m.bottom),
                    "width": int(m.right - m.left),
                    "height": int(m.bottom - m.top),
                    "work_left": int(w.left),
                    "work_top": int(w.top),
                    "work_right": int(w.right),
                    "work_bottom": int(w.bottom),
                    "device": str(info.szDevice),
                })
            return 1

        MONITORENUMPROC = ctypes.WINFUNCTYPE(
            ctypes.c_int,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.POINTER(RECT),
            ctypes.c_long,
        )
        user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(enum_proc), 0)
        # Ordenar: primero monitor primario, luego por coordenada left
        monitors.sort(key=lambda item: (not item["is_primary"], item["left"]))
    except Exception:
        pass

    if not monitors:
        # Fallback seguro en entornos sin soporte Win32
        monitors = [{
            "handle": None,
            "is_primary": True,
            "left": 0,
            "top": 0,
            "right": 1920,
            "bottom": 1080,
            "width": 1920,
            "height": 1080,
            "work_left": 0,
            "work_top": 0,
            "work_right": 1920,
            "work_bottom": 1080,
            "device": "DISPLAY1"
        }]

    for idx, mon in enumerate(monitors):
        mon["index"] = idx

    return monitors


def calculate_corner_position(
    monitor_index: int = 0,
    width: int = 380,
    height: int = 195,
    corner: str = "top_right",
    custom_coords: Optional[tuple[int, int]] = None,
    y_offset: int = 0
) -> tuple[int, int]:
    """
    Calcula las coordenadas X, Y según el monitor y la esquina deseada,
    aplicando un desplazamiento vertical (y_offset) para apilar múltiples overlays.
    """
    monitors = get_system_monitors()
    idx = max(0, min(len(monitors) - 1, monitor_index))
    m = monitors[idx]

    if custom_coords is not None:
        cx, cy = custom_coords
        if y_offset > 0:
            if cy + height + y_offset > m["bottom"] - 20:
                y = max(m["top"] + 10, cy - y_offset)
            else:
                y = cy + y_offset
            return cx, y
        return cx, cy

    m_left = m["left"]
    m_top = m["top"]
    m_w = m["width"]
    m_h = m["height"]

    margin_x = 24
    margin_y = 32

    if corner == "top_left":
        x = m_left + margin_x
        y = m_top + margin_y + y_offset
    elif corner == "bottom_left":
        x = m_left + margin_x
        y = m_top + m_h - height - margin_y - 48 - y_offset
    elif corner == "bottom_right":
        x = m_left + m_w - width - margin_x
        y = m_top + m_h - height - margin_y - 48 - y_offset
    else:  # top_right por defecto
        x = m_left + m_w - width - margin_x
        y = m_top + margin_y + y_offset

    return x, y


def get_window_physical_rect(window: tk.Misc) -> Optional[tuple[int, int, int, int]]:
    """Retorna (left, top, width, height) reales en pantalla de una ventana Tkinter."""
    if not window or not window.winfo_exists():
        return None
    try:
        window.update_idletasks()
        user32 = ctypes.windll.user32
        os_hwnd = user32.GetAncestor(window.winfo_id(), GA_ROOT) or window.winfo_id()
        rect = RECT()
        if user32.GetWindowRect(os_hwnd, ctypes.byref(rect)):
            w = rect.right - rect.left
            h = rect.bottom - rect.top
            if w > 10 and h > 10:
                return int(rect.left), int(rect.top), int(w), int(h)
    except Exception:
        pass
    try:
        return (
            int(window.winfo_rootx()),
            int(window.winfo_rooty()),
            int(window.winfo_width()),
            int(window.winfo_height()),
        )
    except Exception:
        return None


def resolve_non_overlapping_position(
    monitor_index: int = 0,
    width: int = 392,
    height: int = 204,
    corner: str = "top_right",
    custom_coords: Optional[tuple[int, int]] = None,
    occupied_rect: Optional[tuple[int, int, int, int]] = None,
    gap: int = 12,
    y_offset: int = 0,
) -> tuple[int, int]:
    """
    Calcula coordenadas (X, Y) garantizando cero solapamiento con occupied_rect.
    Evalúa primero el Slot 0 base; si está libre (incluso si el hermano está en Slot 1),
    ocupa Slot 0 para evitar el solapamiento recursivo al alternar overlays.
    """
    if occupied_rect is None:
        return calculate_corner_position(
            monitor_index=monitor_index,
            width=width,
            height=height,
            corner=corner,
            custom_coords=custom_coords,
            y_offset=y_offset,
        )

    monitors = get_system_monitors()
    idx = max(0, min(len(monitors) - 1, monitor_index))
    m = monitors[idx]

    bx, by = calculate_corner_position(
        monitor_index=monitor_index,
        width=width,
        height=height,
        corner=corner,
        custom_coords=custom_coords,
        y_offset=0,
    )

    ox, oy, ow, oh = occupied_rect
    overlaps = not (
        bx + width + gap <= ox
        or ox + ow + gap <= bx
        or by + height + gap <= oy
        or oy + oh + gap <= by
    )

    if not overlaps:
        return int(bx), int(by)

    if custom_coords is None and corner in ("bottom_left", "bottom_right"):
        cand_y = oy - height - gap
        if cand_y < m["top"] + 12:
            cand_y = oy + oh + gap
    else:
        cand_y = oy + oh + gap
        if cand_y + height > m["bottom"] - 20:
            cand_y = max(m["top"] + 12, oy - height - gap)

    return int(bx), int(cand_y)


def apply_win32_overlay_styles(
    window: ctk.CTkToplevel,
    x: int,
    y: int,
    width: Optional[int] = None,
    height: Optional[int] = None,
):
    """
    Aplica estilos Win32 para garantizar que la ventana flote por encima de juegos (HWND_TOPMOST)
    y no robe el foco de entrada del ratón ni del teclado (WS_EX_NOACTIVATE),
    preservando el tamaño escalado por DPI mediante SWP_NOSIZE.
    """
    try:
        window.attributes("-topmost", True)
    except Exception:
        pass

    try:
        window.update_idletasks()
        user32 = ctypes.windll.user32
        inner_hwnd = window.winfo_id()
        os_hwnd = user32.GetAncestor(inner_hwnd, GA_ROOT)
        if not os_hwnd:
            os_hwnd = user32.GetParent(inner_hwnd) or inner_hwnd

        current_style = user32.GetWindowLongW(os_hwnd, GWL_EXSTYLE)
        new_style = current_style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        user32.SetWindowLongW(os_hwnd, GWL_EXSTYLE, new_style)

        user32.SetWindowPos(
            os_hwnd,
            HWND_TOPMOST,
            int(x),
            int(y),
            0,
            0,
            SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW
        )
    except Exception:
        try:
            if width is not None and height is not None:
                window.geometry(f"{width}x{height}+{x}+{y}")
            else:
                window.geometry(f"+{x}+{y}")
        except Exception:
            pass

    try:
        window.lift()
    except Exception:
        pass


class BaseOverlayWindow(ctk.CTkToplevel):
    """
    Ventana flotante base (HUD táctico) no intrusiva sobre KovaaK's.
    Centraliza estilos Win32 (TOPMOST/NOACTIVATE), arrastre libre con ratón,
    detección de hover y cuenta regresiva de auto-cierre sin TclError.
    """

    def __init__(
        self,
        parent: ctk.CTk,
        width: int,
        height: int,
        auto_close: bool = False,
        auto_close_seconds: int = 8,
        corner: str = "top_right",
        monitor_index: int = 0,
        custom_coords: Optional[tuple[int, int]] = None,
        y_offset: int = 0,
        occupied_rect: Optional[tuple[int, int, int, int]] = None,
        on_position_changed: Optional[Callable[[int, int], None]] = None
    ):
        super().__init__(parent)

        self.width = width
        self.height = height
        self.auto_close = auto_close
        self.auto_close_seconds = auto_close_seconds
        self.remaining_seconds = float(auto_close_seconds)
        self.is_hovered = False
        self.on_position_changed = on_position_changed

        self._timer_id: Optional[str] = None
        self._topmost_timer_id: Optional[str] = None
        self._drag_start_x = 0
        self._drag_start_y = 0

        self.overrideredirect(True)
        self.configure(fg_color=COLORS["bg_canvas"])

        # Superficie única Obsidian Telemetry
        self.outer_frame = ctk.CTkFrame(
            self,
            corner_radius=RADII["overlay"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_control"]
        )
        self.outer_frame.pack(fill="both", expand=True, padx=2, pady=2)

        self.bind("<Enter>", self._on_mouse_enter)
        self.bind("<Leave>", self._on_mouse_leave)

        self._make_draggable(self)
        self._make_draggable(self.outer_frame)

        # Construir UI antes de medir altura real para evitar recortes en botones inferiores
        self._build_ui()
        self.update_idletasks()

        try:
            scaling = float(ctk.ScalingTracker.get_window_scaling(self))
        except Exception:
            scaling = 1.0
        scaling = max(1.0, scaling)

        req_h_logical = int(round((self.outer_frame.winfo_reqheight() + 8) / scaling))
        final_h = max(height, req_h_logical)
        self.height = final_h

        self.geometry(f"{width}x{final_h}+0+0")
        self.update_idletasks()

        phys = get_window_physical_rect(self)
        actual_w = phys[2] if phys else int(round(width * scaling))
        actual_h = phys[3] if phys else int(round(final_h * scaling))

        pos_x, pos_y = resolve_non_overlapping_position(
            monitor_index=monitor_index,
            width=actual_w,
            height=actual_h,
            corner=corner,
            custom_coords=custom_coords,
            occupied_rect=occupied_rect,
            y_offset=y_offset,
        )

        self.geometry(f"{width}x{final_h}+{pos_x}+{pos_y}")
        apply_win32_overlay_styles(self, pos_x, pos_y, width, final_h)

        if self.auto_close:
            self._start_countdown()

        self._keep_topmost()

    def _make_draggable(self, widget: tk.Misc):
        """Asocia eventos del ratón para arrastrar el overlay desde su superficie o cabecera."""
        try:
            widget.configure(cursor="fleur")
        except Exception:
            pass
        widget.bind("<Button-1>", self._on_drag_start, add="+")
        widget.bind("<B1-Motion>", self._on_drag_motion, add="+")
        widget.bind("<ButtonRelease-1>", self._on_drag_end, add="+")

    def _on_drag_start(self, event):
        self._drag_start_x = event.x_root - self.winfo_x()
        self._drag_start_y = event.y_root - self.winfo_y()

    def _on_drag_motion(self, event):
        new_x = event.x_root - self._drag_start_x
        new_y = event.y_root - self._drag_start_y
        self.geometry(f"+{new_x}+{new_y}")

    def _on_drag_end(self, _event):
        cur_x = self.winfo_x()
        cur_y = self.winfo_y()
        apply_win32_overlay_styles(self, cur_x, cur_y, self.winfo_width(), self.winfo_height())
        if self.on_position_changed:
            self.on_position_changed(cur_x, cur_y)

    def _keep_topmost(self):
        """Mantiene la ventana en la capa HWND_TOPMOST ante cambios de foco en KovaaK's."""
        if not self.winfo_exists():
            return
        try:
            self.attributes("-topmost", True)
            self.lift()
            user32 = ctypes.windll.user32
            os_hwnd = user32.GetAncestor(self.winfo_id(), GA_ROOT)
            if os_hwnd:
                user32.SetWindowPos(
                    os_hwnd,
                    HWND_TOPMOST,
                    0, 0, 0, 0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
                )
        except Exception:
            pass
        self._topmost_timer_id = self.after(1500, self._keep_topmost)

    def _build_top_bar(
        self,
        badge_text: str,
        badge_color: str,
        badge_bg: str = COLORS["bg_elevated"],
    ) -> tuple[ctk.CTkFrame, ctk.CTkLabel, ctk.CTkButton]:
        """Crea la cabecera táctica con grip dibujado, píldora semántica y botón de cierre."""
        top_bar = ctk.CTkFrame(self.outer_frame, fg_color="transparent")
        top_bar.pack(fill="x", padx=16, pady=(12, 6))
        self._make_draggable(top_bar)

        # Grip geométrico 2x3 puntos (canvas vectorial, cero glifos Unicode)
        grip_canvas = tk.Canvas(
            top_bar,
            width=10,
            height=14,
            bg=COLORS["bg_surface"],
            highlightthickness=0,
        )
        for row_i in range(3):
            for col_i in range(2):
                x0 = col_i * 5 + 1
                y0 = row_i * 5 + 1
                grip_canvas.create_rectangle(
                    x0, y0, x0 + 2, y0 + 2,
                    fill=COLORS["border_control"], outline=""
                )
        grip_canvas.pack(side="left", padx=(0, 8))
        self._make_draggable(grip_canvas)

        pill = ctk.CTkFrame(
            top_bar,
            corner_radius=RADII["pill"],
            fg_color=badge_bg,
        )
        pill.pack(side="left")
        self._make_draggable(pill)

        lbl_badge = ctk.CTkLabel(
            pill,
            text=badge_text,
            font=ui_font(10, "bold"),
            text_color=badge_color,
        )
        lbl_badge.pack(padx=8, pady=2)
        self._make_draggable(lbl_badge)

        btn_close = ctk.CTkButton(
            top_bar,
            text="×",
            width=24,
            height=24,
            corner_radius=5,
            fg_color="transparent",
            hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_secondary"],
            font=ui_font(15, "bold"),
            cursor="hand2",
            command=self.close_overlay
        )
        btn_close.pack(side="right")

        return top_bar, lbl_badge, btn_close

    def _build_countdown_footer(self) -> Optional[ctk.CTkLabel]:
        """Crea el indicador inferior de auto-cierre si está habilitado."""
        if self.auto_close:
            lbl = ctk.CTkLabel(
                self.outer_frame,
                text=t("overlays.auto_close_countdown", secs=int(self.remaining_seconds)),
                font=ui_font(10),
                text_color=COLORS["text_muted"]
            )
            lbl.pack(side="bottom", pady=(0, 6))
            self._make_draggable(lbl)
            self.lbl_countdown = lbl
            return lbl
        return None

    def _build_ui(self):
        raise NotImplementedError

    def _on_mouse_enter(self, _event):
        self.is_hovered = True
        if self.auto_close and self.winfo_exists() and hasattr(self, "lbl_countdown") and self.lbl_countdown.winfo_exists():
            self.lbl_countdown.configure(text=t("overlays.auto_close_paused"), text_color=COLORS["accent"])

    def _on_mouse_leave(self, _event):
        self.is_hovered = False
        if self.auto_close and self.winfo_exists() and hasattr(self, "lbl_countdown") and self.lbl_countdown.winfo_exists():
            self.lbl_countdown.configure(
                text=t("overlays.auto_close_countdown", secs=max(0, int(self.remaining_seconds))),
                text_color=COLORS["text_muted"]
            )

    def _start_countdown(self):
        def tick():
            if not self.winfo_exists():
                return
            if not self.is_hovered:
                self.remaining_seconds -= 1.0
                if hasattr(self, "lbl_countdown") and self.lbl_countdown.winfo_exists():
                    self.lbl_countdown.configure(
                        text=t("overlays.auto_close_countdown", secs=max(0, int(self.remaining_seconds))),
                        text_color=COLORS["text_muted"]
                    )
                if self.remaining_seconds <= 0:
                    self.close_overlay()
                    return

            self._timer_id = self.after(1000, tick)

        self._timer_id = self.after(1000, tick)

    def close_overlay(self):
        """Cancela timers pendientes de forma segura y destruye la ventana."""
        if self._timer_id:
            try:
                self.after_cancel(self._timer_id)
            except Exception:
                pass
            self._timer_id = None

        if self._topmost_timer_id:
            try:
                self.after_cancel(self._topmost_timer_id)
            except Exception:
                pass
            self._topmost_timer_id = None

        if self.winfo_exists():
            self.destroy()


class SensOverlayWindow(BaseOverlayWindow):
    """
    HUD táctico que muestra la sensibilidad recomendada al cambiar de escenario,
    sin tarjetas anidadas ni emojis, con lectura tabular clara y copiado seguro.
    """

    def __init__(
        self,
        parent: ctk.CTk,
        scenario_name: str,
        cm360_val: float,
        ingame_sens_val: Optional[float] = None,
        scale_name: Optional[str] = None,
        dpi: Optional[int] = None,
        auto_copied: bool = True,
        preferred_copy_format: str = "cm360",
        auto_close: bool = False,
        auto_close_seconds: int = 8,
        corner: str = "top_right",
        monitor_index: int = 0,
        custom_coords: Optional[tuple[int, int]] = None,
        y_offset: int = 0,
        is_early: bool = False,
        occupied_rect: Optional[tuple[int, int, int, int]] = None,
        on_position_changed: Optional[Callable[[int, int], None]] = None
    ):
        # Asignar atributos ANTES de super().__init__ porque invoca _build_ui()
        self.scenario_name = scenario_name
        self.cm360_val = cm360_val
        self.ingame_sens_val = ingame_sens_val
        self.scale_name = scale_name or "Game"
        self.dpi = dpi or 1600
        self.auto_copied = auto_copied
        self.preferred_copy_format = preferred_copy_format
        self.is_early = is_early

        super().__init__(
            parent=parent,
            width=392,
            height=204 if not auto_close else 224,
            auto_close=auto_close,
            auto_close_seconds=auto_close_seconds,
            corner=corner,
            monitor_index=monitor_index,
            custom_coords=custom_coords,
            y_offset=y_offset,
            occupied_rect=occupied_rect,
            on_position_changed=on_position_changed
        )

    def _build_ui(self):
        badge_text = t("overlays.sens_badge_early") if self.is_early else t("overlays.sens_badge_next")
        badge_color = COLORS["purple"] if self.is_early else COLORS["accent"]
        badge_bg = COLORS["purple_muted"] if self.is_early else COLORS["accent_muted"]
        self._build_top_bar(badge_text, badge_color, badge_bg)

        # Nombre del escenario truncado con seguridad
        lbl_scenario = ctk.CTkLabel(
            self.outer_frame,
            text=truncate_text(self.scenario_name, 42),
            height=22,
            font=ui_font(14, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w"
        )
        lbl_scenario.pack(fill="x", padx=16, pady=(2, 8))
        self._make_draggable(lbl_scenario)

        # Bloque directo de lectura tabular (sin tarjeta anidada)
        metrics_row = ctk.CTkFrame(self.outer_frame, fg_color="transparent")
        metrics_row.pack(fill="x", padx=16, pady=(0, 10))
        self._make_draggable(metrics_row)

        cm_box = ctk.CTkFrame(metrics_row, fg_color="transparent")
        cm_box.pack(side="left")
        self._make_draggable(cm_box)

        lbl_cm_val = ctk.CTkLabel(
            cm_box,
            text=f"{self.cm360_val}",
            height=26,
            font=mono_font(22, "bold"),
            text_color=COLORS["accent"]
        )
        lbl_cm_val.pack(side="left")
        self._make_draggable(lbl_cm_val)

        lbl_cm_unit = ctk.CTkLabel(
            cm_box,
            text="cm/360",
            height=20,
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"]
        )
        lbl_cm_unit.pack(side="left", padx=(6, 0), pady=(4, 0))
        self._make_draggable(lbl_cm_unit)

        if self.ingame_sens_val is not None:
            ingame_box = ctk.CTkFrame(metrics_row, fg_color="transparent")
            ingame_box.pack(side="right")
            self._make_draggable(ingame_box)

            lbl_ingame_val = ctk.CTkLabel(
                ingame_box,
                text=f"{self.ingame_sens_val}",
                height=20,
                font=mono_font(13, "bold"),
                text_color=COLORS["text_primary"],
                anchor="e"
            )
            lbl_ingame_val.pack(anchor="e")
            self._make_draggable(lbl_ingame_val)

            lbl_scale = ctk.CTkLabel(
                ingame_box,
                text=f"{truncate_text(self.scale_name, 16)} · {self.dpi} DPI",
                height=18,
                font=ui_font(11),
                text_color=COLORS["text_muted"],
                anchor="e"
            )
            lbl_scale.pack(anchor="e")
            self._make_draggable(lbl_scale)

        create_divider(self.outer_frame, padx=16, pady=(0, 8))

        # Fila inferior: estado de portapapeles y botón táctil sin recorte
        action_bar = ctk.CTkFrame(self.outer_frame, fg_color="transparent")
        action_bar.pack(fill="x", padx=16, pady=(0, 12))
        self._make_draggable(action_bar)

        status_text = t("overlays.copy_status_copied") if self.auto_copied else t("overlays.copy_status_ready")
        status_color = COLORS["success"] if self.auto_copied else COLORS["text_muted"]
        self.lbl_status = ctk.CTkLabel(
            action_bar,
            text=status_text,
            height=20,
            font=ui_font(11),
            text_color=status_color
        )
        self.lbl_status.pack(side="left")
        self._make_draggable(self.lbl_status)

        self.btn_copy = ctk.CTkButton(
            action_bar,
            text=t("overlays.copy_btn"),
            image=get_icon("copy", 14, COLORS["text_primary"]),
            compound="left",
            width=92,
            height=30,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_hover"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            font=ui_font(11, "bold"),
            cursor="hand2",
            command=self.copy_to_clipboard
        )
        self.btn_copy.pack(side="right")

        self._build_countdown_footer()

    def copy_to_clipboard(self):
        """Copia la sensibilidad seleccionada al portapapeles con confirmación segura."""
        if self.preferred_copy_format == "ingame" and self.ingame_sens_val is not None:
            text_to_copy = str(self.ingame_sens_val)
        else:
            text_to_copy = str(self.cm360_val)

        try:
            self.clipboard_clear()
            self.clipboard_append(text_to_copy)
            self.update()
        except Exception:
            pass

        self.btn_copy.configure(
            text=t("overlays.copied_btn"),
            image=get_icon("check", 14, COLORS["success_ink"]),
            fg_color=COLORS["success"],
            border_color=COLORS["success"],
            text_color=COLORS["success_ink"]
        )
        self.lbl_status.configure(
            text=t("overlays.copy_status_done", text=text_to_copy),
            text_color=COLORS["success"]
        )

        def reset_button():
            if self.winfo_exists() and hasattr(self, "btn_copy") and self.btn_copy.winfo_exists():
                self.btn_copy.configure(
                    text=t("overlays.copy_btn"),
                    image=get_icon("copy", 14, COLORS["text_primary"]),
                    fg_color=COLORS["bg_elevated"],
                    border_color=COLORS["border_control"],
                    text_color=COLORS["text_primary"]
                )

        self.after(1800, reset_button)


class HighscoreOverlayWindow(BaseOverlayWindow):
    """
    HUD táctico de Highscore con barra multicromática oficial de EVXL,
    canvas responsivo ante escalado DPI y lectura tabular limpia.
    """

    def __init__(
        self,
        parent: ctk.CTk,
        result: HighscoreResult,
        auto_close: bool = False,
        auto_close_seconds: int = 10,
        corner: str = "top_right",
        monitor_index: int = 0,
        custom_coords: Optional[tuple[int, int]] = None,
        y_offset: int = 0,
        occupied_rect: Optional[tuple[int, int, int, int]] = None,
        on_position_changed: Optional[Callable[[int, int], None]] = None
    ):
        # Asignar atributos ANTES de super().__init__ porque invoca _build_ui()
        self.result = result

        super().__init__(
            parent=parent,
            width=432,
            height=260 if not auto_close else 280,
            auto_close=auto_close,
            auto_close_seconds=auto_close_seconds,
            corner=corner,
            monitor_index=monitor_index,
            custom_coords=custom_coords,
            y_offset=y_offset,
            occupied_rect=occupied_rect,
            on_position_changed=on_position_changed
        )

    def _build_ui(self):
        title_text = t("overlays.rankup_title") if self.result.rank_up else t("overlays.highscore_title")
        title_color = COLORS["purple"] if self.result.rank_up else COLORS["warning"]
        title_bg = COLORS["purple_muted"] if self.result.rank_up else COLORS["warning_muted"]
        self._build_top_bar(title_text, title_color, title_bg)

        lbl_scenario = ctk.CTkLabel(
            self.outer_frame,
            text=truncate_text(self.result.scenario_name, 46),
            height=22,
            font=ui_font(14, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w"
        )
        lbl_scenario.pack(fill="x", padx=16, pady=(2, 8))
        self._make_draggable(lbl_scenario)

        # Comparación de puntaje directa (sin tarjeta anidada)
        score_row = ctk.CTkFrame(self.outer_frame, fg_color="transparent")
        score_row.pack(fill="x", padx=16, pady=(0, 10))
        self._make_draggable(score_row)

        score_text = f"{self.result.old_score:,.1f}  →  {self.result.new_score:,.1f}"
        lbl_score_flow = ctk.CTkLabel(
            score_row,
            text=score_text,
            height=24,
            font=mono_font(17, "bold"),
            text_color=COLORS["text_primary"]
        )
        lbl_score_flow.pack(side="left")
        self._make_draggable(lbl_score_flow)

        delta_pill = ctk.CTkFrame(
            score_row,
            corner_radius=RADII["pill"],
            fg_color=COLORS["success_muted"]
        )
        delta_pill.pack(side="right")
        self._make_draggable(delta_pill)

        lbl_delta = ctk.CTkLabel(
            delta_pill,
            text=t("overlays.delta_points", delta=f"{self.result.delta_score:,.1f}"),
            height=18,
            font=mono_font(12, "bold"),
            text_color=COLORS["success"]
        )
        lbl_delta.pack(padx=8, pady=3)
        self._make_draggable(lbl_delta)

        create_divider(self.outer_frame, padx=16, pady=(0, 10))

        # Barra multicromática EVXL
        bar_container = ctk.CTkFrame(self.outer_frame, fg_color="transparent")
        bar_container.pack(fill="x", padx=16, pady=(0, 6))
        self._make_draggable(bar_container)

        lbl_bar_header = ctk.CTkLabel(
            bar_container,
            text=t(
                "overlays.bar_header",
                rank=self.result.new_rank_name,
                pct=self.result.pct_to_next_rank,
                next_rank=self.result.next_rank_name
            ),
            height=18,
            font=ui_font(11, "bold"),
            text_color=self.result.current_rank_color,
            anchor="w"
        )
        lbl_bar_header.pack(fill="x", pady=(0, 6))
        self._make_draggable(lbl_bar_header)

        self.canvas_bar = tk.Canvas(
            bar_container,
            height=12,
            bg=COLORS["bg_elevated"],
            highlightthickness=0
        )
        self.canvas_bar.pack(fill="x")
        self._make_draggable(self.canvas_bar)
        self.canvas_bar.bind(
            "<Configure>",
            lambda e: self._render_multitier_bar(self.canvas_bar, e.width, e.height)
        )

        # Métricas inferiores
        bottom_metrics = ctk.CTkFrame(self.outer_frame, fg_color="transparent")
        bottom_metrics.pack(fill="x", padx=16, pady=(8, 10))
        self._make_draggable(bottom_metrics)

        if self.result.points_to_next_rank > 0:
            rem_text = t(
                "overlays.points_remaining",
                points=f"{self.result.points_to_next_rank:,.1f}",
                next_rank=self.result.next_rank_name
            )
        else:
            rem_text = t("overlays.max_rank_completed")

        lbl_remaining = ctk.CTkLabel(
            bottom_metrics,
            text=rem_text,
            height=18,
            font=ui_font(11),
            text_color=COLORS["text_secondary"]
        )
        lbl_remaining.pack(side="left")
        self._make_draggable(lbl_remaining)

        lbl_overall = ctk.CTkLabel(
            bottom_metrics,
            text=t("overlays.overall_progress", pct=self.result.overall_progress_pct),
            height=18,
            font=mono_font(11, "bold"),
            text_color=COLORS["accent"]
        )
        lbl_overall.pack(side="right")
        self._make_draggable(lbl_overall)

        self._build_countdown_footer()

    def _render_multitier_bar(self, canvas: tk.Canvas, width: int, height: int):
        """Renderiza los segmentos oficiales EVXL con divisores de 1px y marcador de récord."""
        if width <= 1 or height <= 1:
            return

        canvas.delete("all")

        rank_maxes = self.result.rank_maxes
        if not rank_maxes:
            canvas.create_rectangle(0, 0, width, height, fill=COLORS["border_control"], outline="")
            return

        min_score = 0
        max_score = rank_maxes[-1] * 1.05
        score_span = max(1.0, max_score - min_score)

        ranks_palette = [r.get("color", COLORS["accent"]) for r in self.result.ranks_list if "color" in r]
        if not ranks_palette:
            ranks_palette = [
                "#CBD9E6", "#CAB148", "#2FCFC2", "#B9F2FF",
                "#EC44CA", "#FFD700", "#7900FF", "#FF2262", "#C74375"
            ]

        prev_x = 0
        for i, threshold in enumerate(rank_maxes):
            seg_x = int(((threshold - min_score) / score_span) * width)
            color = ranks_palette[i % len(ranks_palette)]
            canvas.create_rectangle(prev_x, 0, seg_x, height, fill=color, outline="")
            if prev_x > 0:
                canvas.create_line(prev_x, 0, prev_x, height, fill=COLORS["bg_canvas"], width=1)
            prev_x = seg_x

        if prev_x < width:
            canvas.create_rectangle(prev_x, 0, width, height, fill=ranks_palette[-1], outline="")
            if prev_x > 0:
                canvas.create_line(prev_x, 0, prev_x, height, fill=COLORS["bg_canvas"], width=1)

        cur_x = int(((self.result.new_score - min_score) / score_span) * width)
        cur_x = max(2, min(width - 3, cur_x))

        canvas.create_rectangle(
            cur_x - 2, 0, cur_x + 2, height,
            fill="#FFFFFF", outline=COLORS["bg_canvas"]
        )
