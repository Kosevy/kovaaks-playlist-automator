import tkinter as tk
from typing import Optional, Callable, List
import customtkinter as ctk

from core.i18n import t
from ui.icons import get_icon
from ui.theme import (
    COLORS,
    RADII,
    ui_font,
    mono_font,
    create_divider,
    write_readonly_textbox,
)


class MonitorTab(ctk.CTkFrame):
    """
    Vista de Monitoreo de Sesión en Vivo.
    Muestra indicadores geométricos del proceso KovaaK's y estado del monitor,
    tarjeta de telemetría activa con 5 segmentos discretos de repeticiones,
    lectura tabular de sensibilidad y stream de eventos de solo lectura.
    """

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        on_toggle_monitor_clicked: Optional[Callable[[], None]] = None,
        on_sync_bench_clicked: Optional[Callable[[], None]] = None,
        on_copy_active_sens: Optional[Callable[[], None]] = None,
        **kwargs
    ):
        super().__init__(parent, fg_color="transparent", **kwargs)

        self.on_toggle_monitor_clicked = on_toggle_monitor_clicked
        self.on_sync_bench_clicked = on_sync_bench_clicked
        self.on_copy_active_sens = on_copy_active_sens

        self._current_reps = 0
        self._target_reps = 5
        self._current_scenario_name: Optional[str] = None
        self.rep_pips: List[ctk.CTkFrame] = []

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_ui()

    def _create_dot(self, parent: ctk.CTkFrame, color: str) -> tuple[tk.Canvas, int]:
        canvas = tk.Canvas(
            parent,
            width=10,
            height=10,
            bg=COLORS["bg_surface"],
            highlightthickness=0,
        )
        oval_id = canvas.create_oval(1, 1, 9, 9, fill=color, outline="")
        return canvas, oval_id

    def _build_ui(self):
        # Row 0: Título + acciones directas
        header_row = ctk.CTkFrame(self, fg_color="transparent")
        header_row.grid(row=0, column=0, pady=(0, 12), sticky="ew")
        header_row.grid_columnconfigure(0, weight=1)

        self.lbl_view_title = ctk.CTkLabel(
            header_row,
            text=t("monitor.view_title"),
            font=ui_font(18, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_view_title.grid(row=0, column=0, sticky="w")

        btn_box = ctk.CTkFrame(header_row, fg_color="transparent")
        btn_box.grid(row=0, column=1, sticky="e")

        self.btn_toggle_monitor = ctk.CTkButton(
            btn_box,
            text=t("monitor.btn_pause"),
            image=get_icon("pause", 14, COLORS["text_primary"]),
            compound="left",
            width=142,
            height=32,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_hover"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            font=ui_font(12, "bold"),
            cursor="hand2",
            command=self._handle_toggle_monitor,
        )
        self.btn_toggle_monitor.pack(side="left", padx=(0, 8))

        self.btn_sync_bench = ctk.CTkButton(
            btn_box,
            text=t("monitor.btn_sync"),
            image=get_icon("refresh", 14, COLORS["text_primary"]),
            compound="left",
            width=148,
            height=32,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_hover"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            font=ui_font(12, "bold"),
            cursor="hand2",
            command=self._handle_sync_bench,
        )
        self.btn_sync_bench.pack(side="left")

        # Row 1: Superficie Única de Telemetría Activa (sin tarjetas anidadas)
        session_surface = ctk.CTkFrame(
            self,
            corner_radius=RADII["surface"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        session_surface.grid(row=1, column=0, pady=(0, 12), sticky="ew")
        session_surface.grid_columnconfigure(0, weight=1)

        # Franja superior de estado del proceso y listener
        status_strip = ctk.CTkFrame(session_surface, fg_color="transparent")
        status_strip.grid(row=0, column=0, padx=16, pady=(12, 10), sticky="ew")

        self.game_dot_canvas, self._game_dot_id = self._create_dot(status_strip, COLORS["text_muted"])
        self.game_dot_canvas.pack(side="left", padx=(0, 8))

        self.lbl_game_status = ctk.CTkLabel(
            status_strip,
            text=t("monitor.game_not_found"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_muted"],
        )
        self.lbl_game_status.pack(side="left", padx=(0, 24))

        self.mon_dot_canvas, self._mon_dot_id = self._create_dot(status_strip, COLORS["success"])
        self.mon_dot_canvas.pack(side="left", padx=(0, 8))

        self.lbl_monitor_state = ctk.CTkLabel(
            status_strip,
            text=t("monitor.state_active"),
            font=ui_font(12, "bold"),
            text_color=COLORS["success"],
        )
        self.lbl_monitor_state.pack(side="left")

        d1 = create_divider(session_surface, pack=False)
        d1.grid(row=1, column=0, sticky="ew")

        # Bloque central: Escenario Activo vs Sensibilidad Recomendada
        telemetry_row = ctk.CTkFrame(session_surface, fg_color="transparent")
        telemetry_row.grid(row=2, column=0, padx=16, pady=14, sticky="ew")
        telemetry_row.grid_columnconfigure(0, weight=1)

        left_col = ctk.CTkFrame(telemetry_row, fg_color="transparent")
        left_col.grid(row=0, column=0, padx=(0, 16), sticky="nw")

        self.lbl_s_title = ctk.CTkLabel(
            left_col,
            text=t("monitor.active_scenario_title"),
            font=ui_font(11),
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.lbl_s_title.pack(anchor="w", pady=(0, 3))

        self.lbl_active_scenario = ctk.CTkLabel(
            left_col,
            text=t("monitor.no_active_scenario"),
            font=ui_font(16, "bold"),
            text_color=COLORS["text_primary"],
            wraplength=420,
            justify="left",
            anchor="w",
        )
        self.lbl_active_scenario.pack(anchor="w")

        right_col = ctk.CTkFrame(telemetry_row, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="ne")

        self.lbl_sens_title = ctk.CTkLabel(
            right_col,
            text=t("monitor.sens_title"),
            font=ui_font(11),
            text_color=COLORS["text_muted"],
            anchor="e",
        )
        self.lbl_sens_title.pack(anchor="e", pady=(0, 3))

        sens_val_row = ctk.CTkFrame(right_col, fg_color="transparent")
        sens_val_row.pack(anchor="e")

        self.lbl_active_sens = ctk.CTkLabel(
            sens_val_row,
            text="N/A",
            font=mono_font(14, "bold"),
            text_color=COLORS["accent"],
            anchor="e",
        )
        self.lbl_active_sens.pack(side="left")

        if self.on_copy_active_sens is not None:
            self.btn_copy_sens = ctk.CTkButton(
                sens_val_row,
                text=t("generator.copy_short"),
                image=get_icon("copy", 13, COLORS["text_primary"]),
                compound="left",
                width=74,
                height=26,
                corner_radius=5,
                fg_color=COLORS["bg_elevated"],
                hover_color=COLORS["bg_hover"],
                border_width=1,
                border_color=COLORS["border_control"],
                text_color=COLORS["text_primary"],
                font=ui_font(11, "bold"),
                cursor="hand2",
                command=self._handle_copy_sens,
            )
            self.btn_copy_sens.pack(side="left", padx=(8, 0))
        else:
            self.btn_copy_sens = None

        d2 = create_divider(session_surface, pack=False)
        d2.grid(row=3, column=0, sticky="ew")

        # Franja inferior: Repeticiones + 5 pips discretos
        reps_row = ctk.CTkFrame(session_surface, fg_color="transparent")
        reps_row.grid(row=4, column=0, padx=16, pady=(10, 14), sticky="ew")
        reps_row.grid_columnconfigure(1, weight=1)

        self.lbl_r_title = ctk.CTkLabel(
            reps_row,
            text=t("monitor.reps_title"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"],
        )
        self.lbl_r_title.grid(row=0, column=0, padx=(0, 12), sticky="w")

        pips_box = ctk.CTkFrame(reps_row, fg_color="transparent")
        pips_box.grid(row=0, column=1, sticky="w")

        self.rep_pips = []
        for idx in range(self._target_reps):
            pip = ctk.CTkFrame(
                pips_box,
                width=42,
                height=8,
                corner_radius=3,
                fg_color=COLORS["bg_elevated"],
            )
            pip.pack(side="left", padx=(0 if idx == 0 else 5, 0))
            self.rep_pips.append(pip)

        self.lbl_active_reps = ctk.CTkLabel(
            reps_row,
            text=t("monitor.reps_count", current=0, target=5),
            font=mono_font(12, "bold"),
            text_color=COLORS["text_primary"],
        )
        self.lbl_active_reps.grid(row=0, column=2, sticky="e")

        # Row 2: Stream de Eventos en Tiempo Real (Solo lectura)
        feed_surface = ctk.CTkFrame(
            self,
            corner_radius=RADII["surface"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        feed_surface.grid(row=2, column=0, sticky="nsew")
        feed_surface.grid_columnconfigure(0, weight=1)
        feed_surface.grid_rowconfigure(2, weight=1)

        feed_header = ctk.CTkFrame(feed_surface, fg_color="transparent")
        feed_header.grid(row=0, column=0, padx=16, pady=(10, 8), sticky="ew")

        self.lbl_feed = ctk.CTkLabel(
            feed_header,
            text=t("monitor.feed_title"),
            font=ui_font(13, "bold"),
            text_color=COLORS["text_primary"],
        )
        self.lbl_feed.pack(side="left")

        feed_div = create_divider(feed_surface, pack=False)
        feed_div.grid(row=1, column=0, sticky="ew")

        self.textbox_monitor_log = ctk.CTkTextbox(
            feed_surface,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_input"],
            text_color=COLORS["text_secondary"],
            border_width=0,
            font=mono_font(11),
            wrap="word",
            state="disabled",
        )
        self.textbox_monitor_log.grid(row=2, column=0, padx=12, pady=(8, 12), sticky="nsew")

    def _update_rep_pips(self, rep_number: int, target: int):
        fill_color = COLORS["success"] if rep_number >= target else COLORS["accent"]
        for idx, pip in enumerate(self.rep_pips):
            color = fill_color if idx < rep_number else COLORS["bg_elevated"]
            pip.configure(fg_color=color)

    def _handle_toggle_monitor(self):
        if self.on_toggle_monitor_clicked:
            self.on_toggle_monitor_clicked()

    def _handle_sync_bench(self):
        if self.on_sync_bench_clicked:
            self.on_sync_bench_clicked()

    def _handle_copy_sens(self):
        if self.on_copy_active_sens:
            self.on_copy_active_sens()

    def retranslate(self, is_monitoring: bool, is_game_running: bool, current_scenario: Optional[str] = None):
        """Actualiza todos los textos de la vista según el idioma activo."""
        self.lbl_view_title.configure(text=t("monitor.view_title"))
        self.lbl_s_title.configure(text=t("monitor.active_scenario_title"))
        self.lbl_r_title.configure(text=t("monitor.reps_title"))
        self.lbl_sens_title.configure(text=t("monitor.sens_title"))
        self.lbl_feed.configure(text=t("monitor.feed_title"))
        self.btn_sync_bench.configure(text=t("monitor.btn_sync"))
        if self.btn_copy_sens is not None:
            self.btn_copy_sens.configure(text=t("generator.copy_short"))

        self.update_monitor_state(is_monitoring)
        self.update_game_status(is_game_running)

        if not current_scenario:
            self.lbl_active_scenario.configure(text=t("monitor.no_active_scenario"))
        self.lbl_active_reps.configure(
            text=t("monitor.reps_count", current=self._current_reps, target=self._target_reps)
        )

    def update_game_status(self, is_running: bool):
        """Actualiza el indicador geométrico y texto del proceso KovaaK's."""
        game_text = t("monitor.game_running") if is_running else t("monitor.game_not_found")
        game_color = COLORS["success"] if is_running else COLORS["text_muted"]
        self.game_dot_canvas.itemconfig(self._game_dot_id, fill=game_color)
        self.lbl_game_status.configure(text=game_text, text_color=game_color)

    def update_monitor_state(self, is_monitoring: bool):
        """Actualiza el indicador de estado y botón de pausa/inicio del monitor."""
        state_text = t("monitor.state_active") if is_monitoring else t("monitor.state_paused")
        state_color = COLORS["success"] if is_monitoring else COLORS["text_muted"]
        btn_text = t("monitor.btn_pause") if is_monitoring else t("monitor.btn_resume")

        self.mon_dot_canvas.itemconfig(self._mon_dot_id, fill=state_color)
        self.lbl_monitor_state.configure(text=state_text, text_color=state_color)

        if is_monitoring:
            self.btn_toggle_monitor.configure(
                text=btn_text,
                image=get_icon("pause", 14, COLORS["text_primary"]),
                fg_color=COLORS["bg_elevated"],
                hover_color=COLORS["bg_hover"],
                border_color=COLORS["border_control"],
                text_color=COLORS["text_primary"],
            )
        else:
            self.btn_toggle_monitor.configure(
                text=btn_text,
                image=get_icon("play", 14, COLORS["accent_ink"]),
                fg_color=COLORS["accent"],
                hover_color=COLORS["accent_hover"],
                border_color=COLORS["accent"],
                text_color=COLORS["accent_ink"],
            )

    def update_rep_progress(self, rep_number: int, target: int = 5):
        """Actualiza los 5 pips discretos y contador tabular de repeticiones."""
        self._current_reps = rep_number
        self._target_reps = target
        self.lbl_active_reps.configure(text=t("monitor.reps_count", current=rep_number, target=target))
        self._update_rep_pips(rep_number, target)

    def update_active_scenario(
        self,
        scenario_name: Optional[str],
        sens_text: Optional[str] = None,
        reps: int = 0,
        target_reps: int = 5,
    ):
        """Actualiza la tarjeta de telemetría de la sesión activa."""
        self._current_scenario_name = scenario_name
        self._current_reps = reps
        self._target_reps = target_reps

        if scenario_name:
            self.lbl_active_scenario.configure(text=scenario_name)
        else:
            self.lbl_active_scenario.configure(text=t("monitor.no_active_scenario"))

        if sens_text is not None:
            self.lbl_active_sens.configure(text=sens_text)

        self.lbl_active_reps.configure(text=t("monitor.reps_count", current=reps, target=target_reps))
        self._update_rep_pips(reps, target_reps)

    def append_log(self, text: str):
        """Agrega texto al stream de eventos en modo solo lectura."""
        write_readonly_textbox(self.textbox_monitor_log, text, clear=False)
