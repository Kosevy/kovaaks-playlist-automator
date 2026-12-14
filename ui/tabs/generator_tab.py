from typing import Optional, Callable, Dict, Any, List
import customtkinter as ctk

from core.i18n import t
from ui.icons import get_icon
from ui.theme import (
    COLORS,
    RADII,
    ui_font,
    mono_font,
    create_divider,
    bind_focus_ring,
    write_readonly_textbox,
    truncate_text,
)


class GeneratorTab(ctk.CTkFrame):
    """
    Vista principal de generación de playlists de debilidades.
    Combina formulario compacto, tabla estructurada de los 5 escenarios
    seleccionados con copia individual y registro de actividad de solo lectura.
    """

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        on_browse_clicked: Optional[Callable[[], None]] = None,
        on_generate_clicked: Optional[Callable[[], None]] = None,
        on_open_folder_clicked: Optional[Callable[[], None]] = None,
        on_copy_value: Optional[Callable[[str], None]] = None,
        **kwargs
    ):
        super().__init__(parent, fg_color="transparent", **kwargs)

        self.on_browse_clicked = on_browse_clicked
        self.on_generate_clicked = on_generate_clicked
        self.on_open_folder_clicked = on_open_folder_clicked
        self.on_copy_value = on_copy_value

        self._is_processing = False
        self._last_scenarios: List[Dict[str, Any]] = []
        self._scenario_copy_buttons: List[ctk.CTkButton] = []

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._build_ui()

    def _build_ui(self):
        # Título directo de la vista (sin kicker ni subtítulo decorativo)
        self.lbl_view_title = ctk.CTkLabel(
            self,
            text=t("generator.view_title"),
            font=ui_font(18, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_view_title.grid(row=0, column=0, pady=(0, 8), sticky="w")

        # 1. Superficie de Formulario (nivel único sobre bg_canvas)
        form_surface = ctk.CTkFrame(
            self,
            corner_radius=RADII["surface"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        form_surface.grid(row=1, column=0, pady=(0, 10), sticky="ew")
        form_surface.grid_columnconfigure(0, weight=1, uniform="form_cols")
        form_surface.grid_columnconfigure(1, weight=1, uniform="form_cols")

        # Fila 0-1: Steam ID & Benchmark ID en dos columnas
        self.steam_label = ctk.CTkLabel(
            form_surface,
            text=t("generator.steam_label"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self.steam_label.grid(row=0, column=0, padx=(16, 8), pady=(10, 3), sticky="w")

        self.bench_label = ctk.CTkLabel(
            form_surface,
            text=t("generator.bench_label"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self.bench_label.grid(row=0, column=1, padx=(8, 16), pady=(10, 3), sticky="w")

        self.entry_steam = ctk.CTkEntry(
            form_surface,
            height=32,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_input"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            placeholder_text=t("generator.steam_placeholder"),
            placeholder_text_color=COLORS["text_muted"],
            font=ui_font(12),
        )
        self.entry_steam.grid(row=1, column=0, padx=(16, 8), pady=(0, 8), sticky="ew")
        bind_focus_ring(self.entry_steam)

        self.entry_benchmark = ctk.CTkEntry(
            form_surface,
            height=32,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_input"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            placeholder_text=t("generator.bench_placeholder"),
            placeholder_text_color=COLORS["text_muted"],
            font=ui_font(12),
        )
        self.entry_benchmark.grid(row=1, column=1, padx=(8, 16), pady=(0, 8), sticky="ew")
        bind_focus_ring(self.entry_benchmark)

        # Fila 2-3: Directorio de Playlists + Botón Explorar
        self.dir_label = ctk.CTkLabel(
            form_surface,
            text=t("generator.dir_label"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self.dir_label.grid(row=2, column=0, columnspan=2, padx=16, pady=(0, 3), sticky="w")

        dir_row = ctk.CTkFrame(form_surface, fg_color="transparent")
        dir_row.grid(row=3, column=0, columnspan=2, padx=16, pady=(0, 8), sticky="ew")
        dir_row.grid_columnconfigure(0, weight=1)

        self.entry_dir = ctk.CTkEntry(
            dir_row,
            height=32,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_input"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            placeholder_text=t("generator.dir_placeholder"),
            placeholder_text_color=COLORS["text_muted"],
            font=mono_font(11),
        )
        self.entry_dir.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        bind_focus_ring(self.entry_dir)

        self.btn_browse = ctk.CTkButton(
            dir_row,
            text=t("generator.browse_btn"),
            image=get_icon("folder", 14, COLORS["text_primary"]),
            compound="left",
            width=102,
            height=32,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_hover"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            font=ui_font(12, "bold"),
            cursor="hand2",
            command=self._handle_browse,
        )
        self.btn_browse.grid(row=0, column=1, sticky="e")

        # Fila 4-5: Nombre de Playlist + Acción Primaria
        self.name_label = ctk.CTkLabel(
            form_surface,
            text=t("generator.name_label"),
            font=ui_font(12, "bold"),
            text_color=COLORS["text_secondary"],
            anchor="w",
        )
        self.name_label.grid(row=4, column=0, padx=(16, 8), pady=(0, 3), sticky="w")

        action_row = ctk.CTkFrame(form_surface, fg_color="transparent")
        action_row.grid(row=5, column=0, columnspan=2, padx=16, pady=(0, 4), sticky="ew")
        action_row.grid_columnconfigure(0, weight=1)
        action_row.grid_columnconfigure(1, weight=1)

        self.entry_name = ctk.CTkEntry(
            action_row,
            height=34,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_input"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_primary"],
            placeholder_text=t("generator.name_placeholder"),
            placeholder_text_color=COLORS["text_muted"],
            font=ui_font(12),
        )
        self.entry_name.grid(row=0, column=0, padx=(0, 8), sticky="ew")
        bind_focus_ring(self.entry_name)

        self.btn_generate = ctk.CTkButton(
            action_row,
            text=t("generator.generate_btn"),
            image=get_icon("target", 15, COLORS["accent_ink"]),
            compound="left",
            height=34,
            corner_radius=RADII["control"],
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color=COLORS["accent_ink"],
            font=ui_font(13, "bold"),
            cursor="hand2",
            command=self._handle_generate,
        )
        self.btn_generate.grid(row=0, column=1, padx=(8, 0), sticky="ew")

        self.lbl_status = ctk.CTkLabel(
            form_surface,
            text=t("generator.ready_status"),
            font=ui_font(11),
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.lbl_status.grid(row=6, column=0, columnspan=2, padx=16, pady=(0, 10), sticky="w")

        # 2. Superficie de Escenarios Seleccionados (Top 5 Debilidades)
        results_surface = ctk.CTkFrame(
            self,
            corner_radius=RADII["surface"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        results_surface.grid(row=2, column=0, pady=(0, 10), sticky="nsew")
        results_surface.grid_columnconfigure(0, weight=1)
        results_surface.grid_rowconfigure(2, weight=1)

        results_header = ctk.CTkFrame(results_surface, fg_color="transparent")
        results_header.grid(row=0, column=0, padx=16, pady=(8, 6), sticky="ew")

        self.lbl_results_title = ctk.CTkLabel(
            results_header,
            text=t("generator.results_title"),
            font=ui_font(13, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_results_title.pack(side="left")

        results_div = create_divider(results_surface, pack=False)
        results_div.grid(row=1, column=0, sticky="ew")

        self.scenarios_container = ctk.CTkScrollableFrame(
            results_surface,
            height=120,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=COLORS["border_control"],
            scrollbar_button_hover_color=COLORS["bg_hover"],
        )
        self.scenarios_container.grid(row=2, column=0, padx=10, pady=(4, 8), sticky="nsew")
        self.scenarios_container.grid_columnconfigure(0, weight=1)

        self._render_empty_scenarios()

        # 3. Superficie de Registro de Actividad (Solo lectura)
        log_surface = ctk.CTkFrame(
            self,
            corner_radius=RADII["surface"],
            fg_color=COLORS["bg_surface"],
            border_width=1,
            border_color=COLORS["border_subtle"],
        )
        log_surface.grid(row=3, column=0, sticky="ew")
        log_surface.grid_columnconfigure(0, weight=1)

        top_output_bar = ctk.CTkFrame(log_surface, fg_color="transparent")
        top_output_bar.grid(row=0, column=0, padx=16, pady=(8, 6), sticky="ew")
        top_output_bar.grid_columnconfigure(0, weight=1)

        self.lbl_console = ctk.CTkLabel(
            top_output_bar,
            text=t("generator.console_title"),
            font=ui_font(13, "bold"),
            text_color=COLORS["text_primary"],
        )
        self.lbl_console.grid(row=0, column=0, sticky="w")

        self.btn_open_folder = ctk.CTkButton(
            top_output_bar,
            text=t("generator.open_folder_btn"),
            image=get_icon("folder", 13, COLORS["text_secondary"]),
            compound="left",
            width=112,
            height=26,
            corner_radius=5,
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_hover"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_secondary"],
            font=ui_font(11, "bold"),
            cursor="hand2",
            command=self._handle_open_folder,
        )
        self.btn_open_folder.grid(row=0, column=1, padx=(0, 6), sticky="e")

        self.btn_clear = ctk.CTkButton(
            top_output_bar,
            text=t("generator.clear_btn"),
            image=get_icon("trash", 13, COLORS["text_secondary"]),
            compound="left",
            width=82,
            height=26,
            corner_radius=5,
            fg_color=COLORS["bg_elevated"],
            hover_color=COLORS["bg_hover"],
            border_width=1,
            border_color=COLORS["border_control"],
            text_color=COLORS["text_secondary"],
            font=ui_font(11, "bold"),
            cursor="hand2",
            command=self.clear_log,
        )
        self.btn_clear.grid(row=0, column=2, sticky="e")

        log_div = create_divider(log_surface, pack=False)
        log_div.grid(row=1, column=0, sticky="ew")

        self.textbox_output = ctk.CTkTextbox(
            log_surface,
            height=84,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_input"],
            text_color=COLORS["text_secondary"],
            border_width=0,
            font=mono_font(11),
            wrap="word",
            state="disabled",
        )
        self.textbox_output.grid(row=2, column=0, padx=12, pady=(6, 10), sticky="ew")

    def _clear_scenarios_container(self):
        self._scenario_copy_buttons.clear()
        for child in self.scenarios_container.winfo_children():
            child.destroy()

    def _render_empty_scenarios(self):
        self._clear_scenarios_container()
        self.lbl_empty_results = ctk.CTkLabel(
            self.scenarios_container,
            text=t("generator.results_empty"),
            font=ui_font(12),
            text_color=COLORS["text_muted"],
            wraplength=560,
            justify="left",
            anchor="w",
        )
        self.lbl_empty_results.pack(fill="x", pady=16)

    def render_scenarios(
        self,
        scenarios: List[Dict[str, Any]],
        on_copy_value: Optional[Callable[[str], None]] = None,
    ):
        """Renderiza los 5 escenarios seleccionados con su puntaje continuo y sensibilidad."""
        self._last_scenarios = list(scenarios) if scenarios else []
        if on_copy_value is not None:
            self.on_copy_value = on_copy_value

        if not self._last_scenarios:
            self._render_empty_scenarios()
            return

        self._clear_scenarios_container()

        for idx, sc in enumerate(self._last_scenarios, start=1):
            if idx > 1:
                create_divider(self.scenarios_container, pady=1)

            row_frame = ctk.CTkFrame(self.scenarios_container, fg_color="transparent")
            row_frame.pack(fill="x", pady=2)
            row_frame.grid_columnconfigure(1, weight=1)

            lbl_idx = ctk.CTkLabel(
                row_frame,
                text=f"#{idx}",
                width=26,
                font=mono_font(12, "bold"),
                text_color=COLORS["text_muted"],
                anchor="w",
            )
            lbl_idx.grid(row=0, column=0, padx=(0, 8), sticky="w")

            lbl_name = ctk.CTkLabel(
                row_frame,
                text=truncate_text(sc.get("name", ""), 42),
                font=ui_font(12, "bold"),
                text_color=COLORS["text_primary"],
                anchor="w",
            )
            lbl_name.grid(row=0, column=1, padx=(0, 12), sticky="w")

            cont_score = sc.get("continuous_score", 0.0)
            rank_label = sc.get("sens_rank") or "Fuchsia"
            lbl_score = ctk.CTkLabel(
                row_frame,
                text=f"{cont_score:.2f} · {rank_label}",
                font=mono_font(11),
                text_color=COLORS["text_secondary"],
                anchor="e",
            )
            lbl_score.grid(row=0, column=2, padx=(0, 14), sticky="e")

            sens_val = sc.get("sens_value")
            sens_text = f"{sens_val} cm/360" if sens_val is not None else "N/A"
            lbl_sens = ctk.CTkLabel(
                row_frame,
                text=sens_text,
                width=96,
                font=mono_font(12, "bold"),
                text_color=COLORS["accent"] if sens_val is not None else COLORS["text_muted"],
                anchor="e",
            )
            lbl_sens.grid(row=0, column=3, padx=(0, 10), sticky="e")

            btn_copy = ctk.CTkButton(
                row_frame,
                text=t("generator.copy_short"),
                image=get_icon("copy", 13, COLORS["text_primary"] if sens_val is not None else COLORS["text_muted"]),
                compound="left",
                width=78,
                height=28,
                corner_radius=5,
                fg_color=COLORS["bg_elevated"],
                hover_color=COLORS["bg_hover"],
                border_width=1,
                border_color=COLORS["border_control"],
                text_color=COLORS["text_primary"],
                font=ui_font(11, "bold"),
                state="normal" if sens_val is not None else "disabled",
                cursor="hand2" if sens_val is not None else "arrow",
            )
            if sens_val is not None:
                btn_copy.configure(
                    command=lambda val=str(sens_val), b=btn_copy: self._handle_row_copy(val, b)
                )
            btn_copy.grid(row=0, column=4, sticky="e")
            self._scenario_copy_buttons.append(btn_copy)

    def _handle_row_copy(self, value_text: str, button: ctk.CTkButton):
        if self.on_copy_value:
            self.on_copy_value(value_text)
        else:
            try:
                self.clipboard_clear()
                self.clipboard_append(value_text)
                self.update()
            except Exception:
                pass

        if button.winfo_exists():
            button.configure(
                text=t("generator.copied_short"),
                image=get_icon("check", 13, COLORS["success_ink"]),
                fg_color=COLORS["success"],
                border_color=COLORS["success"],
                text_color=COLORS["success_ink"],
            )

            def reset_btn():
                if self.winfo_exists() and button.winfo_exists():
                    button.configure(
                        text=t("generator.copy_short"),
                        image=get_icon("copy", 13, COLORS["text_primary"]),
                        fg_color=COLORS["bg_elevated"],
                        border_color=COLORS["border_control"],
                        text_color=COLORS["text_primary"],
                    )

            self.after(1500, reset_btn)

    def _handle_browse(self):
        if self.on_browse_clicked:
            self.on_browse_clicked()

    def _handle_generate(self):
        if self.on_generate_clicked:
            self.on_generate_clicked()

    def _handle_open_folder(self):
        if self.on_open_folder_clicked:
            self.on_open_folder_clicked()

    def retranslate(self):
        """Actualiza todos los textos de la vista según el idioma activo."""
        self.lbl_view_title.configure(text=t("generator.view_title"))
        self.steam_label.configure(text=t("generator.steam_label"))
        self.entry_steam.configure(placeholder_text=t("generator.steam_placeholder"))
        self.bench_label.configure(text=t("generator.bench_label"))
        self.entry_benchmark.configure(placeholder_text=t("generator.bench_placeholder"))
        self.dir_label.configure(text=t("generator.dir_label"))
        self.entry_dir.configure(placeholder_text=t("generator.dir_placeholder"))
        self.btn_browse.configure(text=t("generator.browse_btn"))
        self.name_label.configure(text=t("generator.name_label"))
        self.entry_name.configure(placeholder_text=t("generator.name_placeholder"))

        btn_key = "generator.generating_btn" if self._is_processing else "generator.generate_btn"
        self.btn_generate.configure(text=t(btn_key))
        if not self._is_processing:
            self.lbl_status.configure(text=t("generator.ready_status"))

        self.lbl_results_title.configure(text=t("generator.results_title"))
        self.render_scenarios(self._last_scenarios, on_copy_value=self.on_copy_value)

        self.lbl_console.configure(text=t("generator.console_title"))
        self.btn_open_folder.configure(text=t("generator.open_folder_btn"))
        self.btn_clear.configure(text=t("generator.clear_btn"))

    def load_values(self, steam: str = "", bench: str = "", dir_path: str = "", name: str = ""):
        """Carga valores en los campos de entrada."""
        if steam:
            self.entry_steam.delete(0, "end")
            self.entry_steam.insert(0, steam)
        if bench:
            self.entry_benchmark.delete(0, "end")
            self.entry_benchmark.insert(0, bench)
        if dir_path:
            self.entry_dir.delete(0, "end")
            self.entry_dir.insert(0, dir_path)
        if name:
            self.entry_name.delete(0, "end")
            self.entry_name.insert(0, name)

    def get_values(self) -> Dict[str, str]:
        """Devuelve los valores actuales de los campos de entrada."""
        return {
            "steam": self.entry_steam.get().strip(),
            "benchmark": self.entry_benchmark.get().strip(),
            "dir": self.entry_dir.get().strip(),
            "name": self.entry_name.get().strip() or "improve-weaknesses",
        }

    def set_steam_id(self, steam_id: str):
        """Asigna un nuevo Steam ID en el campo de entrada."""
        self.entry_steam.delete(0, "end")
        self.entry_steam.insert(0, steam_id)

    def set_dir(self, dir_path: str):
        """Asigna un nuevo directorio en el campo de entrada."""
        self.entry_dir.delete(0, "end")
        self.entry_dir.insert(0, dir_path)

    def append_log(self, text: str):
        """Agrega texto al registro de actividad de solo lectura."""
        write_readonly_textbox(self.textbox_output, text, clear=False)

    def clear_log(self):
        """Limpia el contenido del registro de actividad."""
        write_readonly_textbox(self.textbox_output, "", clear=True)

    def set_processing_state(self, is_processing: bool, status_msg: str):
        """Actualiza el estado visual del botón de generación y etiqueta de estado."""
        self._is_processing = is_processing
        if is_processing:
            self.btn_generate.configure(
                state="disabled",
                text=t("generator.generating_btn"),
                fg_color=COLORS["bg_elevated"],
                text_color=COLORS["text_muted"],
            )
            self.lbl_status.configure(text=status_msg, text_color=COLORS["accent"])
        else:
            self.btn_generate.configure(
                state="normal",
                text=t("generator.generate_btn"),
                fg_color=COLORS["accent"],
                text_color=COLORS["accent_ink"],
            )
            self.lbl_status.configure(text=status_msg, text_color=COLORS["text_muted"])
