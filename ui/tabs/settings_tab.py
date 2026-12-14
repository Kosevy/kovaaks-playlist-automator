from typing import Optional, Callable, Dict, Any, List
import customtkinter as ctk

from core.i18n import t, get_i18n
from ui.icons import get_icon
from ui.theme import (
    COLORS,
    RADII,
    ui_font,
    mono_font,
    create_divider,
    bind_focus_ring,
)


class SettingsTab(ctk.CTkFrame):
    """
    Vista de Ajustes y Superposiciones (Scrollable).
    Agrupa preferencias de sensibilidad/portapapeles, posicionamiento HUD
    y vista previa en vivo en superficies limpias sin recortes verticales.
    Garantiza que get_values() devuelva exclusivamente claves canónicas.
    """

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        monitor_names: Optional[List[str]] = None,
        on_language_changed: Optional[Callable[[str], None]] = None,
        on_reset_pos_clicked: Optional[Callable[[], None]] = None,
        on_test_sens_clicked: Optional[Callable[[], None]] = None,
        on_test_highscore_clicked: Optional[Callable[[], None]] = None,
        **kwargs
    ):
        super().__init__(parent, fg_color="transparent", **kwargs)

        self.monitor_names = monitor_names or ["Monitor 1 [1920x1080]"]
        self.on_language_changed = on_language_changed
        self.on_reset_pos_clicked = on_reset_pos_clicked
        self.on_test_sens_clicked = on_test_sens_clicked
        self.on_test_highscore_clicked = on_test_highscore_clicked

        self._build_ui()

    def _build_ui(self):
        # Contenedor desplazable para evitar cualquier recorte a 800x620 o DPI 125-150%
        self.scroll_frame = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=COLORS["border_control"],
            scrollbar_button_hover_color=COLORS["bg_hover"],
        )
        self.scroll_frame.pack(fill="both", expand=True)
        self.scroll_frame.grid_columnconfigure(0, weight=1)

        self.lbl_view_title = ctk.CTkLabel(
            self.scroll_frame,
            text=t("settings.view_title"),
            font=ui_font(18, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_view_title.grid(row=0, column=0, pady=(0, 12), sticky="w")

        # --- SUPERFICIE 1: Sensibilidad y Portapapeles ---
        clip_surface = ctk.CTkFrame(
            self.scroll_frame,
            corner_radius=RADII["surface"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        clip_surface.grid(row=1, column=0, padx=(0, 4), pady=(0, 12), sticky="ew")
        clip_surface.grid_columnconfigure(1, weight=1)

        self.lbl_sec_clipboard = ctk.CTkLabel(
            clip_surface,
            text=t("settings.section_clipboard"),
            font=ui_font(13, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_sec_clipboard.grid(row=0, column=0, columnspan=2, padx=16, pady=(12, 8), sticky="w")

        d1 = create_divider(clip_surface, pack=False)
        d1.grid(row=1, column=0, columnspan=2, sticky="ew")

        # Idioma
        self.lbl_lang = ctk.CTkLabel(
            clip_surface,
            text=t("settings.language_label"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"],
        )
        self.lbl_lang.grid(row=2, column=0, padx=(16, 12), pady=(12, 8), sticky="w")

        self.menu_language = ctk.CTkOptionMenu(
            clip_surface,
            values=["Español (ES)", "English (EN)"],
            width=180,
            height=30,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            button_color=COLORS["bg_hover"],
            button_hover_color=COLORS["border_control"],
            dropdown_fg_color=COLORS["bg_surface"],
            dropdown_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=ui_font(12),
            command=self._handle_lang_changed,
        )
        self.menu_language.grid(row=2, column=1, padx=(0, 16), pady=(12, 8), sticky="w")

        # Formato preferido al copiar
        self.lbl_format = ctk.CTkLabel(
            clip_surface,
            text=t("settings.copy_format_label"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"],
        )
        self.lbl_format.grid(row=3, column=0, padx=(16, 12), pady=8, sticky="w")

        self.segmented_copy_format = ctk.CTkSegmentedButton(
            clip_surface,
            values=[t("settings.format_cm360"), t("settings.format_ingame")],
            height=30,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_input"],
            selected_color=COLORS["accent_segment"],
            selected_hover_color=COLORS["accent_segment_hover"],
            unselected_color=COLORS["bg_input"],
            unselected_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=ui_font(12, "bold"),
        )
        self.segmented_copy_format.grid(row=3, column=1, padx=(0, 16), pady=8, sticky="w")

        # Switches de comportamiento
        self.switch_auto_copy = ctk.CTkSwitch(
            clip_surface,
            text=t("settings.auto_copy_switch"),
            font=ui_font(12),
            text_color=COLORS["text_primary"],
            progress_color=COLORS["accent"],
            button_color=COLORS["text_primary"],
            fg_color=COLORS["border_control"],
        )
        self.switch_auto_copy.grid(row=4, column=0, columnspan=2, padx=16, pady=8, sticky="w")

        self.switch_early_notify = ctk.CTkSwitch(
            clip_surface,
            text=t("settings.early_notify_switch"),
            font=ui_font(12),
            text_color=COLORS["text_primary"],
            progress_color=COLORS["accent"],
            button_color=COLORS["text_primary"],
            fg_color=COLORS["border_control"],
        )
        self.switch_early_notify.grid(row=5, column=0, columnspan=2, padx=16, pady=(8, 14), sticky="w")

        # --- SUPERFICIE 2: Posicionamiento y Temporizador HUD ---
        hud_surface = ctk.CTkFrame(
            self.scroll_frame,
            corner_radius=RADII["surface"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        hud_surface.grid(row=2, column=0, padx=(0, 4), pady=(0, 12), sticky="ew")
        hud_surface.grid_columnconfigure(0, weight=1, uniform="hud_cols")
        hud_surface.grid_columnconfigure(1, weight=1, uniform="hud_cols")

        self.lbl_sec_overlay = ctk.CTkLabel(
            hud_surface,
            text=t("settings.section_overlay"),
            font=ui_font(13, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_sec_overlay.grid(row=0, column=0, columnspan=2, padx=16, pady=(12, 8), sticky="w")

        d2 = create_divider(hud_surface, pack=False)
        d2.grid(row=1, column=0, columnspan=2, sticky="ew")

        # Monitor y Esquina en 2 columnas
        self.lbl_monitor = ctk.CTkLabel(
            hud_surface,
            text=t("settings.monitor_select_label"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self.lbl_monitor.grid(row=2, column=0, padx=(16, 8), pady=(12, 4), sticky="w")

        self.lbl_corner = ctk.CTkLabel(
            hud_surface,
            text=t("settings.corner_label"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self.lbl_corner.grid(row=2, column=1, padx=(8, 16), pady=(12, 4), sticky="w")

        self.menu_monitor = ctk.CTkOptionMenu(
            hud_surface,
            values=self.monitor_names,
            height=30,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            button_color=COLORS["bg_hover"],
            button_hover_color=COLORS["border_control"],
            dropdown_fg_color=COLORS["bg_surface"],
            dropdown_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=ui_font(12),
        )
        self.menu_monitor.grid(row=3, column=0, padx=(16, 8), pady=(0, 10), sticky="ew")

        self.menu_corner = ctk.CTkOptionMenu(
            hud_surface,
            values=[
                t("settings.corner_top_right"),
                t("settings.corner_top_left"),
                t("settings.corner_bottom_right"),
                t("settings.corner_bottom_left"),
            ],
            height=30,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            button_color=COLORS["bg_hover"],
            button_hover_color=COLORS["border_control"],
            dropdown_fg_color=COLORS["bg_surface"],
            dropdown_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=ui_font(12),
        )
        self.menu_corner.grid(row=3, column=1, padx=(8, 16), pady=(0, 10), sticky="ew")

        # Auto-cierre + segundos
        self.switch_auto_close = ctk.CTkSwitch(
            hud_surface,
            text=t("settings.auto_close_switch"),
            font=ui_font(12),
            text_color=COLORS["text_primary"],
            progress_color=COLORS["accent"],
            button_color=COLORS["text_primary"],
            fg_color=COLORS["border_control"],
            command=self._on_auto_close_toggle,
        )
        self.switch_auto_close.grid(row=4, column=0, columnspan=2, padx=16, pady=8, sticky="w")

        secs_row = ctk.CTkFrame(hud_surface, fg_color="transparent")
        secs_row.grid(row=5, column=0, columnspan=2, padx=16, pady=6, sticky="w")

        self.lbl_secs = ctk.CTkLabel(
            secs_row,
            text=t("settings.auto_close_secs_label"),
            font=ui_font(12),
            text_color=COLORS["text_secondary"],
        )
        self.lbl_secs.pack(side="left", padx=(0, 12))

        self.entry_auto_close_sec = ctk.CTkEntry(
            secs_row,
            width=64,
            height=30,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_input"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            placeholder_text="8",
            font=mono_font(12, "bold"),
        )
        self.entry_auto_close_sec.pack(side="left")
        bind_focus_ring(self.entry_auto_close_sec)

        # Recordar arrastre + Restablecer
        self.switch_remember_drag = ctk.CTkSwitch(
            hud_surface,
            text=t("settings.remember_drag_switch"),
            font=ui_font(12),
            text_color=COLORS["text_primary"],
            progress_color=COLORS["accent"],
            button_color=COLORS["text_primary"],
            fg_color=COLORS["border_control"],
        )
        self.switch_remember_drag.grid(row=6, column=0, columnspan=2, padx=16, pady=8, sticky="w")

        reset_box = ctk.CTkFrame(hud_surface, fg_color="transparent")
        reset_box.grid(row=7, column=0, columnspan=2, padx=16, pady=(6, 12), sticky="w")

        self.btn_reset_pos = ctk.CTkButton(
            reset_box,
            text=t("settings.btn_reset_pos"),
            image=get_icon("rotate_ccw", 14, COLORS["text_primary"]),
            compound="left",
            width=175,
            height=30,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_hover"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            font=ui_font(12, "bold"),
            cursor="hand2",
            command=self._handle_reset_pos,
        )
        self.btn_reset_pos.pack(side="left", padx=(0, 12))

        self.lbl_reset_status = ctk.CTkLabel(
            reset_box,
            text="",
            font=ui_font(11, "bold"),
            text_color=COLORS["success"],
        )
        self.lbl_reset_status.pack(side="left")

        d3 = create_divider(hud_surface, pack=False)
        d3.grid(row=8, column=0, columnspan=2, sticky="ew")

        # Notas operativas directas (sin tarjeta anidada ni emojis)
        self.lbl_drag_hint = ctk.CTkLabel(
            hud_surface,
            text=t("settings.drag_hint"),
            font=ui_font(11),
            text_color=COLORS["text_muted"],
            wraplength=580,
            justify="left",
            anchor="w",
        )
        self.lbl_drag_hint.grid(row=9, column=0, columnspan=2, padx=16, pady=(10, 4), sticky="w")

        self.lbl_fullscreen_tip = ctk.CTkLabel(
            hud_surface,
            text=t("settings.fullscreen_tip"),
            font=ui_font(11),
            text_color=COLORS["text_muted"],
            wraplength=580,
            justify="left",
            anchor="w",
        )
        self.lbl_fullscreen_tip.grid(row=10, column=0, columnspan=2, padx=16, pady=(0, 12), sticky="w")

        # --- SUPERFICIE 3: Vista Previa en Vivo ---
        test_surface = ctk.CTkFrame(
            self.scroll_frame,
            corner_radius=RADII["surface"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        test_surface.grid(row=3, column=0, padx=(0, 4), pady=(0, 8), sticky="ew")
        test_surface.grid_columnconfigure(0, weight=1)

        self.lbl_test_title = ctk.CTkLabel(
            test_surface,
            text=t("settings.test_section_title"),
            font=ui_font(13, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_test_title.grid(row=0, column=0, padx=16, pady=(12, 8), sticky="w")

        d4 = create_divider(test_surface, pack=False)
        d4.grid(row=1, column=0, sticky="ew")

        self.lbl_test_desc = ctk.CTkLabel(
            test_surface,
            text=t("settings.test_section_desc"),
            font=ui_font(12),
            text_color=COLORS["text_muted"],
            wraplength=580,
            justify="left",
            anchor="w",
        )
        self.lbl_test_desc.grid(row=2, column=0, padx=16, pady=(10, 10), sticky="w")

        btn_test_box = ctk.CTkFrame(test_surface, fg_color="transparent")
        btn_test_box.grid(row=3, column=0, padx=16, pady=(0, 14), sticky="w")

        self.btn_test_sens = ctk.CTkButton(
            btn_test_box,
            text=t("settings.test_sens_btn"),
            image=get_icon("layers", 14, COLORS["text_primary"]),
            compound="left",
            height=34,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_hover"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            font=ui_font(12, "bold"),
            cursor="hand2",
            command=self._handle_test_sens,
        )
        self.btn_test_sens.pack(side="left", padx=(0, 10))

        self.btn_test_high = ctk.CTkButton(
            btn_test_box,
            text=t("settings.test_high_btn"),
            image=get_icon("layers", 14, COLORS["text_primary"]),
            compound="left",
            height=34,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_hover"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            font=ui_font(12, "bold"),
            cursor="hand2",
            command=self._handle_test_highscore,
        )
        self.btn_test_high.pack(side="left")

    def _on_auto_close_toggle(self):
        is_on = self.switch_auto_close.get() == 1
        self.entry_auto_close_sec.configure(state="normal" if is_on else "disabled")

    def _handle_lang_changed(self, value: str):
        if self.on_language_changed:
            self.on_language_changed(value)

    def _handle_reset_pos(self):
        if self.on_reset_pos_clicked:
            self.on_reset_pos_clicked()

    def _handle_test_sens(self):
        if self.on_test_sens_clicked:
            self.on_test_sens_clicked()

    def _handle_test_highscore(self):
        if self.on_test_highscore_clicked:
            self.on_test_highscore_clicked()

    def _get_canonical_corner(self) -> str:
        """Traduce la selección visual de la esquina a su clave canónica."""
        cur = self.menu_corner.get()
        if cur == t("settings.corner_top_left"):
            return "top_left"
        elif cur == t("settings.corner_bottom_right"):
            return "bottom_right"
        elif cur == t("settings.corner_bottom_left"):
            return "bottom_left"
        return "top_right"

    def _get_canonical_monitor_index(self) -> int:
        """Extrae el índice numérico 0-based del monitor seleccionado."""
        mon_str = self.menu_monitor.get()
        if "Monitor " in mon_str:
            try:
                idx = int(mon_str.split("Monitor ")[1].split(" ")[0]) - 1
                return max(0, idx)
            except Exception:
                return 0
        return 0

    def get_values(self) -> Dict[str, Any]:
        """Devuelve un diccionario con todas las claves de configuración canónicas."""
        pref_fmt_key = "cm360" if self.segmented_copy_format.get() == t("settings.format_cm360") else "ingame"

        try:
            sec_val = max(1, int(self.entry_auto_close_sec.get().strip() or "8"))
        except ValueError:
            sec_val = 8

        return {
            "auto_copy_sens": self.switch_auto_copy.get() == 1,
            "preferred_copy_format": pref_fmt_key,
            "notify_early_transition": self.switch_early_notify.get() == 1,
            "auto_close_overlay": self.switch_auto_close.get() == 1,
            "auto_close_seconds": sec_val,
            "overlay_corner": self._get_canonical_corner(),
            "overlay_monitor": self._get_canonical_monitor_index(),
            "overlay_remember_drag": self.switch_remember_drag.get() == 1,
        }

    def load_values(self, config_data: Dict[str, Any]):
        """Carga los valores de configuración en los controles del formulario."""
        current_lang = get_i18n().language
        self.menu_language.set("English (EN)" if current_lang == "en" else "Español (ES)")

        auto_copy = config_data.get("auto_copy_sens", True)
        self.switch_auto_copy.select() if auto_copy else self.switch_auto_copy.deselect()

        pref_fmt = config_data.get("preferred_copy_format", "cm360")
        self.segmented_copy_format.set(
            t("settings.format_cm360") if pref_fmt == "cm360" else t("settings.format_ingame")
        )

        early_notify = config_data.get("notify_early_transition", True)
        self.switch_early_notify.select() if early_notify else self.switch_early_notify.deselect()

        auto_close = config_data.get("auto_close_overlay", False)
        if auto_close:
            self.switch_auto_close.select()
            self.entry_auto_close_sec.configure(state="normal")
        else:
            self.switch_auto_close.deselect()
            self.entry_auto_close_sec.configure(state="disabled")

        secs = str(config_data.get("auto_close_seconds", 8))
        self.entry_auto_close_sec.delete(0, "end")
        self.entry_auto_close_sec.insert(0, secs)

        saved_corner = config_data.get("overlay_corner", "top_right")
        self.update_corner_menu(saved_corner)

        saved_mon_idx = int(config_data.get("overlay_monitor", 0))
        self.update_monitor_menu(self.monitor_names, saved_mon_idx)

        rem_drag = config_data.get("overlay_remember_drag", True)
        self.switch_remember_drag.select() if rem_drag else self.switch_remember_drag.deselect()

    def update_corner_menu(self, corner_key: str):
        """Sincroniza la selección visual del menú de esquinas según la clave canónica."""
        mapping = {
            "top_right": t("settings.corner_top_right"),
            "top_left": t("settings.corner_top_left"),
            "bottom_right": t("settings.corner_bottom_right"),
            "bottom_left": t("settings.corner_bottom_left"),
        }
        self.menu_corner.set(mapping.get(corner_key, t("settings.corner_top_right")))

    def update_monitor_menu(self, monitor_names: List[str], selected_idx: int = 0):
        """Actualiza la lista y selección del menú de monitores disponibles."""
        self.monitor_names = monitor_names
        self.menu_monitor.configure(values=monitor_names)
        if 0 <= selected_idx < len(monitor_names):
            self.menu_monitor.set(monitor_names[selected_idx])
        elif monitor_names:
            self.menu_monitor.set(monitor_names[0])

    def show_reset_confirmation(self, message: str):
        """Muestra una confirmación temporal de restablecimiento de coordenadas."""
        self.lbl_reset_status.configure(text=message, text_color=COLORS["success"])

        def clear_msg():
            if self.winfo_exists() and self.lbl_reset_status.winfo_exists():
                self.lbl_reset_status.configure(text="")

        self.after(2000, clear_msg)

    def retranslate(self, saved_corner: str = "top_right", preferred_copy_format: str = "cm360"):
        """Actualiza todos los textos de la vista según el idioma activo."""
        self.lbl_view_title.configure(text=t("settings.view_title"))
        self.lbl_sec_clipboard.configure(text=t("settings.section_clipboard"))
        self.lbl_sec_overlay.configure(text=t("settings.section_overlay"))

        self.lbl_lang.configure(text=t("settings.language_label"))
        current_lang = get_i18n().language
        self.menu_language.set("English (EN)" if current_lang == "en" else "Español (ES)")

        self.switch_auto_copy.configure(text=t("settings.auto_copy_switch"))
        self.lbl_format.configure(text=t("settings.copy_format_label"))
        self.segmented_copy_format.configure(values=[t("settings.format_cm360"), t("settings.format_ingame")])
        self.segmented_copy_format.set(
            t("settings.format_ingame") if preferred_copy_format == "ingame" else t("settings.format_cm360")
        )

        self.switch_early_notify.configure(text=t("settings.early_notify_switch"))
        self.switch_auto_close.configure(text=t("settings.auto_close_switch"))
        self.lbl_secs.configure(text=t("settings.auto_close_secs_label"))
        self.lbl_monitor.configure(text=t("settings.monitor_select_label"))

        self.lbl_corner.configure(text=t("settings.corner_label"))
        corner_opts = [
            t("settings.corner_top_right"),
            t("settings.corner_top_left"),
            t("settings.corner_bottom_right"),
            t("settings.corner_bottom_left"),
        ]
        self.menu_corner.configure(values=corner_opts)
        self.update_corner_menu(saved_corner)

        self.switch_remember_drag.configure(text=t("settings.remember_drag_switch"))
        self.btn_reset_pos.configure(text=t("settings.btn_reset_pos"))
        self.lbl_drag_hint.configure(text=t("settings.drag_hint"))
        self.lbl_fullscreen_tip.configure(text=t("settings.fullscreen_tip"))

        self.lbl_test_title.configure(text=t("settings.test_section_title"))
        self.lbl_test_desc.configure(text=t("settings.test_section_desc"))
        self.btn_test_sens.configure(text=t("settings.test_sens_btn"))
        self.btn_test_high.configure(text=t("settings.test_high_btn"))
