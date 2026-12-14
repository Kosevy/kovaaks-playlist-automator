import os
import threading
import tkinter as tk
from typing import Dict, Any, Optional, Tuple

import customtkinter as ctk
from tkinter import filedialog, messagebox

from core.config import ConfigManager, get_resource_path
from core.extractor import extract_steam_id
from core.benchmark_resolver import BenchmarkResolver
from core.api_client import KovaaksApiClient
from core.playlist_service import PlaylistService
from core.kovaaks_detector import KovaaksDetector
from core.benchmark_tracker import BenchmarkTracker, HighscoreResult
from core.game_monitor import GameMonitor
from core.process_metrics import ProcessMetricsReader
from core.i18n import t, get_i18n, detect_system_language
from ui.overlay import (
    SensOverlayWindow,
    HighscoreOverlayWindow,
    get_system_monitors,
    get_window_physical_rect,
)
from ui.tabs import GeneratorTab, MonitorTab, SettingsTab
from ui.icons import get_icon, get_brand_mark
from ui.theme import COLORS, RADII, ui_font, mono_font, create_divider


class KPAApp(ctk.CTk):
    """
    Ventana raíz y orquestador de KovaaK's Playlist Automator & Live Tracker.
    Gestiona la navegación lateral (Obsidian Telemetry), los servicios del Core
    y el ciclo de vida de los overlays HUD Win32.
    """

    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("Dark")

        self.config_manager = ConfigManager()
        self.config_data = self.config_manager.load_config()

        initial_lang = self.config_data.get("language") or detect_system_language()
        get_i18n().set_language(initial_lang)

        self.title(t("header.title"))
        self.geometry("960x760")
        self.minsize(800, 620)
        self.configure(fg_color=COLORS["bg_canvas"])
        self._apply_window_icon()
        self.after(250, self._apply_window_icon)

        self.benchmark_resolver = BenchmarkResolver()
        self.api_client = KovaaksApiClient()
        self.playlist_service = PlaylistService()
        self.detector = KovaaksDetector(custom_playlist_dir=self.config_data.get("playlist_dir"))
        self.benchmark_tracker = BenchmarkTracker()
        self.process_metrics = ProcessMetricsReader()

        self.active_sens_overlay: Optional[SensOverlayWindow] = None
        self.active_highscore_overlay: Optional[HighscoreOverlayWindow] = None
        self._metrics_timer_id: Optional[str] = None

        self.game_monitor = GameMonitor(
            detector=self.detector,
            benchmark_tracker=self.benchmark_tracker,
            target_reps=5,
            notify_early_transition=self.config_data.get("notify_early_transition", True),
            on_scenario_transition=self._on_scenario_transition_event,
            on_rep_completed=self._on_rep_completed_event,
            on_highscore=self._on_highscore_event,
            on_status_change=self._on_monitor_status_change,
            on_game_process_change=self._on_game_process_change,
        )

        self.is_processing = False
        self._active_view_key = "generator"
        self.nav_buttons: Dict[str, ctk.CTkButton] = {}
        self.views: Dict[str, ctk.CTkFrame] = {}

        get_i18n().register_listener(self._retranslate_ui)
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

        self._create_widgets()
        self._load_saved_values()

        if self.game_monitor.current_scenario:
            s_name = self.game_monitor.current_scenario
            _, _, _, _, sens_text = self._resolve_active_sens_context(s_name, fallback_cm360=None)
            self.monitor_tab.update_active_scenario(
                scenario_name=s_name,
                sens_text=sens_text,
                reps=self.game_monitor.current_reps,
                target_reps=5,
            )

        if self.config_data.get("monitor_enabled", True):
            self.game_monitor.start()

        self._initial_benchmark_preload()
        self._refresh_process_metrics()

    def _apply_window_icon(self):
        if not self.winfo_exists():
            return
        ico_path = get_resource_path(os.path.join("assets", "kpa.ico"))
        if os.path.isfile(ico_path):
            try:
                self.iconbitmap(ico_path)
            except Exception:
                pass

    def _create_widgets(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=0)
        self.grid_columnconfigure(2, weight=1)

        # --- BARRA LATERAL DE NAVEGACIÓN (212px) ---
        self.sidebar = ctk.CTkFrame(
            self,
            width=212,
            corner_radius=0,
            fg_color=COLORS["bg_rail"],
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_columnconfigure(0, weight=1)
        self.sidebar.grid_rowconfigure(3, weight=1)

        # Identidad compacta de marca
        brand_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_box.grid(row=0, column=0, padx=16, pady=(18, 14), sticky="ew")

        brand_row = ctk.CTkFrame(brand_box, fg_color="transparent")
        brand_row.pack(fill="x")

        brand_img = get_brand_mark(26)
        if brand_img is not None:
            self.lbl_brand_mark = ctk.CTkLabel(
                brand_row,
                text="",
                image=brand_img,
                width=26,
                height=26,
            )
            self.lbl_brand_mark.pack(side="left", padx=(0, 10))

        brand_text_col = ctk.CTkFrame(brand_row, fg_color="transparent")
        brand_text_col.pack(side="left", fill="x")

        self.lbl_brand = ctk.CTkLabel(
            brand_text_col,
            text=t("header.brand"),
            font=ui_font(19, "bold"),
            text_color=COLORS["text_primary"],
            anchor="w",
        )
        self.lbl_brand.pack(anchor="w")

        self.lbl_product = ctk.CTkLabel(
            brand_text_col,
            text=t("header.product"),
            font=ui_font(11),
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.lbl_product.pack(anchor="w")

        rail_div_top = create_divider(self.sidebar, pack=False)
        rail_div_top.grid(row=1, column=0, padx=16, pady=(0, 12), sticky="ew")

        # Botones de navegación instantánea
        nav_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        nav_box.grid(row=2, column=0, padx=12, sticky="ew")
        nav_box.grid_columnconfigure(0, weight=1)

        self._nav_icon_names = {
            "generator": "target",
            "monitor": "activity",
            "settings": "sliders",
        }
        nav_items = [
            ("generator", "tabs.generator"),
            ("monitor", "tabs.monitor"),
            ("settings", "tabs.settings"),
        ]
        for row_idx, (key, i18n_key) in enumerate(nav_items):
            btn = ctk.CTkButton(
                nav_box,
                text=t(i18n_key),
                image=get_icon(self._nav_icon_names[key], 16, COLORS["text_secondary"]),
                compound="left",
                height=36,
                corner_radius=RADII["control"],
                anchor="w",
                font=ui_font(13, "bold"),
                cursor="hand2",
                command=lambda target=key: self.select_view(target),
            )
            btn.grid(row=row_idx, column=0, pady=3, sticky="ew")
            self.nav_buttons[key] = btn

        # Footer de telemetría e idioma en el rail
        footer_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        footer_box.grid(row=4, column=0, padx=16, pady=(8, 16), sticky="ew")

        create_divider(footer_box, pady=(0, 12))

        game_row = ctk.CTkFrame(footer_box, fg_color="transparent")
        game_row.pack(fill="x", pady=(0, 6))
        self._rail_game_dot = tk.Canvas(
            game_row, width=8, height=8, bg=COLORS["bg_rail"], highlightthickness=0
        )
        self._rail_game_oval = self._rail_game_dot.create_oval(1, 1, 7, 7, fill=COLORS["text_muted"], outline="")
        self._rail_game_dot.pack(side="left", padx=(0, 8))

        self.lbl_rail_game = ctk.CTkLabel(
            game_row,
            text=t("monitor.game_not_found"),
            font=ui_font(11),
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.lbl_rail_game.pack(side="left", fill="x")

        mon_row = ctk.CTkFrame(footer_box, fg_color="transparent")
        mon_row.pack(fill="x", pady=(0, 12))
        self._rail_mon_dot = tk.Canvas(
            mon_row, width=8, height=8, bg=COLORS["bg_rail"], highlightthickness=0
        )
        self._rail_mon_oval = self._rail_mon_dot.create_oval(1, 1, 7, 7, fill=COLORS["text_muted"], outline="")
        self._rail_mon_dot.pack(side="left", padx=(0, 8))

        self.lbl_monitor_badge = ctk.CTkLabel(
            mon_row,
            text=t("header.badge_inactive"),
            font=ui_font(11, "bold"),
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.lbl_monitor_badge.pack(side="left", fill="x")

        self.lbl_process_metrics = ctk.CTkLabel(
            footer_box,
            text="RAM -- MB · CPU 0.0%",
            font=mono_font(10),
            text_color=COLORS["text_muted"],
            anchor="w",
        )
        self.lbl_process_metrics.pack(fill="x", pady=(0, 10))

        self.btn_lang_toggle = ctk.CTkSegmentedButton(
            footer_box,
            values=["ES", "EN"],
            height=28,
            corner_radius=RADII["control"],
            fg_color=COLORS["bg_input"],
            selected_color=COLORS["accent_segment"],
            selected_hover_color=COLORS["accent_segment_hover"],
            unselected_color=COLORS["bg_input"],
            unselected_hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            font=ui_font(11, "bold"),
            command=self._on_header_lang_changed,
        )
        self.btn_lang_toggle.set(get_i18n().language.upper())
        self.btn_lang_toggle.pack(fill="x")

        # Separador vertical de 1px
        rail_sep = ctk.CTkFrame(self, width=1, corner_radius=0, fg_color=COLORS["border_subtle"])
        rail_sep.grid(row=0, column=1, sticky="ns")

        # --- ÁREA DE TRABAJO PRINCIPAL ---
        self.workspace = ctk.CTkFrame(self, corner_radius=0, fg_color=COLORS["bg_canvas"])
        self.workspace.grid(row=0, column=2, sticky="nsew")
        self.workspace.grid_rowconfigure(0, weight=1)
        self.workspace.grid_columnconfigure(0, weight=1)

        self.generator_tab = GeneratorTab(
            parent=self.workspace,
            on_browse_clicked=self._on_browse_directory,
            on_generate_clicked=self._on_generate_clicked,
            on_open_folder_clicked=self._on_open_folder,
            on_copy_value=self._copy_text_to_clipboard,
        )
        self.monitor_tab = MonitorTab(
            parent=self.workspace,
            on_toggle_monitor_clicked=self._on_toggle_monitor_clicked,
            on_sync_bench_clicked=self._on_sync_bench_clicked,
            on_copy_active_sens=self._on_copy_monitor_sens,
        )
        self.settings_tab = SettingsTab(
            parent=self.workspace,
            monitor_names=self._get_monitor_display_names(),
            on_language_changed=self._on_settings_lang_changed,
            on_reset_pos_clicked=self._reset_overlay_position,
            on_test_sens_clicked=self._test_sens_overlay,
            on_test_highscore_clicked=self._test_highscore_overlay,
        )

        self.views = {
            "generator": self.generator_tab,
            "monitor": self.monitor_tab,
            "settings": self.settings_tab,
        }
        for view in self.views.values():
            view.grid(row=0, column=0, padx=24, pady=20, sticky="nsew")

        self.select_view("generator")

    def select_view(self, view_key: str):
        """Cambia instantáneamente la vista activa en el área de trabajo."""
        if view_key not in self.views:
            return
        self._active_view_key = view_key
        self.views[view_key].tkraise()

        for key, btn in self.nav_buttons.items():
            icon_name = self._nav_icon_names.get(key)
            if key == view_key:
                btn.configure(
                    fg_color=COLORS["accent_muted"],
                    hover_color=COLORS["accent_muted"],
                    text_color=COLORS["accent"],
                    image=get_icon(icon_name, 16, COLORS["accent"]) if icon_name else None,
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=COLORS["bg_hover"],
                    text_color=COLORS["text_secondary"],
                    image=get_icon(icon_name, 16, COLORS["text_secondary"]) if icon_name else None,
                )

    def _get_monitor_display_names(self) -> list[str]:
        mons = get_system_monitors()
        names = []
        for idx, m in enumerate(mons):
            prim = f" {t('settings.monitor_primary_suffix')}" if m["is_primary"] else ""
            names.append(f"Monitor {idx + 1}{prim} [{m['width']}x{m['height']}]")
        return names

    def _get_overlay_coords_or_none(self) -> Optional[Tuple[int, int]]:
        if self.config_data.get("overlay_remember_drag", True):
            x = self.config_data.get("overlay_custom_x")
            y = self.config_data.get("overlay_custom_y")
            if x is not None and y is not None:
                return (int(x), int(y))
        return None

    def _get_overlay_occupied_rect(
        self, other_overlay: Optional[ctk.CTkToplevel]
    ) -> Optional[Tuple[int, int, int, int]]:
        if other_overlay and other_overlay.winfo_exists():
            return get_window_physical_rect(other_overlay)
        return None

    def _refresh_process_metrics(self):
        if not self.winfo_exists():
            return
        try:
            if hasattr(self, "lbl_process_metrics") and self.lbl_process_metrics.winfo_exists():
                self.lbl_process_metrics.configure(text=self.process_metrics.format_compact())
        except Exception:
            pass
        self._metrics_timer_id = self.after(3000, self._refresh_process_metrics)

    def _copy_text_to_clipboard(self, text: str) -> bool:
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update()
            return True
        except Exception:
            return False

    def _resolve_active_sens_context(
        self, scenario_name: str, fallback_cm360: Optional[float] = 38.5
    ) -> Tuple[Optional[float], Optional[float], str, int, str]:
        sens_info = self.benchmark_tracker.get_recommended_sens(scenario_name)
        user_settings = self.detector.load_user_settings()
        dpi = user_settings.get("dpi", 1600)
        scale_name = user_settings.get("sens_scale", "Marvel Rivals")

        cm360_val = sens_info["cm360"] if sens_info else fallback_cm360
        if cm360_val is None:
            return None, None, scale_name, dpi, "N/A"

        ingame_sens = self.detector.cm360_to_ingame_sens(cm360_val, scale_name, dpi)
        return cm360_val, ingame_sens, scale_name, dpi, f"{cm360_val} cm/360 ({ingame_sens})"

    def _spawn_sens_overlay(
        self,
        scenario_name: str,
        cm360_val: float,
        ingame_sens: float,
        scale_name: str,
        dpi: int,
        auto_copied: bool,
        is_early: bool = False,
    ):
        if self.active_sens_overlay and self.active_sens_overlay.winfo_exists():
            self.active_sens_overlay.close_overlay()

        self.active_sens_overlay = SensOverlayWindow(
            parent=self,
            scenario_name=scenario_name,
            cm360_val=cm360_val,
            ingame_sens_val=ingame_sens,
            scale_name=scale_name,
            dpi=dpi,
            auto_copied=auto_copied,
            preferred_copy_format=self.config_data.get("preferred_copy_format", "cm360"),
            auto_close=self.config_data.get("auto_close_overlay", False),
            auto_close_seconds=int(self.config_data.get("auto_close_seconds", 8)),
            corner=self.config_data.get("overlay_corner", "top_right"),
            monitor_index=int(self.config_data.get("overlay_monitor", 0)),
            custom_coords=self._get_overlay_coords_or_none(),
            occupied_rect=self._get_overlay_occupied_rect(self.active_highscore_overlay),
            is_early=is_early,
            on_position_changed=self._on_overlay_dragged,
        )

    def _spawn_highscore_overlay(self, result: HighscoreResult):
        if self.active_highscore_overlay and self.active_highscore_overlay.winfo_exists():
            self.active_highscore_overlay.close_overlay()

        self.active_highscore_overlay = HighscoreOverlayWindow(
            parent=self,
            result=result,
            auto_close=self.config_data.get("auto_close_overlay", False),
            auto_close_seconds=int(self.config_data.get("auto_close_seconds", 10)),
            corner=self.config_data.get("overlay_corner", "top_right"),
            monitor_index=int(self.config_data.get("overlay_monitor", 0)),
            custom_coords=self._get_overlay_coords_or_none(),
            occupied_rect=self._get_overlay_occupied_rect(self.active_sens_overlay),
            on_position_changed=self._on_overlay_dragged,
        )

    def _on_overlay_dragged(self, new_x: int, new_y: int):
        if self.config_data.get("overlay_remember_drag", True):
            self.config_data["overlay_custom_x"] = new_x
            self.config_data["overlay_custom_y"] = new_y
            try:
                self.config_manager.save_config(self.config_data)
            except Exception:
                pass

    def _reset_overlay_position(self):
        self.config_data["overlay_custom_x"] = None
        self.config_data["overlay_custom_y"] = None
        try:
            self.config_manager.save_config(self.config_data)
        except Exception:
            pass
        self.settings_tab.show_reset_confirmation(t("settings.pos_reset_done"))

    def _on_header_lang_changed(self, value: str):
        new_lang = value.lower()
        if new_lang != get_i18n().language:
            self._save_current_values()
            get_i18n().set_language(new_lang)

    def _on_settings_lang_changed(self, value: str):
        new_lang = "en" if "EN" in value else "es"
        if new_lang != get_i18n().language:
            self._save_current_values()
            get_i18n().set_language(new_lang)

    def _retranslate_ui(self):
        self.title(t("header.title"))
        self.lbl_brand.configure(text=t("header.brand"))
        self.lbl_product.configure(text=t("header.product"))

        self.nav_buttons["generator"].configure(text=t("tabs.generator"))
        self.nav_buttons["monitor"].configure(text=t("tabs.monitor"))
        self.nav_buttons["settings"].configure(text=t("tabs.settings"))

        game_up = self.detector.is_game_running()
        self._update_rail_status(is_monitoring=self.game_monitor.is_monitoring, is_game_running=game_up)

        self.btn_lang_toggle.set(get_i18n().language.upper())

        self.generator_tab.retranslate()
        self.monitor_tab.retranslate(
            is_monitoring=self.game_monitor.is_monitoring,
            is_game_running=game_up,
            current_scenario=self.game_monitor.current_scenario,
        )
        self.settings_tab.retranslate(
            saved_corner=self.config_data.get("overlay_corner", "top_right"),
            preferred_copy_format=self.config_data.get("preferred_copy_format", "cm360"),
        )
        self.settings_tab.update_monitor_menu(
            self._get_monitor_display_names(),
            int(self.config_data.get("overlay_monitor", 0)),
        )

    def _update_rail_status(self, is_monitoring: bool, is_game_running: Optional[bool] = None):
        if is_game_running is not None:
            game_color = COLORS["success"] if is_game_running else COLORS["text_muted"]
            game_text = t("monitor.game_running") if is_game_running else t("monitor.game_not_found")
            self._rail_game_dot.itemconfig(self._rail_game_oval, fill=game_color)
            self.lbl_rail_game.configure(text=game_text, text_color=game_color)

        mon_color = COLORS["success"] if is_monitoring else COLORS["text_muted"]
        mon_text = t("header.badge_active") if is_monitoring else t("header.badge_paused")
        self._rail_mon_dot.itemconfig(self._rail_mon_oval, fill=mon_color)
        self.lbl_monitor_badge.configure(text=mon_text, text_color=mon_color)

    def _load_saved_values(self):
        self.generator_tab.load_values(
            steam=self.config_data.get("steam_input", ""),
            bench=self.config_data.get("benchmark_input", ""),
            dir_path=self.config_data.get("playlist_dir", ""),
            name=self.config_data.get("playlist_name", "improve-weaknesses"),
        )
        self.settings_tab.load_values(self.config_data)
        self.generator_tab.append_log(t("generator.initial_banner"))

    def _save_current_values(self):
        gen_vals = self.generator_tab.get_values()
        set_vals = self.settings_tab.get_values()

        self.config_data.update({
            "steam_input": gen_vals["steam"],
            "benchmark_input": gen_vals["benchmark"],
            "playlist_dir": gen_vals["dir"],
            "playlist_name": gen_vals["name"],
            "language": get_i18n().language,
            "auto_copy_sens": set_vals["auto_copy_sens"],
            "preferred_copy_format": set_vals["preferred_copy_format"],
            "notify_early_transition": set_vals["notify_early_transition"],
            "auto_close_overlay": set_vals["auto_close_overlay"],
            "auto_close_seconds": set_vals["auto_close_seconds"],
            "overlay_corner": set_vals["overlay_corner"],
            "overlay_monitor": set_vals["overlay_monitor"],
            "overlay_remember_drag": set_vals["overlay_remember_drag"],
            "monitor_enabled": self.game_monitor.is_monitoring,
        })

        self.game_monitor.set_notify_early_transition(self.config_data["notify_early_transition"])

        try:
            self.config_manager.save_config(self.config_data)
        except Exception as e:
            self.generator_tab.append_log(f"[WARN] config.json: {e}\n")

    def _fetch_and_load_benchmark(
        self,
        raw_bench: str,
        raw_steam: str,
        resolve_vanity: bool = False,
        progress_cb=None,
    ) -> Tuple[Dict[str, Any], str, Dict[str, Any], Dict[str, Any]]:
        """Resuelve un benchmark, obtiene progreso/sensibilidad de EVXL y actualiza BenchmarkTracker."""
        bench_info = self.benchmark_resolver.resolve_benchmark(raw_bench)
        b_id = bench_info["benchmark_id"]
        b_name = bench_info.get("benchmark_name")
        b_diff = bench_info.get("difficulty")
        author = bench_info.get("author")

        if progress_cb and b_name:
            diff_str = f" [{b_diff}]" if b_diff else ""
            progress_cb(t("generator.log_bench_identified", name=b_name, diff=diff_str, id=b_id))

        if resolve_vanity and not raw_steam and author:
            if progress_cb:
                progress_cb(t("generator.log_resolving_steam", author=author))
            resolved_steam = self.benchmark_resolver.resolve_steam_vanity_or_id(author)
            if resolved_steam:
                raw_steam = resolved_steam
                self.after(0, lambda sid=resolved_steam, a=author: (
                    self.generator_tab.set_steam_id(sid),
                    self.generator_tab.append_log(t("generator.log_steam_detected", sid=sid, author=a)),
                    self._save_current_values(),
                ))

        s_id = extract_steam_id(raw_steam)
        if progress_cb:
            progress_cb(t("generator.log_fetching_progress", bid=b_id, sid=s_id))
        prog = self.api_client.fetch_player_progress(b_id, s_id)

        if progress_cb:
            progress_cb(t("generator.log_fetching_sens"))
        sens = self.api_client.fetch_sensitivity_distributions(b_id)

        self.benchmark_tracker.load_benchmark_data(
            benchmark_id=b_id,
            steam_id=s_id,
            progress_data=prog,
            sens_data=sens,
            benchmark_name=b_name,
        )
        return bench_info, s_id, prog, sens

    def _initial_benchmark_preload(self):
        bench_input = self.config_data.get("benchmark_input", "").strip()
        steam_input = self.config_data.get("steam_input", "").strip()
        if not bench_input or not steam_input:
            return

        def bg_load():
            try:
                bench_info, _, _, _ = self._fetch_and_load_benchmark(bench_input, steam_input)
                b_name = bench_info.get("benchmark_name", bench_info["benchmark_id"])
                count = len(self.benchmark_tracker.scenarios)
                self.after(0, lambda: self.monitor_tab.append_log(
                    t("monitor.preload_success", name=b_name, count=count)
                ))
            except Exception as e:
                self.after(0, lambda err=e: self.monitor_tab.append_log(
                    t("monitor.preload_fail", error=str(err))
                ))

        threading.Thread(target=bg_load, daemon=True).start()

    def _on_closing(self):
        self._save_current_values()
        if self._metrics_timer_id:
            try:
                self.after_cancel(self._metrics_timer_id)
            except Exception:
                pass
            self._metrics_timer_id = None
        if self.game_monitor:
            self.game_monitor.stop()
        if self.active_sens_overlay and self.active_sens_overlay.winfo_exists():
            self.active_sens_overlay.close_overlay()
        if self.active_highscore_overlay and self.active_highscore_overlay.winfo_exists():
            self.active_highscore_overlay.close_overlay()
        self.destroy()

    def _on_browse_directory(self):
        current_dir = self.generator_tab.get_values()["dir"]
        initial_dir = current_dir if os.path.isdir(current_dir) else os.path.expanduser("~")

        selected_dir = filedialog.askdirectory(
            parent=self,
            title=t("dialogs.browse_title"),
            initialdir=initial_dir,
        )
        if selected_dir:
            self.generator_tab.set_dir(os.path.normpath(selected_dir))
            self._save_current_values()

    def _on_open_folder(self):
        current_dir = self.generator_tab.get_values()["dir"]
        if current_dir and os.path.isdir(current_dir):
            try:
                os.startfile(current_dir)
            except Exception as e:
                messagebox.showerror(t("dialogs.folder_error_title"), t("dialogs.folder_error_msg", error=str(e)))
        else:
            messagebox.showwarning(t("dialogs.invalid_folder_title"), t("dialogs.invalid_folder_msg"))

    def _on_toggle_monitor_clicked(self):
        if self.game_monitor.is_monitoring:
            self.game_monitor.stop()
            self.monitor_tab.update_monitor_state(False)
            self._update_rail_status(is_monitoring=False)
        else:
            self.game_monitor.start()
            self.monitor_tab.update_monitor_state(True)
            self._update_rail_status(is_monitoring=True)

    def _on_copy_monitor_sens(self):
        scenario = self.game_monitor.current_scenario
        if not scenario:
            return
        cm360_val, ingame_sens, _, _, _ = self._resolve_active_sens_context(scenario, fallback_cm360=None)
        if cm360_val is None:
            return
        pref_fmt = self.config_data.get("preferred_copy_format", "cm360")
        text_to_copy = str(ingame_sens) if pref_fmt == "ingame" else str(cm360_val)
        self._copy_text_to_clipboard(text_to_copy)

    def _on_sync_bench_clicked(self):
        self._save_current_values()
        gen_vals = self.generator_tab.get_values()
        bench_input = gen_vals["benchmark"]
        steam_input = gen_vals["steam"]

        if not bench_input or not steam_input:
            messagebox.showwarning(t("dialogs.sync_missing_data_title"), t("dialogs.sync_missing_data_msg"))
            return

        def sync_worker():
            try:
                self.after(0, lambda: self.monitor_tab.append_log(t("monitor.sync_start_log")))
                self._fetch_and_load_benchmark(bench_input, steam_input)
                count = len(self.benchmark_tracker.scenarios)
                self.after(0, lambda: (
                    self.monitor_tab.append_log(t("monitor.sync_done_log", count=count)),
                    messagebox.showinfo(t("dialogs.sync_success_title"), t("dialogs.sync_success_msg")),
                ))
            except Exception as e:
                self.after(0, lambda err=e: (
                    self.monitor_tab.append_log(t("monitor.sync_error_log", error=str(err))),
                    messagebox.showerror(t("dialogs.sync_error_title"), str(err)),
                ))

        threading.Thread(target=sync_worker, daemon=True).start()

    # --- MANEJADORES DE EVENTOS DEL MONITOR (HILO SEGURO) ---

    def _on_game_process_change(self, is_running: bool):
        def update():
            self.monitor_tab.update_game_status(is_running)
            self._update_rail_status(is_monitoring=self.game_monitor.is_monitoring, is_game_running=is_running)

        self.after(0, update)

    def _on_monitor_status_change(self, is_running: bool, _message: str):
        def update():
            self.monitor_tab.update_monitor_state(is_running)
            self._update_rail_status(is_monitoring=is_running)
            msg = t("monitor.status_listening") if is_running else t("monitor.status_stopped")
            self.monitor_tab.append_log(f"{msg}\n")

        self.after(0, update)

    def _on_rep_completed_event(self, scenario: str, rep_number: int, score: float):
        def update():
            if self.monitor_tab._current_scenario_name != scenario:
                _, _, _, _, sens_display_str = self._resolve_active_sens_context(scenario, fallback_cm360=None)
                self.monitor_tab.update_active_scenario(
                    scenario_name=scenario,
                    sens_text=sens_display_str,
                    reps=rep_number,
                    target_reps=5,
                )
            else:
                self.monitor_tab.update_rep_progress(rep_number, target=5)

            log_line = t("monitor.rep_log", rep=rep_number, target=5, scenario=scenario, score=f"{score:,.1f}")
            self.monitor_tab.append_log(log_line)

        self.after(0, update)

    def _on_scenario_transition_event(self, next_scenario: str, prev_scenario: str, reps_done: int, is_early: bool):
        def update():
            cm360_val, ingame_sens, scale_name, dpi, sens_display_str = self._resolve_active_sens_context(next_scenario)
            self.monitor_tab.update_active_scenario(
                scenario_name=next_scenario,
                sens_text=sens_display_str,
                reps=0,
                target_reps=5,
            )

            pref_fmt = self.config_data.get("preferred_copy_format", "cm360")
            auto_copied = False
            if self.config_data.get("auto_copy_sens", True):
                text_to_copy = str(ingame_sens) if pref_fmt == "ingame" else str(cm360_val)
                auto_copied = self._copy_text_to_clipboard(text_to_copy)

            log_msg = t(
                "monitor.transition_log",
                prev=prev_scenario,
                reps=reps_done,
                next=next_scenario,
                sens=f"{cm360_val} cm/360",
            )
            self.monitor_tab.append_log(log_msg)

            self._spawn_sens_overlay(
                scenario_name=next_scenario,
                cm360_val=cm360_val,
                ingame_sens=ingame_sens,
                scale_name=scale_name,
                dpi=dpi,
                auto_copied=auto_copied,
                is_early=is_early,
            )

        self.after(0, update)

    def _on_highscore_event(self, result: HighscoreResult):
        def update():
            log_msg = t(
                "monitor.highscore_log",
                scenario=result.scenario_name,
                old_score=f"{result.old_score:,.1f}",
                new_score=f"{result.new_score:,.1f}",
                delta=f"{result.delta_score:,.1f}",
                rank=result.new_rank_name,
                pct=result.pct_to_next_rank,
            )
            self.monitor_tab.append_log(log_msg)
            self._spawn_highscore_overlay(result)

        self.after(0, update)

    # --- PRUEBAS INTERACTIVAS DE OVERLAYS ---

    def _test_sens_overlay(self):
        self._save_current_values()
        user_settings = self.detector.load_user_settings()
        scale = user_settings.get("sens_scale", "Marvel Rivals")
        dpi = user_settings.get("dpi", 1600)
        ingame = self.detector.cm360_to_ingame_sens(38.5, scale, dpi)

        self._spawn_sens_overlay(
            scenario_name="Smoothsphere Viscose (Test)",
            cm360_val=38.5,
            ingame_sens=ingame,
            scale_name=scale,
            dpi=dpi,
            auto_copied=True,
            is_early=False,
        )

    def _test_highscore_overlay(self):
        self._save_current_values()
        dummy_result = HighscoreResult(
            scenario_name="Smoothsphere Viscose (Test)",
            old_score=11481.0,
            new_score=11850.0,
            delta_score=369.0,
            old_rank_idx=5,
            new_rank_idx=5,
            old_rank_name="Viridian",
            new_rank_name="Viridian",
            current_rank_color="#368b5c",
            next_rank_name="Cerulean",
            next_rank_color="#02A4D3",
            rank_up=False,
            pct_to_next_rank=76.5,
            points_to_next_rank=200.0,
            rank_maxes=[6000, 7700, 8900, 10100, 11200, 12050, 12800, 13700, 14400],
            ranks_list=[
                {"name": "Cinnabar", "color": "#A71112"},
                {"name": "Vermillion", "color": "#F85939"},
                {"name": "Saffron", "color": "#F1C338"},
                {"name": "Celadon", "color": "#9CFF91"},
                {"name": "Viridian", "color": "#368b5c"},
                {"name": "Cerulean", "color": "#02A4D3"},
                {"name": "Lavender", "color": "#C2C2FF"},
                {"name": "Indigo", "color": "#5C3896"},
                {"name": "Fuchsia", "color": "#C74375"},
            ],
            old_continuous_score=5.33,
            new_continuous_score=5.76,
            overall_progress_pct=64.2,
            category_name="Arm",
        )
        self._spawn_highscore_overlay(dummy_result)

    # --- GENERACIÓN DE PLAYLISTS ---

    def _on_generate_clicked(self):
        if self.is_processing:
            return

        self._save_current_values()

        gen_vals = self.generator_tab.get_values()
        raw_steam = gen_vals["steam"]
        raw_bench = gen_vals["benchmark"]
        raw_dir = gen_vals["dir"]
        raw_name = gen_vals["name"]

        if not raw_bench:
            msg = t("dialogs.missing_bench_msg")
            self.generator_tab.append_log(f"[ERR] {msg}\n")
            messagebox.showerror(t("dialogs.missing_bench_title"), msg)
            return

        if not raw_dir:
            msg = t("dialogs.missing_dir_msg")
            self.generator_tab.append_log(f"[ERR] {msg}\n")
            messagebox.showerror(t("dialogs.missing_dir_title"), msg)
            return

        if not os.path.isdir(raw_dir):
            msg = t("dialogs.invalid_dir_msg", dir=raw_dir)
            self.generator_tab.append_log(f"[ERR] {msg}\n")
            messagebox.showerror(t("dialogs.invalid_dir_title"), msg)
            return

        self.is_processing = True
        self.generator_tab.set_processing_state(True, t("generator.connecting_status"))
        threading.Thread(
            target=self._worker_process,
            args=(raw_bench, raw_steam, raw_dir, raw_name),
            daemon=True,
        ).start()

    def _worker_process(
        self,
        raw_bench: str,
        raw_steam: str,
        destination_dir: str,
        requested_name: str,
    ):
        try:
            self.after(0, lambda: self.generator_tab.append_log(t("generator.log_analyzing_bench")))
            bench_info, _, progress_data, sens_data = self._fetch_and_load_benchmark(
                raw_bench=raw_bench,
                raw_steam=raw_steam,
                resolve_vanity=True,
                progress_cb=lambda msg: self.after(0, lambda m=msg: self.generator_tab.append_log(m)),
            )

            self.after(0, lambda: self.generator_tab.append_log(t("generator.log_calculating")))
            result = self.playlist_service.process_and_generate_playlist(
                progress_data=progress_data,
                sens_data=sens_data,
                destination_dir=destination_dir,
                requested_name=requested_name,
            )

            self.after(0, lambda: self._on_success_callback(result, bench_info))
        except Exception as e:
            error_msg = str(e)
            self.after(0, lambda: self._on_error_callback(error_msg))

    def _on_success_callback(self, result: Dict[str, Any], bench_info: Dict[str, Any]):
        self.is_processing = False
        self.generator_tab.set_processing_state(False, t("generator.success_status"))

        scenarios = result["scenarios"]
        file_path = result["file_path"]
        pl_name = result["playlist_name"]

        self.generator_tab.render_scenarios(scenarios, on_copy_value=self._copy_text_to_clipboard)

        bench_display = bench_info.get("benchmark_name")
        if bench_display:
            diff = f" [{bench_info['difficulty']}]" if bench_info.get("difficulty") else ""
            bench_display = f"{bench_display}{diff} (ID: {bench_info['benchmark_id']})"
        else:
            bench_display = f"ID: {bench_info['benchmark_id']}"

        self.generator_tab.append_log(
            f"[OK] {t('generator.summary_title')} — {bench_display} → {file_path} ({pl_name}, {len(scenarios)} scenarios)\n"
        )

    def _on_error_callback(self, error_msg: str):
        self.is_processing = False
        self.generator_tab.set_processing_state(False, t("generator.error_status"))
        self.generator_tab.append_log(f"[ERR] {error_msg}\n")
        messagebox.showerror(t("dialogs.generate_error_title"), error_msg)
