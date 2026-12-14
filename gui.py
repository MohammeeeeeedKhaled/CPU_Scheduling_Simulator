"""
CPU Scheduling Simulator GUI
----------------------------
Modern desktop interface built with CustomTkinter for configuring processes,
running CPU scheduling algorithms with live step-by-step animation, visualizing
Gantt charts, inspecting per-process metrics, and comparing all algorithms.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, List, Optional

import customtkinter as ctk

from algorithms import (
    ALGORITHMS,
    QUEUE_ALGORITHMS,
    GanttBlock,
    Process,
    QueueConfig,
    SimulationResult,
    SimulationSnapshot,
    compare_all_algorithms,
    default_mlfq_config,
    default_mlq_config,
    get_sample_processes,
    get_snapshot_at_time,
    run_algorithm,
)

# Distinct, colorblind-friendly palette for processes in the Gantt chart.
PROCESS_COLORS = [
    "#3B82F6",  # Blue
    "#10B981",  # Emerald
    "#F59E0B",  # Amber
    "#EC4899",  # Pink
    "#8B5CF6",  # Violet
    "#06B6D4",  # Cyan
    "#EF4444",  # Red
    "#84CC16",  # Lime
    "#F97316",  # Orange
    "#14B8A6",  # Teal
]
IDLE_COLOR = "#475569"

BG_DARK = "#0F172A"
CARD_BG = "#1E293B"
SURFACE_BG = "#263349"
BORDER_COLOR = "#334155"
TEXT_PRIMARY = "#F8FAFC"
TEXT_MUTED = "#94A3B8"

SPEED_DELAY_MS = {
    "0.5x": 800,
    "1x": 450,
    "2x": 220,
    "4x": 90,
}


def _configure_treeview_style() -> None:
    """Style ttk.Treeview widgets to match the dark CustomTkinter theme."""
    style = ttk.Style()
    style.theme_use("clam")
    style.configure(
        "Dark.Treeview",
        background=SURFACE_BG,
        foreground=TEXT_PRIMARY,
        fieldbackground=SURFACE_BG,
        borderwidth=0,
        rowheight=26,
        font=("Segoe UI", 10),
    )
    style.configure(
        "Dark.Treeview.Heading",
        background="#172033",
        foreground=TEXT_PRIMARY,
        borderwidth=0,
        relief="flat",
        font=("Segoe UI", 10, "bold"),
    )
    style.map(
        "Dark.Treeview",
        background=[("selected", "#2563EB")],
        foreground=[("selected", "#FFFFFF")],
    )
    style.map(
        "Dark.Treeview.Heading",
        background=[("active", "#263349")],
    )


class ComparisonWindow(ctk.CTkToplevel):
    """Side-by-side comparison window for all implemented CPU scheduling algorithms."""

    def __init__(self, parent: ctk.CTk, results: List[SimulationResult], quantum: int) -> None:
        super().__init__(parent)
        self.title(f"Algorithm Comparison (Time Quantum = {quantum})")
        win_w = min(1000, max(780, self.winfo_screenwidth() - 80))
        win_h = min(680, max(520, self.winfo_screenheight() - 100))
        self.geometry(f"{win_w}x{win_h}")
        self.minsize(760, 500)
        self.configure(fg_color=BG_DARK)

        self.results = results
        self._build_ui(quantum)
        self.after(50, self._focus_modal)

    def _focus_modal(self) -> None:
        if not self.winfo_exists():
            return
        self.lift()
        self.focus_force()
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _build_ui(self, quantum: int) -> None:
        header = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=12)
        header.pack(fill="x", padx=14, pady=(14, 8))

        ctk.CTkLabel(
            header,
            text="Side-by-Side Algorithm Comparison",
            font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left", padx=14, pady=10)

        best_wt = min(self.results, key=lambda r: r.avg_waiting_time)
        ctk.CTkLabel(
            header,
            text=f"Quantum = {quantum}  |  Best Avg WT: {best_wt.algorithm} ({best_wt.avg_waiting_time:.2f})",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#34D399",
        ).pack(side="right", padx=14, pady=10)

        # Comparison table
        table_card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=12)
        table_card.pack(fill="x", padx=14, pady=(0, 8))

        cols = ("algorithm", "avg_wt", "avg_tat", "avg_rt", "max_wt", "ctx_switches")
        tree = ttk.Treeview(
            table_card,
            columns=cols,
            show="headings",
            height=len(self.results),
            style="Dark.Treeview",
        )
        headings = {
            "algorithm": ("Algorithm", 260, "w"),
            "avg_wt": ("Avg WT", 105, "center"),
            "avg_tat": ("Avg TAT", 105, "center"),
            "avg_rt": ("Avg RT", 105, "center"),
            "max_wt": ("Max WT", 105, "center"),
            "ctx_switches": ("Context Switches", 130, "center"),
        }
        for col, (label, width, anchor) in headings.items():
            tree.heading(col, text=label)
            tree.column(col, width=width, anchor=anchor)

        for res in self.results:
            tag = "best" if res is best_wt else ""
            tree.insert(
                "",
                "end",
                values=(
                    res.algorithm,
                    f"{res.avg_waiting_time:.2f}",
                    f"{res.avg_turnaround_time:.2f}",
                    f"{res.avg_response_time:.2f}",
                    str(res.max_waiting_time),
                    str(res.context_switches),
                ),
                tags=(tag,),
            )
        tree.tag_configure("best", background="#14532D", foreground="#ECFDF5")
        tree.pack(fill="x", padx=10, pady=10)

        # Bar chart card
        chart_card = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=12)
        chart_card.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        top_bar = ctk.CTkFrame(chart_card, fg_color="transparent")
        top_bar.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            top_bar,
            text="Average Metrics Comparison Chart",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        legend_frame = ctk.CTkFrame(top_bar, fg_color="transparent")
        legend_frame.pack(side="right")
        for label, color in [
            ("Avg Waiting Time", "#3B82F6"),
            ("Avg Turnaround Time", "#10B981"),
            ("Avg Response Time", "#F59E0B"),
        ]:
            swatch = tk.Canvas(legend_frame, width=12, height=12, bg=CARD_BG, highlightthickness=0)
            swatch.create_rectangle(0, 0, 12, 12, fill=color, outline="")
            swatch.pack(side="left", padx=(10, 4))
            ctk.CTkLabel(
                legend_frame,
                text=label,
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color=TEXT_MUTED,
            ).pack(side="left")

        self.chart_canvas = tk.Canvas(chart_card, bg=SURFACE_BG, highlightthickness=0)
        self.chart_canvas.pack(fill="both", expand=True, padx=12, pady=(4, 12))
        self.chart_canvas.bind("<Configure>", lambda _e: self._draw_bar_chart())

    def _draw_bar_chart(self) -> None:
        canvas = self.chart_canvas
        canvas.delete("all")
        w = max(canvas.winfo_width(), 560)
        h = max(canvas.winfo_height(), 200)

        pad_left, pad_right, pad_top, pad_bottom = 50, 20, 22, 55
        plot_w = w - pad_left - pad_right
        plot_h = h - pad_top - pad_bottom
        if plot_w <= 50 or plot_h <= 40:
            return

        max_val = max(
            max(r.avg_waiting_time, r.avg_turnaround_time, r.avg_response_time)
            for r in self.results
        )
        max_val = max(max_val * 1.15, 1.0)

        steps = 5
        for i in range(steps + 1):
            val = max_val * i / steps
            y = pad_top + plot_h - (plot_h * i / steps)
            canvas.create_line(pad_left, y, w - pad_right, y, fill=BORDER_COLOR, dash=(3, 3))
            canvas.create_text(
                pad_left - 8,
                y,
                text=f"{val:.1f}",
                anchor="e",
                fill=TEXT_MUTED,
                font=("Segoe UI", 9),
            )

        canvas.create_line(pad_left, pad_top, pad_left, pad_top + plot_h, fill="#64748B", width=1.5)
        canvas.create_line(
            pad_left, pad_top + plot_h, w - pad_right, pad_top + plot_h, fill="#64748B", width=1.5
        )

        short_names = {
            "FCFS (First-Come, First-Served)": "FCFS",
            "SJF (Shortest-Job-First, Non-Preemptive)": "SJF",
            "SRTF (Shortest Remaining Time First)": "SRTF",
            "Priority (Non-Preemptive)": "Prio(NP)",
            "Priority (Preemptive)": "Prio(P)",
            "Round Robin (RR)": "RR",
            "Priority with Round Robin": "Prio+RR",
            "Multilevel Queue (MLQ)": "MLQ",
            "Multilevel Feedback Queue (MLFQ)": "MLFQ",
        }

        n = len(self.results)
        group_w = plot_w / n
        bar_w = min(20, max(8, (group_w - 18) / 3))
        colors = ("#3B82F6", "#10B981", "#F59E0B")

        for idx, res in enumerate(self.results):
            cx = pad_left + group_w * (idx + 0.5)
            vals = (res.avg_waiting_time, res.avg_turnaround_time, res.avg_response_time)
            total_bars_w = bar_w * 3 + 4
            start_x = cx - total_bars_w / 2

            for b_idx, (val, color) in enumerate(zip(vals, colors)):
                bx0 = start_x + b_idx * (bar_w + 2)
                bx1 = bx0 + bar_w
                bar_h = (val / max_val) * plot_h
                by0 = pad_top + plot_h - bar_h
                by1 = pad_top + plot_h
                canvas.create_rectangle(bx0, by0, bx1, by1, fill=color, outline="")
                canvas.create_text(
                    (bx0 + bx1) / 2,
                    by0 - 8,
                    text=f"{val:.1f}",
                    fill=TEXT_PRIMARY,
                    font=("Segoe UI", 8),
                )

            label = short_names.get(res.algorithm, res.algorithm)
            canvas.create_text(
                cx,
                pad_top + plot_h + 18,
                text=label,
                fill=TEXT_PRIMARY,
                font=("Segoe UI", 9, "bold"),
            )


class CPUSchedulerApp(ctk.CTk):
    """Main desktop application window for the CPU Scheduling Simulator."""

    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        _configure_treeview_style()

        self.title("CPU Scheduling Simulator(OS)")
        win_w = min(1260, max(940, self.winfo_screenwidth() - 60))
        win_h = min(780, max(620, self.winfo_screenheight() - 80))
        self.geometry(f"{win_w}x{win_h}")
        self.minsize(920, 600)
        self.configure(fg_color=BG_DARK)

        self.processes: List[Process] = []
        self.last_result: Optional[SimulationResult] = None
        self.pid_colors: Dict[str, str] = {}
        self.mlq_configs: List[QueueConfig] = default_mlq_config(3)
        self.mlfq_configs: List[QueueConfig] = default_mlfq_config(3)
        self._syncing_queue_ui: bool = False

        # Live step-by-step animation state
        self.current_clock: int = 0
        self.total_clock: int = 0
        self.is_playing: bool = False
        self._after_id: Optional[str] = None

        self._build_header()
        self._build_main_body()

        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # Pre-load sample data and show initial simulation immediately.
        self._load_sample_data(run_immediately=True)

    def _on_close(self) -> None:
        self._stop_animation()
        self.destroy()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=12)
        header.pack(fill="x", padx=14, pady=(12, 6))

        # Top row: Title & Compare All
        top_row = ctk.CTkFrame(header, fg_color="transparent")
        top_row.pack(fill="x", padx=14, pady=(10, 4))

        title_box = ctk.CTkFrame(top_row, fg_color="transparent")
        title_box.pack(side="left")

        ctk.CTkLabel(
            title_box,
            text="CPU Scheduling Simulator(OS)",
            font=ctk.CTkFont(family="Segoe UI", size=19, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkLabel(
            title_box,
            text="Interactive Scheduling Simulator & Performance Comparator",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=TEXT_MUTED,
        ).pack(side="left")

        self.compare_btn = ctk.CTkButton(
            top_row,
            text="Compare All Algorithms",
            command=self._compare_all,
            height=30,
            width=165,
            fg_color="#6366F1",
            hover_color="#4F46E5",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.compare_btn.pack(side="right")

        # Second row: Algorithm selector + Quantum + Simulation Playback Controls
        toolbar = ctk.CTkFrame(header, fg_color="transparent")
        toolbar.pack(fill="x", padx=14, pady=(2, 10))

        ctk.CTkLabel(
            toolbar,
            text="Algorithm:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 6))

        self.algo_var = ctk.StringVar(value=list(ALGORITHMS.keys())[0])
        self.algo_menu = ctk.CTkOptionMenu(
            toolbar,
            values=list(ALGORITHMS.keys()),
            variable=self.algo_var,
            command=self._on_algorithm_changed,
            width=260,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        self.algo_menu.pack(side="left", padx=(0, 10))

        # Dynamic Time Quantum container (shown only when needed)
        self.quantum_frame = ctk.CTkFrame(toolbar, fg_color="transparent")
        ctk.CTkLabel(
            self.quantum_frame,
            text="Quantum:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left", padx=(0, 5))

        self.quantum_var = ctk.StringVar(value="3")
        self.quantum_entry = ctk.CTkEntry(
            self.quantum_frame,
            textvariable=self.quantum_var,
            width=54,
            height=32,
            justify="center",
        )
        self.quantum_entry.pack(side="left", padx=(0, 10))

        # Simulation Playback Buttons
        self.play_btn = ctk.CTkButton(
            toolbar,
            text="▶ Simulate",
            command=self._toggle_play,
            height=32,
            width=105,
            fg_color="#10B981",
            hover_color="#059669",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.play_btn.pack(side="left", padx=(0, 6))

        self.step_btn = ctk.CTkButton(
            toolbar,
            text="⏭ Step",
            command=self._step_once,
            height=32,
            width=76,
            fg_color="#0284C7",
            hover_color="#0369A1",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.step_btn.pack(side="left", padx=(0, 6))

        self.instant_btn = ctk.CTkButton(
            toolbar,
            text="⚡ Instant",
            command=self._run_instant,
            height=32,
            width=88,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.instant_btn.pack(side="left", padx=(0, 6))

        self.reset_btn = ctk.CTkButton(
            toolbar,
            text="↺ Reset",
            command=self._reset_simulation,
            height=32,
            width=76,
            fg_color="#475569",
            hover_color="#334155",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.reset_btn.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            toolbar,
            text="Speed:",
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=TEXT_MUTED,
        ).pack(side="left", padx=(0, 4))

        self.speed_var = ctk.StringVar(value="1x")
        self.speed_menu = ctk.CTkOptionMenu(
            toolbar,
            values=list(SPEED_DELAY_MS.keys()),
            variable=self.speed_var,
            width=70,
            height=30,
            font=ctk.CTkFont(family="Segoe UI", size=11),
        )
        self.speed_menu.pack(side="left")

        # Algorithm description banner
        self.desc_banner = ctk.CTkFrame(self, fg_color="#172554", corner_radius=8)
        self.desc_banner.pack(fill="x", padx=14, pady=(0, 6))
        self.desc_label = ctk.CTkLabel(
            self.desc_banner,
            text="",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#BFDBFE",
            anchor="w",
        )
        self.desc_label.pack(fill="x", padx=12, pady=5)

        # Dynamic Per-Queue Configuration Bar (for MLQ and MLFQ)
        self.queue_config_banner = ctk.CTkFrame(self, fg_color=CARD_BG, corner_radius=10)
        self.queue_config_banner.grid_columnconfigure((0, 1, 2), weight=1, uniform="qslot")
        self.q_title_labels: List[ctk.CTkLabel] = []
        self.q_algo_vars: List[ctk.StringVar] = []
        self.q_quantum_vars: List[ctk.StringVar] = []
        self.q_quantum_frames: List[ctk.CTkFrame] = []

        for idx in range(3):
            slot = ctk.CTkFrame(self.queue_config_banner, fg_color=SURFACE_BG, corner_radius=8)
            padx = (8 if idx == 0 else 4, 8 if idx == 2 else 4)
            slot.grid(row=0, column=idx, sticky="ew", padx=padx, pady=6)

            lbl = ctk.CTkLabel(
                slot,
                text=f"Q{idx}:",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                text_color="#93C5FD",
            )
            lbl.pack(side="left", padx=(8, 4), pady=5)
            self.q_title_labels.append(lbl)

            algo_var = ctk.StringVar(value=QUEUE_ALGORITHMS[0])
            self.q_algo_vars.append(algo_var)
            menu = ctk.CTkOptionMenu(
                slot,
                values=list(QUEUE_ALGORITHMS),
                variable=algo_var,
                command=lambda _val, q_idx=idx: self._on_queue_config_changed(q_idx),
                width=112,
                height=26,
                font=ctk.CTkFont(family="Segoe UI", size=11),
            )
            menu.pack(side="left", padx=(0, 4), pady=5)

            q_wrap = ctk.CTkFrame(slot, fg_color="transparent")
            ctk.CTkLabel(
                q_wrap,
                text="q=",
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                text_color=TEXT_MUTED,
            ).pack(side="left", padx=(2, 2))
            q_var = ctk.StringVar(value="3")
            self.q_quantum_vars.append(q_var)
            q_entry = ctk.CTkEntry(q_wrap, textvariable=q_var, width=38, height=26, justify="center")
            q_entry.pack(side="left", padx=(0, 6))
            q_entry.bind("<Return>", lambda _e: self._on_queue_quantum_edited())
            q_entry.bind("<FocusOut>", lambda _e: self._on_queue_quantum_edited())
            self.q_quantum_frames.append(q_wrap)

    def _build_main_body(self) -> None:
        self.main_body = ctk.CTkFrame(self, fg_color="transparent")
        body = self.main_body
        body.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        body.grid_columnconfigure(0, weight=0, minsize=350)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        left_panel = ctk.CTkFrame(body, fg_color=CARD_BG, corner_radius=12)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self._build_left_panel(left_panel)

        right_panel = ctk.CTkFrame(body, fg_color="transparent")
        right_panel.grid(row=0, column=1, sticky="nsew")
        self._build_right_panel(right_panel)

        self._on_algorithm_changed(self.algo_var.get())

    def _build_left_panel(self, parent: ctk.CTkFrame) -> None:
        top_row = ctk.CTkFrame(parent, fg_color="transparent")
        top_row.pack(fill="x", padx=12, pady=(12, 6))

        ctk.CTkLabel(
            top_row,
            text="Process Input",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkButton(
            top_row,
            text="Load Sample Data",
            command=lambda: self._load_sample_data(run_immediately=True),
            height=28,
            width=125,
            fg_color="#334155",
            hover_color="#475569",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
        ).pack(side="right")

        form = ctk.CTkFrame(parent, fg_color=SURFACE_BG, corner_radius=10)
        form.pack(fill="x", padx=12, pady=(0, 8))
        form.grid_columnconfigure(1, weight=1)

        self.pid_var = ctk.StringVar(value="P1")
        self.at_var = ctk.StringVar(value="0")
        self.bt_var = ctk.StringVar(value="4")
        self.prio_var = ctk.StringVar(value="1")

        self._add_form_row(form, 0, "Process ID:", self.pid_var)
        self._add_form_row(form, 1, "Arrival Time:", self.at_var)
        self._add_form_row(form, 2, "Burst Time:", self.bt_var)

        self.prio_label = ctk.CTkLabel(
            form,
            text="Priority (0 = highest):",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=TEXT_PRIMARY,
        )
        self.prio_entry = ctk.CTkEntry(form, textvariable=self.prio_var, height=28)
        self.prio_label.grid(row=3, column=0, sticky="w", padx=10, pady=(4, 8))
        self.prio_entry.grid(row=3, column=1, sticky="ew", padx=10, pady=(4, 8))

        btn_grid = ctk.CTkFrame(parent, fg_color="transparent")
        btn_grid.pack(fill="x", padx=12, pady=(0, 8))
        btn_grid.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            btn_grid,
            text="Add Process",
            command=self._add_process,
            height=30,
            fg_color="#2563EB",
            hover_color="#1D4ED8",
        ).grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=(0, 5))

        ctk.CTkButton(
            btn_grid,
            text="Update Selected",
            command=self._update_selected,
            height=30,
            fg_color="#0284C7",
            hover_color="#0369A1",
        ).grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=(0, 5))

        ctk.CTkButton(
            btn_grid,
            text="Delete Selected",
            command=self._delete_selected,
            height=30,
            fg_color="#DC2626",
            hover_color="#B91C1C",
        ).grid(row=1, column=0, sticky="ew", padx=(0, 4))

        ctk.CTkButton(
            btn_grid,
            text="Clear All",
            command=self._clear_all,
            height=30,
            fg_color="#475569",
            hover_color="#334155",
        ).grid(row=1, column=1, sticky="ew", padx=(4, 0))

        entered_lbl = ctk.CTkLabel(
            parent,
            text="Entered Processes (click empty space to deselect)",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=TEXT_PRIMARY,
        )
        entered_lbl.pack(anchor="w", padx=12, pady=(2, 4))

        table_wrap = ctk.CTkFrame(parent, fg_color=SURFACE_BG, corner_radius=10)
        table_wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.process_tree = ttk.Treeview(
            table_wrap,
            columns=("pid", "at", "bt", "prio"),
            show="headings",
            style="Dark.Treeview",
            selectmode="browse",
        )
        self.process_tree.heading("pid", text="PID")
        self.process_tree.heading("at", text="Arrival")
        self.process_tree.heading("bt", text="Burst")
        self.process_tree.heading("prio", text="Priority")

        self.process_tree.column("pid", width=65, anchor="center")
        self.process_tree.column("at", width=75, anchor="center")
        self.process_tree.column("bt", width=75, anchor="center")
        self.process_tree.column("prio", width=75, anchor="center")

        scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.process_tree.yview)
        self.process_tree.configure(yscrollcommand=scroll.set)
        self.process_tree.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        scroll.pack(side="right", fill="y", padx=(0, 4), pady=6)

        self.process_tree.bind("<<TreeviewSelect>>", self._on_process_row_selected)
        self.process_tree.bind("<Button-1>", self._on_process_tree_click)
        parent.bind("<Button-1>", lambda _e: self._deselect_process())
        entered_lbl.bind("<Button-1>", lambda _e: self._deselect_process())
        self.bind("<Escape>", lambda _e: self._deselect_process())

    def _add_form_row(
        self, parent: ctk.CTkFrame, row: int, label_text: str, var: ctk.StringVar
    ) -> None:
        pad_top = 8 if row == 0 else 4
        ctk.CTkLabel(
            parent,
            text=label_text,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=TEXT_PRIMARY,
        ).grid(row=row, column=0, sticky="w", padx=10, pady=(pad_top, 4))
        ctk.CTkEntry(parent, textvariable=var, height=28).grid(
            row=row, column=1, sticky="ew", padx=10, pady=(pad_top, 4)
        )

    def _build_right_panel(self, parent: ctk.CTkFrame) -> None:
        # 1. Summary Cards Row
        cards_row = ctk.CTkFrame(parent, fg_color="transparent")
        cards_row.pack(fill="x", pady=(0, 8))
        cards_row.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.card_avg_wt = self._create_metric_card(
            cards_row, 0, "Avg Waiting Time", "0.00", "#3B82F6"
        )
        self.card_avg_tat = self._create_metric_card(
            cards_row, 1, "Avg Turnaround Time", "0.00", "#10B981"
        )
        self.card_avg_rt = self._create_metric_card(
            cards_row, 2, "Avg Response Time", "0.00", "#F59E0B"
        )
        self.card_cpu_util = self._create_metric_card(
            cards_row, 3, "CPU Utilization", "0.0%", "#8B5CF6"
        )

        # 2. Gantt Chart + Live Simulation Monitor Card
        gantt_card = ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=12)
        gantt_card.pack(fill="x", pady=(0, 8))

        gantt_header = ctk.CTkFrame(gantt_card, fg_color="transparent")
        gantt_header.pack(fill="x", padx=14, pady=(10, 4))

        ctk.CTkLabel(
            gantt_header,
            text="Live Gantt Chart",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        self.gantt_legend_frame = ctk.CTkFrame(gantt_header, fg_color="transparent")
        self.gantt_legend_frame.pack(side="right")

        # Live CPU state strip
        live_strip = ctk.CTkFrame(gantt_card, fg_color="#172033", corner_radius=8)
        live_strip.pack(fill="x", padx=14, pady=(2, 6))

        self.clock_label = ctk.CTkLabel(
            live_strip,
            text="Clock: t = 0 / 0",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#38BDF8",
        )
        self.clock_label.pack(side="left", padx=(12, 16), pady=5)

        self.cpu_state_label = ctk.CTkLabel(
            live_strip,
            text="CPU: Idle",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#34D399",
        )
        self.cpu_state_label.pack(side="left", padx=(0, 16), pady=5)

        self.ready_queue_label = ctk.CTkLabel(
            live_strip,
            text="Ready: []",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color=TEXT_MUTED,
        )
        self.ready_queue_label.pack(side="left", pady=5)

        canvas_wrap = ctk.CTkFrame(gantt_card, fg_color=SURFACE_BG, corner_radius=10)
        canvas_wrap.pack(fill="x", padx=14, pady=(0, 10))

        self.gantt_canvas = tk.Canvas(
            canvas_wrap,
            height=120,
            bg=SURFACE_BG,
            highlightthickness=0,
        )
        self.gantt_hscroll = ttk.Scrollbar(
            canvas_wrap, orient="horizontal", command=self.gantt_canvas.xview
        )
        self.gantt_canvas.configure(xscrollcommand=self.gantt_hscroll.set)
        self.gantt_canvas.pack(fill="x", expand=True, padx=8, pady=(6, 2))
        self.gantt_hscroll.pack(fill="x", padx=8, pady=(0, 6))
        self.gantt_canvas.bind("<Configure>", lambda _e: self._render_current_tick())

        # 3. Results Table Card
        results_card = ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=12)
        results_card.pack(fill="both", expand=True)

        ctk.CTkLabel(
            results_card,
            text="Process Execution Results",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=14, pady=(10, 4))

        res_wrap = ctk.CTkFrame(results_card, fg_color=SURFACE_BG, corner_radius=10)
        res_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 12))

        self.results_tree = ttk.Treeview(
            res_wrap,
            columns=("pid", "at", "bt", "prio", "status", "rem", "ct", "tat", "wt", "rt"),
            show="headings",
            style="Dark.Treeview",
        )
        col_specs = {
            "pid": ("Process", 60),
            "at": ("AT", 46),
            "bt": ("BT", 46),
            "prio": ("Prio", 46),
            "status": ("Status", 86),
            "rem": ("Rem", 46),
            "ct": ("CT", 52),
            "tat": ("TAT", 52),
            "wt": ("WT", 52),
            "rt": ("RT", 52),
        }
        for col, (heading, width) in col_specs.items():
            self.results_tree.heading(col, text=heading)
            self.results_tree.column(col, width=width, anchor="center")

        self.results_tree.tag_configure("running", background="#1E3A8A", foreground="#FFFFFF")
        self.results_tree.tag_configure("completed", background="#14532D", foreground="#ECFDF5")

        res_scroll = ttk.Scrollbar(res_wrap, orient="vertical", command=self.results_tree.yview)
        self.results_tree.configure(yscrollcommand=res_scroll.set)
        self.results_tree.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        res_scroll.pack(side="right", fill="y", padx=(0, 4), pady=6)

    def _create_metric_card(
        self,
        parent: ctk.CTkFrame,
        col: int,
        title: str,
        initial_value: str,
        accent_color: str,
    ) -> ctk.CTkLabel:
        padx = (0, 8) if col < 3 else (0, 0)
        card = ctk.CTkFrame(parent, fg_color=CARD_BG, corner_radius=12)
        card.grid(row=0, column=col, sticky="ew", padx=padx)

        bar = ctk.CTkFrame(card, fg_color=accent_color, height=4, corner_radius=2)
        bar.pack(fill="x", padx=12, pady=(8, 4))

        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=TEXT_MUTED,
        ).pack(anchor="w", padx=12)

        value_label = ctk.CTkLabel(
            card,
            text=initial_value,
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=TEXT_PRIMARY,
        )
        value_label.pack(anchor="w", padx=12, pady=(1, 10))
        return value_label

    # ------------------------------------------------------------------
    # Dynamic Controls & Process CRUD
    # ------------------------------------------------------------------

    def _on_algorithm_changed(self, algo_name: str) -> None:
        self._stop_animation()
        meta = ALGORITHMS[algo_name]
        self.desc_label.configure(text=str(meta["description"]))

        if meta["uses_quantum"]:
            self.quantum_frame.pack(side="left", before=self.play_btn)
        else:
            self.quantum_frame.pack_forget()

        if meta.get("uses_queues"):
            self._load_queue_config_into_ui(str(meta["key"]))
            self.queue_config_banner.pack(fill="x", padx=14, pady=(0, 6), before=self.main_body)
        else:
            self.queue_config_banner.pack_forget()

        uses_priority = bool(meta["uses_priority"])
        if uses_priority:
            self.prio_label.grid(row=3, column=0, sticky="w", padx=10, pady=(4, 8))
            self.prio_entry.grid(row=3, column=1, sticky="ew", padx=10, pady=(4, 8))
            self.process_tree.configure(displaycolumns=("pid", "at", "bt", "prio"))
            self.results_tree.configure(
                displaycolumns=("pid", "at", "bt", "prio", "status", "rem", "ct", "tat", "wt", "rt")
            )
        else:
            self.prio_label.grid_forget()
            self.prio_entry.grid_forget()
            self.process_tree.configure(displaycolumns=("pid", "at", "bt"))
            self.results_tree.configure(
                displaycolumns=("pid", "at", "bt", "status", "rem", "ct", "tat", "wt", "rt")
            )

        if self.processes:
            self._prepare_simulation(jump_to_end=True, silent_errors=True)

    def _load_queue_config_into_ui(self, algo_key: str) -> None:
        self._syncing_queue_ui = True
        try:
            labels = (
                ("Q0 [0-1]:", "Q1 [2-3]:", "Q2 [4+]:")
                if algo_key == "mlq"
                else ("Q0 (Entry):", "Q1 (Lvl 2):", "Q2 (Lvl 3):")
            )
            configs = self.mlq_configs if algo_key == "mlq" else self.mlfq_configs
            for idx in range(3):
                self.q_title_labels[idx].configure(text=labels[idx])
                self.q_algo_vars[idx].set(configs[idx].algorithm)
                self.q_quantum_vars[idx].set(str(configs[idx].quantum))
                if configs[idx].algorithm == "Round Robin":
                    self.q_quantum_frames[idx].pack(side="left")
                else:
                    self.q_quantum_frames[idx].pack_forget()
        finally:
            self._syncing_queue_ui = False

    def _read_queue_configs_from_ui(self, algo_key: str) -> Optional[List[QueueConfig]]:
        configs: List[QueueConfig] = []
        for idx in range(3):
            algo = self.q_algo_vars[idx].get()
            q_val = 2
            if algo == "Round Robin":
                raw = self.q_quantum_vars[idx].get().strip()
                try:
                    q_val = int(raw)
                except ValueError:
                    messagebox.showerror(
                        "Invalid Queue Quantum",
                        f"Q{idx} Time Quantum must be a positive integer.",
                    )
                    return None
                if q_val <= 0:
                    messagebox.showerror(
                        "Invalid Queue Quantum",
                        f"Q{idx} Time Quantum must be greater than 0.",
                    )
                    return None
            else:
                try:
                    q_val = max(1, int(self.q_quantum_vars[idx].get().strip() or "2"))
                except ValueError:
                    q_val = 2
            configs.append(QueueConfig(algorithm=algo, quantum=q_val))

        if algo_key == "mlq":
            self.mlq_configs = configs
        else:
            self.mlfq_configs = configs
        return configs

    def _on_queue_config_changed(self, q_idx: int) -> None:
        if self._syncing_queue_ui:
            return
        if self.q_algo_vars[q_idx].get() == "Round Robin":
            self.q_quantum_frames[q_idx].pack(side="left")
        else:
            self.q_quantum_frames[q_idx].pack_forget()

        algo_key = str(ALGORITHMS[self.algo_var.get()]["key"])
        if algo_key in ("mlq", "mlfq"):
            self._read_queue_configs_from_ui(algo_key)
            if self.processes:
                self._prepare_simulation(jump_to_end=True, silent_errors=True)

    def _on_queue_quantum_edited(self) -> None:
        algo_key = str(ALGORITHMS[self.algo_var.get()]["key"])
        if algo_key in ("mlq", "mlfq") and self.processes:
            self._prepare_simulation(jump_to_end=True, silent_errors=True)

    def _parse_form_process(self) -> Optional[Process]:
        pid = self.pid_var.get().strip()
        if not pid:
            messagebox.showerror("Invalid Input", "Process ID cannot be empty.")
            return None
        if pid.upper() == "IDLE":
            messagebox.showerror("Invalid Input", "'IDLE' is reserved and cannot be used as a PID.")
            return None

        try:
            at = int(self.at_var.get().strip())
            bt = int(self.bt_var.get().strip())
            prio = int(self.prio_var.get().strip() or "0")
        except ValueError:
            messagebox.showerror(
                "Invalid Input",
                "Arrival Time, Burst Time, and Priority must be whole integers.",
            )
            return None

        if at < 0:
            messagebox.showerror("Invalid Input", "Arrival Time cannot be negative.")
            return None
        if bt <= 0:
            messagebox.showerror("Invalid Input", "Burst Time must be greater than 0.")
            return None
        if prio < 0:
            messagebox.showerror("Invalid Input", "Priority cannot be negative.")
            return None

        return Process(pid=pid, arrival_time=at, burst_time=bt, priority=prio)

    def _next_suggested_pid(self) -> str:
        existing = {p.pid for p in self.processes}
        idx = len(self.processes) + 1
        while f"P{idx}" in existing:
            idx += 1
        return f"P{idx}"

    def _refresh_process_table(self) -> None:
        for item in self.process_tree.get_children():
            self.process_tree.delete(item)
        for idx, p in enumerate(self.processes):
            self.process_tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(p.pid, p.arrival_time, p.burst_time, p.priority),
            )

    def _on_process_row_selected(self, _event: Optional[tk.Event]) -> None:
        sel = self.process_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        proc = self.processes[idx]
        self.pid_var.set(proc.pid)
        self.at_var.set(str(proc.arrival_time))
        self.bt_var.set(str(proc.burst_time))
        self.prio_var.set(str(proc.priority))

    def _on_process_tree_click(self, event: tk.Event) -> None:
        row_id = self.process_tree.identify_row(event.y)
        region = self.process_tree.identify_region(event.x, event.y)
        if not row_id and region != "heading":
            self._deselect_process()

    def _deselect_process(self) -> None:
        sel = self.process_tree.selection()
        if sel:
            self.process_tree.selection_remove(*sel)
        self.pid_var.set(self._next_suggested_pid())

    def _add_process(self) -> None:
        proc = self._parse_form_process()
        if proc is None:
            return
        if any(p.pid == proc.pid for p in self.processes):
            messagebox.showerror("Duplicate PID", f"Process '{proc.pid}' already exists.")
            return

        self.processes.append(proc)
        self._refresh_process_table()
        self._deselect_process()
        self._prepare_simulation(jump_to_end=True, silent_errors=True)

    def _update_selected(self) -> None:
        sel = self.process_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select a process row in the table to update.")
            return
        idx = int(sel[0])
        proc = self._parse_form_process()
        if proc is None:
            return
        if any(i != idx and p.pid == proc.pid for i, p in enumerate(self.processes)):
            messagebox.showerror("Duplicate PID", f"Another process already uses '{proc.pid}'.")
            return

        self.processes[idx] = proc
        self._refresh_process_table()
        self.process_tree.selection_set(str(idx))
        self._prepare_simulation(jump_to_end=True, silent_errors=True)

    def _delete_selected(self) -> None:
        sel = self.process_tree.selection()
        if not sel:
            messagebox.showwarning("No Selection", "Select a process row in the table to delete.")
            return
        idx = int(sel[0])
        del self.processes[idx]
        self._refresh_process_table()
        self.pid_var.set(self._next_suggested_pid())
        if self.processes:
            self._prepare_simulation(jump_to_end=True, silent_errors=True)
        else:
            self._clear_outputs()

    def _clear_all(self) -> None:
        self._stop_animation()
        self.processes.clear()
        self._refresh_process_table()
        self.pid_var.set("P1")
        self._clear_outputs()

    def _clear_outputs(self) -> None:
        self.last_result = None
        self.current_clock = 0
        self.total_clock = 0
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.gantt_canvas.delete("all")
        for w in self.gantt_legend_frame.winfo_children():
            w.destroy()
        self.clock_label.configure(text="Clock: t = 0 / 0")
        self.cpu_state_label.configure(text="CPU: Idle")
        self.ready_queue_label.configure(text="Ready: []")
        self.card_avg_wt.configure(text="0.00")
        self.card_avg_tat.configure(text="0.00")
        self.card_avg_rt.configure(text="0.00")
        self.card_cpu_util.configure(text="0.0%")

    def _load_sample_data(self, run_immediately: bool = False) -> None:
        self._stop_animation()
        self.processes = get_sample_processes()
        self._refresh_process_table()
        self.pid_var.set(self._next_suggested_pid())
        if run_immediately:
            self._prepare_simulation(jump_to_end=True)

    # ------------------------------------------------------------------
    # Simulation Engine & Live Playback
    # ------------------------------------------------------------------

    def _parse_quantum(self) -> Optional[int]:
        raw = self.quantum_var.get().strip()
        try:
            q = int(raw)
        except ValueError:
            messagebox.showerror("Invalid Quantum", "Time Quantum must be a positive integer.")
            return None
        if q <= 0:
            messagebox.showerror("Invalid Quantum", "Time Quantum must be greater than 0.")
            return None
        return q

    def _prepare_simulation(
        self, jump_to_end: bool = False, silent_errors: bool = False
    ) -> bool:
        """Validate inputs, compute the SimulationResult, and render tick 0 or total_time."""
        self._stop_animation()
        algo_name = self.algo_var.get()
        meta = ALGORITHMS[algo_name]
        quantum: Optional[int] = None
        queue_configs: Optional[List[QueueConfig]] = None

        if meta["uses_quantum"]:
            quantum = self._parse_quantum()
            if quantum is None:
                return False

        if meta.get("uses_queues"):
            queue_configs = self._read_queue_configs_from_ui(str(meta["key"]))
            if queue_configs is None:
                return False

        try:
            result = run_algorithm(
                algo_name,
                self.processes,
                quantum=quantum,
                queue_configs=queue_configs,
            )
        except ValueError as exc:
            if not silent_errors:
                messagebox.showerror("Simulation Error", str(exc))
            return False

        self.last_result = result
        self.total_clock = result.gantt[-1].end if result.gantt else 0
        self.current_clock = self.total_clock if jump_to_end else 0

        self._assign_pid_colors()
        self._update_gantt_legend()
        self._render_current_tick()
        return True

    def _toggle_play(self) -> None:
        if self.is_playing:
            self._stop_animation()
            return

        # Recompute fresh simulation if none exists or inputs changed, or replay from 0 if finished
        if self.last_result is None or self.current_clock >= self.total_clock:
            if not self._prepare_simulation(jump_to_end=False):
                return

        self.is_playing = True
        self.play_btn.configure(text="⏸ Pause", fg_color="#D97706", hover_color="#B45309")
        self._schedule_next_tick()

    def _stop_animation(self) -> None:
        self.is_playing = False
        if self._after_id is not None:
            try:
                self.after_cancel(self._after_id)
            except tk.TclError:
                pass
            self._after_id = None
        if hasattr(self, "play_btn"):
            self.play_btn.configure(text="▶ Simulate", fg_color="#10B981", hover_color="#059669")

    def _schedule_next_tick(self) -> None:
        if not self.is_playing:
            return
        delay = SPEED_DELAY_MS.get(self.speed_var.get(), 450)
        self._after_id = self.after(delay, self._advance_animation_tick)

    def _advance_animation_tick(self) -> None:
        self._after_id = None
        if not self.is_playing or not self.last_result:
            return
        if self.current_clock < self.total_clock:
            self.current_clock += 1
            self._render_current_tick()

        if self.current_clock >= self.total_clock:
            self._stop_animation()
        else:
            self._schedule_next_tick()

    def _step_once(self) -> None:
        self._stop_animation()
        if self.last_result is None or self.current_clock >= self.total_clock:
            if not self._prepare_simulation(jump_to_end=False):
                return
        if self.current_clock < self.total_clock:
            self.current_clock += 1
            self._render_current_tick()

    def _run_instant(self) -> None:
        self._prepare_simulation(jump_to_end=True)

    def _reset_simulation(self) -> None:
        self._prepare_simulation(jump_to_end=False)

    def _compare_all(self) -> None:
        self._stop_animation()
        quantum = self._parse_quantum()
        if quantum is None:
            return
        algo_key = str(ALGORITHMS[self.algo_var.get()]["key"])
        if algo_key in ("mlq", "mlfq"):
            if self._read_queue_configs_from_ui(algo_key) is None:
                return
        try:
            all_results = compare_all_algorithms(
                self.processes,
                quantum=quantum,
                mlq_configs=self.mlq_configs,
                mlfq_configs=self.mlfq_configs,
            )
        except ValueError as exc:
            messagebox.showerror("Comparison Error", str(exc))
            return
        ComparisonWindow(self, all_results, quantum=quantum)

    # ------------------------------------------------------------------
    # Rendering (Summary Cards, Live Strip, Gantt Chart, Results Table)
    # ------------------------------------------------------------------

    def _assign_pid_colors(self) -> None:
        self.pid_colors = {}
        for idx, proc in enumerate(self.processes):
            self.pid_colors[proc.pid] = PROCESS_COLORS[idx % len(PROCESS_COLORS)]

    def _render_current_tick(self) -> None:
        if not self.last_result:
            return

        snap = get_snapshot_at_time(self.last_result, self.current_clock)
        self._update_live_strip(snap)
        self._update_results_table(snap)
        self._update_summary_cards(self.last_result, snap)
        self._draw_gantt(snap.partial_gantt, snap.total_time)

    def _update_live_strip(self, snap: SimulationSnapshot) -> None:
        self.clock_label.configure(text=f"Clock: t = {snap.current_time} / {snap.total_time}")
        self.cpu_state_label.configure(text=f"CPU: {snap.cpu_status}")
        ready_text = ", ".join(snap.ready_pids) if snap.ready_pids else "Empty"
        self.ready_queue_label.configure(text=f"Ready Queue: [{ready_text}]")

    def _update_summary_cards(
        self, result: SimulationResult, snap: SimulationSnapshot
    ) -> None:
        if snap.is_finished:
            self.card_avg_wt.configure(text=f"{result.avg_waiting_time:.2f}")
            self.card_avg_tat.configure(text=f"{result.avg_turnaround_time:.2f}")
            self.card_avg_rt.configure(text=f"{result.avg_response_time:.2f}")
            self.card_cpu_util.configure(text=f"{result.cpu_utilization:.1f}%")
            return

        completed = [ps for ps in snap.process_snapshots if ps.status == "Completed"]
        if completed:
            avg_wt = sum(ps.waiting_time or 0 for ps in completed) / len(completed)
            avg_tat = sum(ps.turnaround_time or 0 for ps in completed) / len(completed)
            self.card_avg_wt.configure(text=f"{avg_wt:.2f}")
            self.card_avg_tat.configure(text=f"{avg_tat:.2f}")
        else:
            self.card_avg_wt.configure(text="--")
            self.card_avg_tat.configure(text="--")

        responded = [ps for ps in snap.process_snapshots if ps.response_time is not None]
        if responded:
            avg_rt = sum(ps.response_time or 0 for ps in responded) / len(responded)
            self.card_avg_rt.configure(text=f"{avg_rt:.2f}")
        else:
            self.card_avg_rt.configure(text="--")

        busy = sum(b.duration for b in snap.partial_gantt if b.pid != "IDLE")
        util = (busy / snap.current_time * 100.0) if snap.current_time > 0 else 0.0
        self.card_cpu_util.configure(text=f"{util:.1f}%")

    def _update_results_table(self, snap: SimulationSnapshot) -> None:
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        for ps in snap.process_snapshots:
            tag = ""
            if ps.status == "Running":
                tag = "running"
            elif ps.status == "Completed":
                tag = "completed"

            self.results_tree.insert(
                "",
                "end",
                values=(
                    ps.pid,
                    ps.arrival_time,
                    ps.burst_time,
                    ps.priority,
                    ps.status,
                    ps.remaining_time,
                    ps.completion_time if ps.completion_time is not None else "-",
                    ps.turnaround_time if ps.turnaround_time is not None else "-",
                    ps.waiting_time if ps.waiting_time is not None else "-",
                    ps.response_time if ps.response_time is not None else "-",
                ),
                tags=(tag,),
            )

    def _update_gantt_legend(self) -> None:
        for w in self.gantt_legend_frame.winfo_children():
            w.destroy()

        items = list(self.pid_colors.items())
        if self.last_result and any(b.pid == "IDLE" for b in self.last_result.gantt):
            items.append(("IDLE", IDLE_COLOR))

        for pid, color in items:
            swatch = tk.Canvas(
                self.gantt_legend_frame, width=11, height=11, bg=CARD_BG, highlightthickness=0
            )
            swatch.create_rectangle(0, 0, 11, 11, fill=color, outline="")
            swatch.pack(side="left", padx=(8, 3))
            ctk.CTkLabel(
                self.gantt_legend_frame,
                text=pid,
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color=TEXT_MUTED,
            ).pack(side="left")

    def _draw_gantt(self, blocks: List[GanttBlock], total_time: int) -> None:
        canvas = self.gantt_canvas
        canvas.delete("all")
        if total_time <= 0 or not self.last_result:
            return

        canvas_w = max(canvas.winfo_width(), 560)
        margin_x = 22
        usable_w = canvas_w - 2 * margin_x

        # Compute full-timeline geometry so blocks stay aligned while animating left-to-right.
        full_blocks = self.last_result.gantt
        full_widths = [max(38.0, (b.duration / total_time) * usable_w) for b in full_blocks]
        if sum(full_widths) < usable_w:
            scale = usable_w / sum(full_widths)
            full_widths = [w * scale for w in full_widths]

        # Build time-to-x mapping along the full Gantt chart
        def time_to_x(t_val: int) -> float:
            x = float(margin_x)
            for fb, fw in zip(full_blocks, full_widths):
                if t_val <= fb.start:
                    return x
                if t_val >= fb.end:
                    x += fw
                else:
                    frac = (t_val - fb.start) / fb.duration
                    return x + fw * frac
            return x

        bar_y0, bar_y1 = 18, 76
        total_draw_w = max(usable_w, sum(full_widths))

        # Faint track background showing full schedule horizon
        canvas.create_rectangle(
            margin_x,
            bar_y0,
            margin_x + sum(full_widths),
            bar_y1,
            fill="#1E293B",
            outline="#334155",
            width=1,
        )

        if not blocks:
            canvas.create_text(
                margin_x + sum(full_widths) / 2,
                (bar_y0 + bar_y1) / 2,
                text="Ready — press ▶ Simulate or ⏭ Step",
                fill=TEXT_MUTED,
                font=("Segoe UI", 11),
            )
            canvas.configure(scrollregion=(0, 0, total_draw_w + 2 * margin_x, 112))
            return

        canvas.create_text(
            time_to_x(blocks[0].start),
            bar_y1 + 16,
            text=str(blocks[0].start),
            fill=TEXT_MUTED,
            font=("Segoe UI", 9, "bold"),
        )

        for block in blocks:
            x0 = time_to_x(block.start)
            x1 = time_to_x(block.end)
            is_idle = block.pid == "IDLE"
            fill_color = IDLE_COLOR if is_idle else self.pid_colors.get(block.pid, "#3B82F6")

            canvas.create_rectangle(
                x0,
                bar_y0,
                x1,
                bar_y1,
                fill=fill_color,
                outline=BG_DARK,
                width=2,
                stipple="gray50" if is_idle else "",
            )

            block_w = x1 - x0
            label = block.pid
            if block.queue_level is not None and not is_idle and block_w >= 54:
                label = f"{block.pid} [Q{block.queue_level}]"

            if block_w >= 22:
                canvas.create_text(
                    (x0 + x1) / 2,
                    (bar_y0 + bar_y1) / 2 - 6,
                    text=label,
                    fill="#FFFFFF",
                    font=("Segoe UI", 10, "bold"),
                )
                canvas.create_text(
                    (x0 + x1) / 2,
                    (bar_y0 + bar_y1) / 2 + 10,
                    text=f"({block.duration}u)",
                    fill="#E2E8F0",
                    font=("Segoe UI", 8),
                )

            canvas.create_line(x1, bar_y1, x1, bar_y1 + 6, fill="#64748B")
            canvas.create_text(
                x1,
                bar_y1 + 16,
                text=str(block.end),
                fill=TEXT_MUTED,
                font=("Segoe UI", 9, "bold"),
            )

        canvas.configure(scrollregion=(0, 0, total_draw_w + 2 * margin_x, 112))


if __name__ == "__main__":
    CPUSchedulerApp().mainloop()
