from __future__ import annotations

import platform
import subprocess
import sys
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from autodesk_controller.bindings import (
    ACTION_TYPES,
    MOUSE_BUTTON_OPTIONS,
    SPECIAL_ACTION_OPTIONS,
    ActionBinding,
    AppBindings,
    RightStickBinding,
    StickMoveBinding,
    TriggerBindings,
    load_bindings,
    save_bindings,
    write_antimicrox_profile,
    write_macos_runtime_config,
)


# ---------------------------------------------------------------------------
# Aesthetic system — phosphor console / aerospace HUD
# ---------------------------------------------------------------------------

_PLATFORM = platform.system()
if _PLATFORM == "Darwin":
    FAMILY_DISPLAY = "Helvetica Neue"
    FAMILY_TEXT = "Helvetica Neue"
    FAMILY_MONO = "Menlo"
elif _PLATFORM == "Windows":
    FAMILY_DISPLAY = "Segoe UI"
    FAMILY_TEXT = "Segoe UI"
    FAMILY_MONO = "Consolas"
else:
    FAMILY_DISPLAY = "DejaVu Sans"
    FAMILY_TEXT = "DejaVu Sans"
    FAMILY_MONO = "DejaVu Sans Mono"


THEME = {
    "bg": "#070b13",
    "panel": "#0d141f",
    "panel_alt": "#121a28",
    "panel_high": "#172132",
    "panel_edge": "#1f2c43",
    "rail": "#080d16",
    "canvas": "#05080f",
    "canvas_grid": "#0c1422",
    "text": "#eaf1fb",
    "text_dim": "#a9b8d0",
    "muted": "#5c6e89",
    "muted_low": "#3a475e",
    "amber": "#ffb547",
    "amber_dim": "#8a5a1c",
    "phosphor": "#5af0a8",
    "phosphor_dim": "#1f5238",
    "danger": "#ff5d77",
    "danger_dim": "#3d1422",
    "input": "#0a121e",
    "hairline": "#1c2a40",
}

# Authentic Xbox face button colors
XBOX_FACE = {
    "a": "#16a34a",  # green
    "b": "#e2433a",  # red
    "x": "#3b82f6",  # blue
    "y": "#eab308",  # yellow
}

# Category accents for non-face hotspots
CATEGORY_COLORS = {
    "buttons": "#7fb8ff",
    "dpad": "#c8a2ff",
    "right_stick": "#ff9bb5",
    "triggers": "#5af0a8",
    "system": "#ffd28a",
}

HOTSPOT_META: dict[str, tuple[str, str]] = {
    "a": ("A", "buttons"),
    "b": ("B", "buttons"),
    "x": ("X", "buttons"),
    "y": ("Y", "buttons"),
    "lb": ("LB", "buttons"),
    "rb": ("RB", "buttons"),
    "back": ("View", "system"),
    "start": ("Menu", "system"),
    "guide": ("Xbox", "system"),
    "left_stick_press": ("LS", "buttons"),
    "right_stick_press": ("RS", "buttons"),
    "dpad_up": ("D-pad ↑", "dpad"),
    "dpad_down": ("D-pad ↓", "dpad"),
    "dpad_left": ("D-pad ←", "dpad"),
    "dpad_right": ("D-pad →", "dpad"),
    "right_stick_up": ("RS ↑", "right_stick"),
    "right_stick_down": ("RS ↓", "right_stick"),
    "right_stick_left": ("RS ←", "right_stick"),
    "right_stick_right": ("RS →", "right_stick"),
    "trigger_left": ("LT", "triggers"),
    "trigger_right": ("RT", "triggers"),
}

HOTSPOT_ORDER = list(HOTSPOT_META.keys())


# ---------------------------------------------------------------------------
# Inspector
# ---------------------------------------------------------------------------


class ActionInspector:
    def __init__(self, parent: ttk.Frame, on_change) -> None:
        self.on_change = on_change
        self.current_key: str | None = None
        self.frame = ttk.Frame(parent, style="Panel.TFrame", padding=(22, 20))

        self.title_var = tk.StringVar(value="Select a control")
        self.kicker_var = tk.StringVar(value="INSPECTOR · IDLE")
        self.meta_var = tk.StringVar(
            value="Click any hotspot on the controller to remap it."
        )
        self.summary_var = tk.StringVar(value="—")
        self.summary_detail_var = tk.StringVar(value="No control selected")
        self.label_var = tk.StringVar()
        self.type_var = tk.StringVar(value=ACTION_TYPES[0])
        self.keys_var = tk.StringVar()
        self.mouse_button_var = tk.StringVar(value=MOUSE_BUTTON_OPTIONS[0])
        self.delta_y_var = tk.IntVar(value=0)
        self.threshold_var = tk.DoubleVar(value=0.45)
        self.special_var = tk.StringVar(value=SPECIAL_ACTION_OPTIONS[0])

        self._build()

    # -- build --------------------------------------------------------------

    def _build(self) -> None:
        kicker = ttk.Label(
            self.frame, textvariable=self.kicker_var, style="Kicker.TLabel"
        )
        kicker.pack(anchor="w")

        ttk.Label(
            self.frame, textvariable=self.title_var, style="InspectorTitle.TLabel"
        ).pack(anchor="w", pady=(2, 4))
        ttk.Label(
            self.frame,
            textvariable=self.meta_var,
            style="Meta.TLabel",
            wraplength=320,
        ).pack(anchor="w")

        # Hero summary card
        hero = tk.Frame(
            self.frame,
            bg=THEME["panel_high"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        hero.pack(fill=tk.X, pady=(18, 18), ipady=14, ipadx=16)
        ttk.Label(hero, text="CURRENT MAPPING", style="Kicker.TLabel").pack(
            anchor="w", padx=14, pady=(4, 2)
        )
        ttk.Label(
            hero,
            textvariable=self.summary_var,
            style="InspectorSummary.TLabel",
            wraplength=300,
            justify="left",
        ).pack(anchor="w", padx=14, pady=(2, 2))
        ttk.Label(
            hero,
            textvariable=self.summary_detail_var,
            style="InspectorSummaryDim.TLabel",
            wraplength=300,
            justify="left",
        ).pack(anchor="w", padx=14, pady=(0, 4))

        form = ttk.Frame(self.frame, style="Panel.TFrame")
        form.pack(fill=tk.BOTH, expand=True)

        self._labeled_entry(form, "ACTION LABEL", self.label_var).pack(
            fill=tk.X, pady=(0, 14)
        )

        ttk.Label(form, text="BEHAVIOR", style="FieldLabel.TLabel").pack(anchor="w")
        self.type_combo = ttk.Combobox(
            form,
            textvariable=self.type_var,
            values=ACTION_TYPES,
            state="readonly",
            style="Dark.TCombobox",
        )
        self.type_combo.pack(fill=tk.X, pady=(6, 14))
        self.type_combo.bind(
            "<<ComboboxSelected>>", lambda _e: self._handle_change()
        )

        self.keys_field = self._labeled_entry(
            form,
            "KEYS · MODIFIERS",
            self.keys_var,
            hint="Comma-separated. Example: control, shift, p",
        )
        self.keys_field.pack(fill=tk.X, pady=(0, 14))

        self.mouse_field = ttk.Frame(form, style="Panel.TFrame")
        ttk.Label(
            self.mouse_field, text="MOUSE BUTTON", style="FieldLabel.TLabel"
        ).pack(anchor="w")
        self.mouse_combo = ttk.Combobox(
            self.mouse_field,
            textvariable=self.mouse_button_var,
            values=MOUSE_BUTTON_OPTIONS,
            state="readonly",
            style="Dark.TCombobox",
        )
        self.mouse_combo.pack(fill=tk.X, pady=(6, 0))
        self.mouse_combo.bind(
            "<<ComboboxSelected>>", lambda _e: self._handle_change()
        )
        self.mouse_field.pack(fill=tk.X, pady=(0, 14))

        threshold_row = ttk.Frame(form, style="Panel.TFrame")
        threshold_row.pack(fill=tk.X, pady=(0, 14))
        threshold_row.columnconfigure(0, weight=1)
        threshold_row.columnconfigure(1, weight=1)

        self.delta_field = ttk.Frame(threshold_row, style="Panel.TFrame")
        ttk.Label(
            self.delta_field, text="SCROLL Δ", style="FieldLabel.TLabel"
        ).pack(anchor="w")
        self.delta_spin = ttk.Spinbox(
            self.delta_field,
            from_=-50,
            to=50,
            increment=1,
            textvariable=self.delta_y_var,
            style="Dark.TSpinbox",
        )
        self.delta_spin.pack(fill=tk.X, pady=(6, 0))
        self.delta_field.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.threshold_field = ttk.Frame(threshold_row, style="Panel.TFrame")
        ttk.Label(
            self.threshold_field,
            text="ACTIVATION",
            style="FieldLabel.TLabel",
        ).pack(anchor="w")
        self.threshold_spin = ttk.Spinbox(
            self.threshold_field,
            from_=0.0,
            to=1.0,
            increment=0.05,
            textvariable=self.threshold_var,
            format="%.2f",
            style="Dark.TSpinbox",
        )
        self.threshold_spin.pack(fill=tk.X, pady=(6, 0))
        self.threshold_field.grid(row=0, column=1, sticky="ew")

        self.special_field = ttk.Frame(form, style="Panel.TFrame")
        ttk.Label(
            self.special_field, text="SPECIAL ACTION", style="FieldLabel.TLabel"
        ).pack(anchor="w")
        self.special_combo = ttk.Combobox(
            self.special_field,
            textvariable=self.special_var,
            values=SPECIAL_ACTION_OPTIONS,
            state="readonly",
            style="Dark.TCombobox",
        )
        self.special_combo.pack(fill=tk.X, pady=(6, 0))
        self.special_combo.bind(
            "<<ComboboxSelected>>", lambda _e: self._handle_change()
        )
        self.special_field.pack(fill=tk.X)

        for variable in (
            self.label_var,
            self.keys_var,
            self.mouse_button_var,
            self.delta_y_var,
            self.threshold_var,
            self.special_var,
        ):
            variable.trace_add("write", lambda *_: self._handle_change())

        self.sync_state()

    def _labeled_entry(
        self,
        parent: ttk.Frame,
        label: str,
        variable: tk.Variable,
        *,
        hint: str | None = None,
    ) -> ttk.Frame:
        frame = ttk.Frame(parent, style="Panel.TFrame")
        ttk.Label(frame, text=label, style="FieldLabel.TLabel").pack(anchor="w")
        ttk.Entry(frame, textvariable=variable, style="Dark.TEntry").pack(
            fill=tk.X, pady=(6, 0)
        )
        if hint:
            ttk.Label(
                frame, text=hint, style="Hint.TLabel", wraplength=320
            ).pack(anchor="w", pady=(6, 0))
        return frame

    # -- public api ---------------------------------------------------------

    def select(self, key: str, action: ActionBinding) -> None:
        self.current_key = key
        title, category = HOTSPOT_META[key]
        self.title_var.set(title)
        self.kicker_var.set(f"INSPECTOR · {category.replace('_', ' ').upper()}")
        self.meta_var.set(
            {
                "buttons": "Face and shoulder buttons fire once or hold while pressed.",
                "system": "View, Menu and the Xbox guide button. Reserve carefully.",
                "dpad": "D-pad navigation actions tap once per press.",
                "right_stick": "Right-stick directions stay active while held.",
                "triggers": "Triggers can scroll continuously or hold a modifier.",
            }[category]
        )
        self.set_action(action)

    def set_action(self, action: ActionBinding) -> None:
        self.label_var.set(action.label)
        self.type_var.set(action.type)
        keys = action.keys or ([action.key] if action.key else [])
        self.keys_var.set(", ".join(keys))
        self.mouse_button_var.set(action.mouse_button or MOUSE_BUTTON_OPTIONS[0])
        self.delta_y_var.set(action.delta_y or 0)
        self.threshold_var.set(action.threshold if action.threshold is not None else 0.45)
        self.special_var.set(action.special or SPECIAL_ACTION_OPTIONS[0])
        self.sync_state()
        self._refresh_summary()

    def get_action(self) -> ActionBinding:
        action_type = self.type_var.get()
        keys = [item.strip() for item in self.keys_var.get().split(",") if item.strip()]
        return ActionBinding(
            type=action_type,  # type: ignore[arg-type]
            label=self.label_var.get().strip() or "Unnamed Action",
            key=keys[0] if len(keys) == 1 else None,
            keys=keys or None,
            mouse_button=self.mouse_button_var.get()
            if action_type.startswith("mouse_button")
            else None,
            delta_y=self.delta_y_var.get() if action_type == "scroll" else None,
            threshold=self.threshold_var.get() if action_type == "scroll" else None,
            special=self.special_var.get() if action_type == "special_tap" else None,
        )

    def sync_state(self) -> None:
        action_type = self.type_var.get()
        keys_enabled = action_type in {
            "key_tap",
            "key_hold",
            "key_combo_tap",
            "key_combo_hold",
        }
        entry = self.keys_field.winfo_children()[1]
        entry.configure(state="normal" if keys_enabled else "disabled")
        self.mouse_combo.configure(
            state="readonly" if action_type.startswith("mouse_button") else "disabled"
        )
        self.delta_spin.configure(
            state="normal" if action_type == "scroll" else "disabled"
        )
        self.threshold_spin.configure(
            state="normal" if action_type == "scroll" else "disabled"
        )
        self.special_combo.configure(
            state="readonly" if action_type == "special_tap" else "disabled"
        )

    def _refresh_summary(self) -> None:
        action = self.get_action()
        details = {
            "key_tap": f"Tap  {' + '.join(action.keys or []) or '—'}",
            "key_hold": f"Hold  {' + '.join(action.keys or []) or '—'}",
            "key_combo_tap": f"Tap combo  {' + '.join(action.keys or []) or '—'}",
            "key_combo_hold": f"Hold combo  {' + '.join(action.keys or []) or '—'}",
            "mouse_button_tap": f"Click  {action.mouse_button or 'mouse'}",
            "mouse_button_hold": f"Hold  {action.mouse_button or 'mouse'}",
            "scroll": f"Scroll  {action.delta_y or 0}  @ {action.threshold or 0.45:.2f}",
            "special_tap": f"Special  {action.special or 'action'}",
        }
        self.summary_var.set(action.label or "Unnamed")
        self.summary_detail_var.set(details[action.type])

    def _handle_change(self) -> None:
        if not self.current_key:
            return
        self.sync_state()
        self._refresh_summary()
        self.on_change(self.current_key, self.get_action())


# ---------------------------------------------------------------------------
# Xbox controller schematic canvas
# ---------------------------------------------------------------------------


class ControllerCanvas:
    """Custom-drawn Xbox controller schematic with clickable hotspots."""

    def __init__(self, parent: tk.Misc, on_select) -> None:
        self.on_select = on_select
        self.selected_key: str | None = None
        self.canvas = tk.Canvas(
            parent,
            background=THEME["canvas"],
            highlightthickness=0,
            bd=0,
            relief="flat",
        )
        self.canvas.bind("<Configure>", self._redraw)
        self.canvas.bind("<Button-1>", self._on_click)
        self.canvas.bind("<Motion>", self._on_motion)
        self.hotspots: dict[str, tuple[float, float, float]] = {}
        self.hotspot_labels: dict[str, str] = {}
        self.hover_key: str | None = None

    def widget(self) -> tk.Canvas:
        return self.canvas

    def set_bindings(self, labels: dict[str, str]) -> None:
        self.hotspot_labels = labels
        self._redraw()

    def select(self, key: str) -> None:
        self.selected_key = key
        self._redraw()

    # -- input --------------------------------------------------------------

    def _on_click(self, event: tk.Event) -> None:
        key = self._hit(event.x, event.y)
        if key:
            self.on_select(key)

    def _on_motion(self, event: tk.Event) -> None:
        key = self._hit(event.x, event.y)
        if key != self.hover_key:
            self.hover_key = key
            self.canvas.configure(cursor="hand2" if key else "")
            self._redraw()

    def _hit(self, x: float, y: float) -> str | None:
        for key, (cx, cy, radius) in self.hotspots.items():
            if (x - cx) ** 2 + (y - cy) ** 2 <= radius**2:
                return key
        return None

    # -- draw ---------------------------------------------------------------

    def _redraw(self, _event: tk.Event | None = None) -> None:
        c = self.canvas
        w = max(c.winfo_width(), 880)
        h = max(c.winfo_height(), 560)
        c.delete("all")
        self.hotspots.clear()

        self._draw_backdrop(w, h)
        self._draw_chrome(w, h)
        self._draw_controller(w, h)
        self._draw_legend(w, h)
        self._draw_status_overlay(w, h)

    def _draw_backdrop(self, w: float, h: float) -> None:
        c = self.canvas
        c.create_rectangle(0, 0, w, h, fill=THEME["canvas"], outline="")
        # Grid texture
        step = 28
        for x in range(0, int(w), step):
            c.create_line(x, 0, x, h, fill=THEME["canvas_grid"])
        for y in range(0, int(h), step):
            c.create_line(0, y, w, y, fill=THEME["canvas_grid"])
        # Soft radial wash behind controller
        for i, opacity in enumerate(("#0a1828", "#091525", "#070f1c")):
            inset = i * 24
            c.create_oval(
                w * 0.18 + inset,
                h * 0.22 + inset,
                w * 0.82 - inset,
                h * 0.92 - inset,
                fill=opacity,
                outline="",
            )

    def _draw_chrome(self, w: float, h: float) -> None:
        c = self.canvas
        # Top frame: kicker + crosshair coordinates
        c.create_text(
            28,
            22,
            text="WIRELESS CONTROLLER · XBOX LAYOUT",
            anchor="w",
            fill=THEME["amber"],
            font=(FAMILY_TEXT, 9, "bold"),
        )
        c.create_text(
            28,
            38,
            text="Click any control · live binding sync",
            anchor="w",
            fill=THEME["muted"],
            font=(FAMILY_TEXT, 9),
        )
        # Right side coordinate readout
        coord = "—"
        if self.selected_key:
            label, category = HOTSPOT_META[self.selected_key]
            coord = f"{category.replace('_', ' ').upper()} · {label}"
        c.create_text(
            w - 28,
            22,
            text=coord,
            anchor="e",
            fill=THEME["phosphor"] if self.selected_key else THEME["muted"],
            font=(FAMILY_MONO, 10, "bold"),
        )
        c.create_text(
            w - 28,
            38,
            text="SCHEMATIC v1",
            anchor="e",
            fill=THEME["muted"],
            font=(FAMILY_MONO, 9),
        )
        # Hairlines
        c.create_line(28, 56, w - 28, 56, fill=THEME["hairline"])
        c.create_line(28, h - 60, w - 28, h - 60, fill=THEME["hairline"])

    # -- controller silhouette ---------------------------------------------

    def _draw_controller(self, w: float, h: float) -> None:
        c = self.canvas
        cx = w / 2
        cy = h * 0.56

        # Scale the controller to fit available space
        body_w = min(w * 0.78, 760)
        body_h = min(h * 0.62, 380)

        left = cx - body_w / 2
        right = cx + body_w / 2
        top = cy - body_h * 0.42
        bottom = cy + body_h * 0.58

        # Triggers (LT / RT) — drawn first so they sit behind body
        self._draw_trigger("trigger_left", left + body_w * 0.18, top - 56, 80, 26)
        self._draw_trigger("trigger_right", right - body_w * 0.18, top - 56, 80, 26)

        # Bumpers (LB / RB) — slim curved bars on top edge
        self._draw_bumper("lb", left + body_w * 0.18, top - 14, 110, 18)
        self._draw_bumper("rb", right - body_w * 0.18, top - 14, 110, 18)

        # Body silhouette + soft shadow
        body_outline = self._body_polygon(left, right, top, bottom)
        c.create_polygon(
            *self._offset_points(body_outline, 0, 8),
            smooth=True,
            splinesteps=64,
            fill="#02050a",
            outline="",
        )
        c.create_polygon(
            *body_outline,
            smooth=True,
            splinesteps=64,
            fill="#11192a",
            outline=THEME["panel_edge"],
            width=2,
        )
        # Inner highlight band
        inner = self._body_polygon(
            left + 14, right - 14, top + 10, bottom - 16, scale_y=0.96
        )
        c.create_polygon(
            *inner,
            smooth=True,
            splinesteps=64,
            fill="#0e1626",
            outline=THEME["hairline"],
            width=1,
        )

        # Brand mark on body
        c.create_text(
            cx,
            cy - body_h * 0.18,
            text="XBOX",
            fill=THEME["muted_low"],
            font=(FAMILY_DISPLAY, 11, "bold"),
        )

        # Layout positions (asymmetric Xbox layout)
        left_stick = (left + body_w * 0.22, cy - body_h * 0.06)
        dpad_center = (left + body_w * 0.34, cy + body_h * 0.30)
        face_center = (right - body_w * 0.22, cy - body_h * 0.06)
        right_stick = (right - body_w * 0.34, cy + body_h * 0.30)
        guide = (cx, top + 6)
        view_btn = (cx - 60, cy - body_h * 0.10)
        menu_btn = (cx + 60, cy - body_h * 0.10)

        # Right stick first so its directional satellites can layer over grid
        self._draw_stick("right_stick_press", *right_stick, 46, with_satellites=True)
        self._draw_stick("left_stick_press", *left_stick, 46, with_satellites=False)
        self._draw_dpad(*dpad_center, 28)
        self._draw_face_cluster(*face_center, 22)
        self._draw_guide(*guide, 28)
        self._draw_pill_button("back", *view_btn, 14)
        self._draw_pill_button("start", *menu_btn, 14)

    def _body_polygon(
        self,
        left: float,
        right: float,
        top: float,
        bottom: float,
        *,
        scale_y: float = 1.0,
    ) -> list[float]:
        """Smooth Xbox-style body outline (wide top, two grips bottom)."""
        cx = (left + right) / 2
        body_h = bottom - top
        grip_drop = body_h * 0.35 * scale_y
        grip_foot = 90
        return [
            left + 80, top,
            cx - 60, top + 4,
            cx, top + body_h * 0.18,
            cx + 60, top + 4,
            right - 80, top,
            right - 10, top + body_h * 0.30,
            right - 30, bottom - grip_drop * 0.3,
            right - grip_foot, bottom,
            right - 170, bottom - 18,
            cx + 60, bottom - body_h * 0.10,
            cx, bottom - body_h * 0.06,
            cx - 60, bottom - body_h * 0.10,
            left + 170, bottom - 18,
            left + grip_foot, bottom,
            left + 30, bottom - grip_drop * 0.3,
            left + 10, top + body_h * 0.30,
        ]

    @staticmethod
    def _offset_points(points: list[float], dx: float, dy: float) -> list[float]:
        return [p + (dx if i % 2 == 0 else dy) for i, p in enumerate(points)]

    # -- individual elements -----------------------------------------------

    def _draw_trigger(
        self, key: str, cx: float, cy: float, width: float, height: float
    ) -> None:
        c = self.canvas
        # Trigger pill, recessed
        c.create_rectangle(
            cx - width / 2,
            cy - height / 2,
            cx + width / 2,
            cy + height / 2,
            fill="#0a1322",
            outline=THEME["hairline"],
            width=1,
        )
        bar_color = self._fill_for(key)
        c.create_rectangle(
            cx - width / 2 + 4,
            cy - height / 2 + 4,
            cx + width / 2 - 4,
            cy + height / 2 - 4,
            fill=bar_color,
            outline="",
        )
        c.create_text(
            cx,
            cy,
            text="LT" if key == "trigger_left" else "RT",
            fill="#04101c",
            font=(FAMILY_DISPLAY, 11, "bold"),
        )
        self._register_hotspot(key, cx, cy, max(width, height) / 2)
        self._draw_action_label(key, cx, cy - height / 2 - 16, anchor="s")

    def _draw_bumper(
        self, key: str, cx: float, cy: float, width: float, height: float
    ) -> None:
        c = self.canvas
        x0, y0 = cx - width / 2, cy - height / 2
        x1, y1 = cx + width / 2, cy + height / 2
        # Curved bumper shape
        points = [
            x0 + 14, y0,
            x1 - 14, y0,
            x1, cy,
            x1 - 8, y1,
            x0 + 8, y1,
            x0, cy,
        ]
        c.create_polygon(
            *points,
            smooth=True,
            splinesteps=24,
            fill=self._fill_for(key),
            outline=self._outline_for(key),
            width=2,
        )
        c.create_text(
            cx,
            cy,
            text="LB" if key == "lb" else "RB",
            fill="#04101c",
            font=(FAMILY_DISPLAY, 10, "bold"),
        )
        self._register_hotspot(key, cx, cy, max(width, height) / 2)

    def _draw_stick(
        self,
        key: str,
        cx: float,
        cy: float,
        radius: float,
        *,
        with_satellites: bool,
    ) -> None:
        c = self.canvas
        # Outer well (recessed)
        c.create_oval(
            cx - radius - 6,
            cy - radius - 6,
            cx + radius + 6,
            cy + radius + 6,
            fill="#070d18",
            outline=THEME["hairline"],
            width=1,
        )
        # Concave gradient suggestion via stacked ovals
        for i, color in enumerate(("#0a1322", "#0c1729", "#0f1d34")):
            inset = i * 4
            c.create_oval(
                cx - radius + inset,
                cy - radius + inset,
                cx + radius - inset,
                cy + radius - inset,
                fill=color,
                outline="",
            )
        # Stick cap
        cap = radius * 0.55
        c.create_oval(
            cx - cap,
            cy - cap,
            cx + cap,
            cy + cap,
            fill=self._fill_for(key),
            outline=self._outline_for(key),
            width=2,
        )
        # Center dot
        c.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill=THEME["panel_edge"], outline="")
        self._register_hotspot(key, cx, cy, cap)

        if with_satellites:
            offsets = {
                "right_stick_up": (0, -radius - 28),
                "right_stick_down": (0, radius + 28),
                "right_stick_left": (-radius - 28, 0),
                "right_stick_right": (radius + 28, 0),
            }
            for sub_key, (dx, dy) in offsets.items():
                self._draw_satellite(sub_key, cx + dx, cy + dy)

    def _draw_satellite(self, key: str, cx: float, cy: float) -> None:
        c = self.canvas
        r = 13
        c.create_oval(
            cx - r,
            cy - r,
            cx + r,
            cy + r,
            fill=self._fill_for(key),
            outline=self._outline_for(key),
            width=2,
        )
        arrow = {
            "right_stick_up": "↑",
            "right_stick_down": "↓",
            "right_stick_left": "←",
            "right_stick_right": "→",
        }[key]
        c.create_text(
            cx, cy, text=arrow, fill="#04101c", font=(FAMILY_DISPLAY, 11, "bold")
        )
        self._register_hotspot(key, cx, cy, r)
        # Action label adjacent
        anchor = {
            "right_stick_up": "s",
            "right_stick_down": "n",
            "right_stick_left": "e",
            "right_stick_right": "w",
        }[key]
        offset = {
            "right_stick_up": (0, -r - 6),
            "right_stick_down": (0, r + 6),
            "right_stick_left": (-r - 6, 0),
            "right_stick_right": (r + 6, 0),
        }[key]
        self._draw_action_label(key, cx + offset[0], cy + offset[1], anchor=anchor)

    def _draw_dpad(self, cx: float, cy: float, arm: float) -> None:
        c = self.canvas
        plate = arm * 1.6
        # Recessed plate
        c.create_oval(
            cx - plate,
            cy - plate,
            cx + plate,
            cy + plate,
            fill="#070d18",
            outline=THEME["hairline"],
            width=1,
        )
        # Cross
        cross_color = "#1a2740"
        c.create_rectangle(
            cx - arm * 0.55, cy - arm, cx + arm * 0.55, cy + arm, fill=cross_color, outline=""
        )
        c.create_rectangle(
            cx - arm, cy - arm * 0.55, cx + arm, cy + arm * 0.55, fill=cross_color, outline=""
        )
        # Direction caps
        positions = {
            "dpad_up": (cx, cy - arm * 0.7, "↑"),
            "dpad_down": (cx, cy + arm * 0.7, "↓"),
            "dpad_left": (cx - arm * 0.7, cy, "←"),
            "dpad_right": (cx + arm * 0.7, cy, "→"),
        }
        for key, (px, py, arrow) in positions.items():
            r = arm * 0.36
            c.create_oval(
                px - r,
                py - r,
                px + r,
                py + r,
                fill=self._fill_for(key),
                outline=self._outline_for(key),
                width=2,
            )
            c.create_text(
                px, py, text=arrow, fill="#04101c", font=(FAMILY_DISPLAY, 10, "bold")
            )
            self._register_hotspot(key, px, py, r)

    def _draw_face_cluster(self, cx: float, cy: float, radius: float) -> None:
        c = self.canvas
        # Recessed plate
        plate = radius * 2.6
        c.create_oval(
            cx - plate,
            cy - plate,
            cx + plate,
            cy + plate,
            fill="#070d18",
            outline=THEME["hairline"],
            width=1,
        )
        # Diamond positions: Y top, A bottom, X left, B right
        positions = {
            "y": (cx, cy - radius * 1.7),
            "a": (cx, cy + radius * 1.7),
            "x": (cx - radius * 1.7, cy),
            "b": (cx + radius * 1.7, cy),
        }
        for key, (px, py) in positions.items():
            color = XBOX_FACE[key]
            ring = self._outline_for(key, default="#0a1322")
            # outer ring
            c.create_oval(
                px - radius - 2,
                py - radius - 2,
                px + radius + 2,
                py + radius + 2,
                fill=ring,
                outline="",
            )
            # face
            c.create_oval(
                px - radius,
                py - radius,
                px + radius,
                py + radius,
                fill=color if (self.selected_key == key or self.hover_key == key)
                else self._mute(color, 0.78),
                outline="",
            )
            # gloss
            c.create_oval(
                px - radius * 0.78,
                py - radius * 0.95,
                px + radius * 0.55,
                py - radius * 0.4,
                fill=self._mute(color, 1.35),
                outline="",
            )
            # letter
            c.create_text(
                px,
                py,
                text=key.upper(),
                fill="#0b1422",
                font=(FAMILY_DISPLAY, 14, "bold"),
            )
            self._register_hotspot(key, px, py, radius)
            # Action label outside diamond
            label_pos = {
                "y": (px, py - radius - 12, "s"),
                "a": (px, py + radius + 12, "n"),
                "x": (px - radius - 12, py, "e"),
                "b": (px + radius + 12, py, "w"),
            }[key]
            self._draw_action_label(key, label_pos[0], label_pos[1], anchor=label_pos[2])

    def _draw_guide(self, cx: float, cy: float, radius: float) -> None:
        c = self.canvas
        # Halo ring
        for i, color in enumerate(("#0e1f33", "#13283f", "#1a3552")):
            r = radius + 6 + i * 3
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=color, width=1)
        active = self.selected_key == "guide" or self.hover_key == "guide"
        fill = "#0a1422"
        ring_color = THEME["phosphor"] if active else THEME["amber"]
        c.create_oval(
            cx - radius,
            cy - radius,
            cx + radius,
            cy + radius,
            fill=fill,
            outline=ring_color,
            width=2,
        )
        # Stylized X glyph
        offset = radius * 0.42
        c.create_line(
            cx - offset,
            cy - offset,
            cx + offset,
            cy + offset,
            fill=ring_color,
            width=3,
            capstyle="round",
        )
        c.create_line(
            cx - offset,
            cy + offset,
            cx + offset,
            cy - offset,
            fill=ring_color,
            width=3,
            capstyle="round",
        )
        self._register_hotspot("guide", cx, cy, radius)
        self._draw_action_label("guide", cx, cy + radius + 14, anchor="n")

    def _draw_pill_button(self, key: str, cx: float, cy: float, radius: float) -> None:
        c = self.canvas
        c.create_oval(
            cx - radius,
            cy - radius,
            cx + radius,
            cy + radius,
            fill=self._fill_for(key),
            outline=self._outline_for(key),
            width=2,
        )
        # Tiny glyph
        glyph = "▮▮" if key == "back" else "≡"
        c.create_text(
            cx,
            cy,
            text=glyph,
            fill="#0b1422",
            font=(FAMILY_DISPLAY, 8, "bold"),
        )
        self._register_hotspot(key, cx, cy, radius)
        self._draw_action_label(key, cx, cy + radius + 10, anchor="n")

    # -- labels & hotspots --------------------------------------------------

    def _draw_action_label(
        self, key: str, x: float, y: float, *, anchor: str = "n"
    ) -> None:
        text = self.hotspot_labels.get(key)
        if not text:
            return
        active = self.selected_key == key
        c = self.canvas
        c.create_text(
            x,
            y,
            text=text.upper(),
            anchor=anchor,
            fill=THEME["phosphor"] if active else THEME["text_dim"],
            font=(FAMILY_TEXT, 9, "bold" if active else "normal"),
            width=120,
        )

    def _register_hotspot(self, key: str, cx: float, cy: float, radius: float) -> None:
        self.hotspots[key] = (cx, cy, radius)

    def _draw_legend(self, w: float, h: float) -> None:
        c = self.canvas
        legend = [
            ("buttons", "Buttons"),
            ("dpad", "D-pad"),
            ("right_stick", "Right stick"),
            ("triggers", "Triggers"),
            ("system", "System"),
        ]
        x = 28
        y = h - 36
        c.create_text(
            x,
            y - 16,
            text="LEGEND",
            anchor="w",
            fill=THEME["muted"],
            font=(FAMILY_TEXT, 8, "bold"),
        )
        for category, text in legend:
            c.create_rectangle(
                x, y - 6, x + 14, y + 6, fill=CATEGORY_COLORS[category], outline=""
            )
            c.create_text(
                x + 22,
                y,
                text=text,
                anchor="w",
                fill=THEME["text_dim"],
                font=(FAMILY_TEXT, 9),
            )
            x += 22 + 8 * len(text) + 24

    def _draw_status_overlay(self, w: float, h: float) -> None:
        if not self.selected_key:
            return
        c = self.canvas
        label = self.hotspot_labels.get(self.selected_key, "Unbound")
        title = HOTSPOT_META[self.selected_key][0]
        c.create_text(
            w - 28,
            h - 36,
            text=f"▸ {title.upper()}  ·  {label.upper()}",
            anchor="e",
            fill=THEME["phosphor"],
            font=(FAMILY_MONO, 10, "bold"),
        )

    # -- color helpers ------------------------------------------------------

    def _fill_for(self, key: str) -> str:
        if key in XBOX_FACE:
            base = XBOX_FACE[key]
        else:
            category = HOTSPOT_META[key][1]
            base = CATEGORY_COLORS[category]
        active = self.selected_key == key or self.hover_key == key
        return base if active else self._mute(base, 0.55)

    def _outline_for(self, key: str, *, default: str | None = None) -> str:
        if self.selected_key == key:
            return THEME["amber"]
        if self.hover_key == key:
            return THEME["phosphor"]
        return default or THEME["panel_edge"]

    @staticmethod
    def _mute(color: str, factor: float) -> str:
        rgb = tuple(int(color[i : i + 2], 16) for i in (1, 3, 5))
        blended = tuple(min(255, max(0, int(channel * factor))) for channel in rgb)
        return f"#{blended[0]:02x}{blended[1]:02x}{blended[2]:02x}"


# ---------------------------------------------------------------------------
# Main application
# ---------------------------------------------------------------------------


class ProfileEditorApp:
    def __init__(
        self, project_root: Path, bindings_dir: Path, profiles_dir: Path
    ) -> None:
        self.project_root = project_root
        self.bindings_dir = bindings_dir
        self.profiles_dir = profiles_dir
        self.current_app_name: str | None = None
        self.active_process: subprocess.Popen[str] | None = None
        self.selected_control = HOTSPOT_ORDER[0]

        self.root = tk.Tk()
        self.root.title("Controller Mapping Studio · Xbox Layout")
        self.root.geometry("1720x1040")
        self.root.minsize(1420, 880)
        self.root.configure(bg=THEME["bg"])
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.status_var = tk.StringVar(value="READY")
        self.status_kind_var = tk.StringVar(value="idle")
        self.app_name_var = tk.StringVar()
        self.display_name_var = tk.StringVar()
        self.left_deadzone_var = tk.DoubleVar(value=0.12)
        self.left_multiplier_var = tk.DoubleVar(value=18.0)
        self.left_sensitivity_var = tk.IntVar(value=65)
        self.right_deadzone_var = tk.DoubleVar(value=0.35)
        self.preview_target_var = tk.StringVar(value="windows")
        self.active_mapping_var = tk.StringVar(value="No mapping engaged")
        self.live_state_var = tk.StringVar(value="● OFFLINE")
        self.selection_var = tk.StringVar(value="Select any control to remap.")
        self.profile_count_var = tk.StringVar(value="0 profiles")

        self.profile_paths: dict[str, Path] = {}
        self.bindings_state: dict[str, ActionBinding] = {}

        self._configure_style()
        self._build_layout()
        self._load_profile_list()

    # -- style --------------------------------------------------------------

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        self.root.option_add("*TCombobox*Listbox.background", THEME["input"])
        self.root.option_add("*TCombobox*Listbox.foreground", THEME["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", THEME["amber"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#04101c")
        self.root.option_add("*TCombobox*Listbox.font", (FAMILY_TEXT, 11))

        style.configure(".", background=THEME["bg"], foreground=THEME["text"])
        style.configure("Root.TFrame", background=THEME["bg"])
        style.configure("Panel.TFrame", background=THEME["panel"])
        style.configure("PanelAlt.TFrame", background=THEME["panel_alt"])
        style.configure("PanelHigh.TFrame", background=THEME["panel_high"])
        style.configure("Rail.TFrame", background=THEME["rail"])
        style.configure("Inset.TFrame", background=THEME["panel_alt"])

        # --- typography
        style.configure(
            "Title.TLabel",
            background=THEME["panel"],
            foreground=THEME["text"],
            font=(FAMILY_DISPLAY, 26, "bold"),
        )
        style.configure(
            "Subtitle.TLabel",
            background=THEME["panel"],
            foreground=THEME["text_dim"],
            font=(FAMILY_TEXT, 11),
        )
        style.configure(
            "RailTitle.TLabel",
            background=THEME["rail"],
            foreground=THEME["text"],
            font=(FAMILY_DISPLAY, 16, "bold"),
        )
        style.configure(
            "RailMeta.TLabel",
            background=THEME["rail"],
            foreground=THEME["muted"],
            font=(FAMILY_TEXT, 10),
        )
        style.configure(
            "RailKicker.TLabel",
            background=THEME["rail"],
            foreground=THEME["amber"],
            font=(FAMILY_TEXT, 9, "bold"),
        )
        style.configure(
            "Kicker.TLabel",
            background=THEME["panel"],
            foreground=THEME["amber"],
            font=(FAMILY_TEXT, 9, "bold"),
        )
        style.configure(
            "KickerAlt.TLabel",
            background=THEME["panel_alt"],
            foreground=THEME["amber"],
            font=(FAMILY_TEXT, 9, "bold"),
        )
        style.configure(
            "SectionTitle.TLabel",
            background=THEME["panel_alt"],
            foreground=THEME["text"],
            font=(FAMILY_DISPLAY, 13, "bold"),
        )
        style.configure(
            "Meta.TLabel",
            background=THEME["panel"],
            foreground=THEME["muted"],
            font=(FAMILY_TEXT, 10),
        )
        style.configure(
            "MetaAlt.TLabel",
            background=THEME["panel_alt"],
            foreground=THEME["muted"],
            font=(FAMILY_TEXT, 10),
        )
        style.configure(
            "Hint.TLabel",
            background=THEME["panel"],
            foreground=THEME["muted_low"],
            font=(FAMILY_TEXT, 9, "italic"),
        )
        style.configure(
            "InspectorTitle.TLabel",
            background=THEME["panel"],
            foreground=THEME["text"],
            font=(FAMILY_DISPLAY, 22, "bold"),
        )
        style.configure(
            "InspectorSummary.TLabel",
            background=THEME["panel_high"],
            foreground=THEME["amber"],
            font=(FAMILY_DISPLAY, 16, "bold"),
        )
        style.configure(
            "InspectorSummaryDim.TLabel",
            background=THEME["panel_high"],
            foreground=THEME["text_dim"],
            font=(FAMILY_MONO, 11),
        )
        style.configure(
            "FieldLabel.TLabel",
            background=THEME["panel"],
            foreground=THEME["muted"],
            font=(FAMILY_TEXT, 9, "bold"),
        )
        style.configure(
            "FieldLabelAlt.TLabel",
            background=THEME["panel_alt"],
            foreground=THEME["muted"],
            font=(FAMILY_TEXT, 9, "bold"),
        )
        style.configure(
            "Status.TLabel",
            background=THEME["rail"],
            foreground=THEME["text_dim"],
            padding=(20, 12),
            font=(FAMILY_MONO, 10),
        )
        style.configure(
            "Live.TLabel",
            background=THEME["rail"],
            foreground=THEME["muted"],
            font=(FAMILY_MONO, 10, "bold"),
        )
        style.configure(
            "LiveActive.TLabel",
            background=THEME["rail"],
            foreground=THEME["phosphor"],
            font=(FAMILY_MONO, 10, "bold"),
        )

        # --- buttons
        style.configure(
            "Dark.TButton",
            background=THEME["panel_high"],
            foreground=THEME["text"],
            borderwidth=0,
            padding=(14, 10),
            font=(FAMILY_TEXT, 10, "bold"),
        )
        style.map(
            "Dark.TButton",
            background=[("active", "#1d2c44"), ("pressed", "#1d2c44")],
            foreground=[("disabled", "#4a5a72")],
        )
        style.configure(
            "DarkSm.TButton",
            background=THEME["panel_high"],
            foreground=THEME["text_dim"],
            borderwidth=0,
            padding=(10, 8),
            font=(FAMILY_TEXT, 9, "bold"),
        )
        style.map(
            "DarkSm.TButton",
            background=[("active", "#1d2c44"), ("pressed", "#1d2c44")],
        )
        style.configure(
            "Accent.TButton",
            background=THEME["amber"],
            foreground="#1a0e00",
            borderwidth=0,
            padding=(16, 12),
            font=(FAMILY_TEXT, 10, "bold"),
        )
        style.map(
            "Accent.TButton",
            background=[("active", "#ffc873"), ("pressed", "#ffc873")],
            foreground=[("disabled", "#5d4a20")],
        )
        style.configure(
            "Live.TButton",
            background=THEME["phosphor"],
            foreground="#02180e",
            borderwidth=0,
            padding=(16, 12),
            font=(FAMILY_TEXT, 10, "bold"),
        )
        style.map(
            "Live.TButton",
            background=[("active", "#7df8be"), ("pressed", "#7df8be")],
        )
        style.configure(
            "Warn.TButton",
            background=THEME["danger_dim"],
            foreground=THEME["danger"],
            borderwidth=0,
            padding=(14, 10),
            font=(FAMILY_TEXT, 10, "bold"),
        )
        style.map(
            "Warn.TButton",
            background=[("active", "#5a1f30"), ("pressed", "#5a1f30")],
        )

        # --- inputs
        style.configure(
            "Dark.TEntry",
            fieldbackground=THEME["input"],
            foreground=THEME["text"],
            insertcolor=THEME["amber"],
            bordercolor=THEME["hairline"],
            lightcolor=THEME["hairline"],
            darkcolor=THEME["hairline"],
            borderwidth=1,
            padding=(10, 8),
        )
        style.map(
            "Dark.TEntry",
            bordercolor=[("focus", THEME["amber"])],
            lightcolor=[("focus", THEME["amber"])],
        )
        style.configure(
            "Dark.TCombobox",
            fieldbackground=THEME["input"],
            foreground=THEME["text"],
            background=THEME["panel_high"],
            arrowcolor=THEME["amber"],
            bordercolor=THEME["hairline"],
            lightcolor=THEME["hairline"],
            darkcolor=THEME["hairline"],
            padding=(10, 7),
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", THEME["input"])],
            selectbackground=[("readonly", THEME["input"])],
            selectforeground=[("readonly", THEME["text"])],
            bordercolor=[("focus", THEME["amber"])],
        )
        style.configure(
            "Dark.TSpinbox",
            fieldbackground=THEME["input"],
            foreground=THEME["text"],
            insertcolor=THEME["amber"],
            arrowcolor=THEME["amber"],
            bordercolor=THEME["hairline"],
            lightcolor=THEME["hairline"],
            darkcolor=THEME["hairline"],
            padding=(8, 7),
            arrowsize=12,
        )

    # -- layout -------------------------------------------------------------

    def _build_layout(self) -> None:
        # Top status bar
        topbar = tk.Frame(self.root, bg=THEME["rail"], height=44)
        topbar.pack(fill=tk.X, side=tk.TOP)
        topbar.pack_propagate(False)
        ttk.Label(
            topbar,
            text="CONTROLLER MAPPING STUDIO",
            style="RailKicker.TLabel",
        ).pack(side=tk.LEFT, padx=(20, 16), pady=12)
        ttk.Label(
            topbar,
            textvariable=self.profile_count_var,
            style="RailMeta.TLabel",
        ).pack(side=tk.LEFT, pady=12)
        # Right side: live state pill
        self.live_label = ttk.Label(
            topbar, textvariable=self.live_state_var, style="Live.TLabel"
        )
        self.live_label.pack(side=tk.RIGHT, padx=(8, 20), pady=12)
        ttk.Label(
            topbar,
            text=f"HOST · {_PLATFORM.upper()}",
            style="RailMeta.TLabel",
        ).pack(side=tk.RIGHT, padx=8, pady=12)

        shell = ttk.Frame(self.root, style="Root.TFrame", padding=(18, 16, 18, 12))
        shell.pack(fill=tk.BOTH, expand=True)
        shell.columnconfigure(0, weight=0, minsize=300)
        shell.columnconfigure(1, weight=3)
        shell.columnconfigure(2, weight=2, minsize=380)
        shell.rowconfigure(0, weight=1)

        rail = tk.Frame(
            shell, bg=THEME["rail"], highlightthickness=1, highlightbackground=THEME["hairline"]
        )
        rail.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        center = tk.Frame(
            shell, bg=THEME["panel"], highlightthickness=1, highlightbackground=THEME["hairline"]
        )
        center.grid(row=0, column=1, sticky="nsew", padx=(0, 14))
        inspector = tk.Frame(
            shell, bg=THEME["panel"], highlightthickness=1, highlightbackground=THEME["hairline"]
        )
        inspector.grid(row=0, column=2, sticky="nsew")

        self._build_rail(rail)
        self._build_center(center)
        self._build_inspector(inspector)

        ttk.Label(
            self.root, textvariable=self.status_var, style="Status.TLabel"
        ).pack(fill=tk.X, side=tk.BOTTOM)

    # -- rail ---------------------------------------------------------------

    def _build_rail(self, parent: tk.Frame) -> None:
        wrap = tk.Frame(parent, bg=THEME["rail"])
        wrap.pack(fill=tk.BOTH, expand=True, padx=18, pady=18)

        ttk.Label(wrap, text="MAPPINGS", style="RailKicker.TLabel").pack(anchor="w")
        ttk.Label(
            wrap,
            text="Profiles",
            style="RailTitle.TLabel",
        ).pack(anchor="w", pady=(2, 4))
        ttk.Label(
            wrap,
            text="Save your bindings, generate platform outputs, then engage the runtime.",
            style="RailMeta.TLabel",
            wraplength=240,
        ).pack(anchor="w", pady=(0, 18))

        # Live control card
        live_card = tk.Frame(
            wrap,
            bg=THEME["panel_alt"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        live_card.pack(fill=tk.X, pady=(0, 16), ipadx=14, ipady=14)
        ttk.Label(live_card, text="LIVE CONTROL", style="KickerAlt.TLabel").pack(
            anchor="w", padx=14, pady=(2, 6)
        )
        ttk.Label(
            live_card,
            textvariable=self.active_mapping_var,
            style="MetaAlt.TLabel",
            wraplength=240,
        ).pack(anchor="w", padx=14, pady=(0, 12))
        ttk.Button(
            live_card,
            text="▶  ENGAGE MAPPING",
            style="Live.TButton",
            command=self.activate_mapping,
        ).pack(fill=tk.X, padx=14, pady=(0, 8))
        ttk.Button(
            live_card,
            text="■  DISENGAGE",
            style="Warn.TButton",
            command=self.stop_active_mapping,
        ).pack(fill=tk.X, padx=14)

        # Profile list card
        list_card = tk.Frame(
            wrap,
            bg=THEME["panel_alt"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        list_card.pack(fill=tk.BOTH, expand=True, pady=(0, 16))
        ttk.Label(list_card, text="LIBRARY", style="KickerAlt.TLabel").pack(
            anchor="w", padx=14, pady=(12, 6)
        )

        controls = tk.Frame(list_card, bg=THEME["panel_alt"])
        controls.pack(fill=tk.X, padx=14, pady=(0, 10))
        ttk.Button(
            controls, text="NEW", style="DarkSm.TButton", command=self.create_profile
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(
            controls,
            text="DUPLICATE",
            style="DarkSm.TButton",
            command=self.duplicate_profile,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
        ttk.Button(
            controls,
            text="REFRESH",
            style="DarkSm.TButton",
            command=self._load_profile_list,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        list_wrap = tk.Frame(
            list_card,
            bg=THEME["input"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        list_wrap.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))
        self.profile_list = tk.Listbox(
            list_wrap,
            height=14,
            exportselection=False,
            bg=THEME["input"],
            fg=THEME["text"],
            selectbackground=THEME["amber"],
            selectforeground="#1a0e00",
            highlightthickness=0,
            bd=0,
            relief="flat",
            activestyle="none",
            font=(FAMILY_TEXT, 12),
        )
        self.profile_list.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        self.profile_list.bind("<<ListboxSelect>>", self._on_profile_select)

        # Output target
        target_card = tk.Frame(
            wrap,
            bg=THEME["panel_alt"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        target_card.pack(fill=tk.X, ipadx=14, ipady=14)
        ttk.Label(target_card, text="PREVIEW TARGET", style="KickerAlt.TLabel").pack(
            anchor="w", padx=14, pady=(2, 6)
        )
        preview_combo = ttk.Combobox(
            target_card,
            textvariable=self.preview_target_var,
            values=("windows", "linux", "darwin"),
            state="readonly",
            style="Dark.TCombobox",
        )
        preview_combo.pack(fill=tk.X, padx=14, pady=(0, 12))
        preview_combo.bind(
            "<<ComboboxSelected>>", lambda _e: self.refresh_preview()
        )
        ttk.Button(
            target_card,
            text="GENERATE OUTPUTS",
            style="Dark.TButton",
            command=self.generate_outputs,
        ).pack(fill=tk.X, padx=14)

    # -- center -------------------------------------------------------------

    def _build_center(self, parent: tk.Frame) -> None:
        wrap = tk.Frame(parent, bg=THEME["panel"])
        wrap.pack(fill=tk.BOTH, expand=True, padx=22, pady=20)

        # Header
        header = tk.Frame(wrap, bg=THEME["panel"])
        header.pack(fill=tk.X)

        title_col = tk.Frame(header, bg=THEME["panel"])
        title_col.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Label(title_col, text="MAPPING STUDIO", style="Kicker.TLabel").pack(
            anchor="w"
        )
        ttk.Label(
            title_col,
            text="Xbox Schematic Editor",
            style="Title.TLabel",
        ).pack(anchor="w", pady=(2, 6))
        ttk.Label(
            title_col,
            text="Tap any control on the schematic, edit on the right, generate platform outputs from the rail.",
            style="Subtitle.TLabel",
            wraplength=720,
        ).pack(anchor="w")

        actions = tk.Frame(header, bg=THEME["panel"])
        actions.pack(side=tk.RIGHT)
        ttk.Button(
            actions, text="SAVE", style="Dark.TButton", command=self.save_profile
        ).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(
            actions,
            text="SAVE + GENERATE",
            style="Accent.TButton",
            command=self.save_and_generate,
        ).pack(side=tk.LEFT)

        # Selection breadcrumb
        bread = tk.Frame(
            wrap,
            bg=THEME["panel_alt"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        bread.pack(fill=tk.X, pady=(20, 14), ipady=10, ipadx=14)
        ttk.Label(bread, text="▸  SELECTION", style="KickerAlt.TLabel").pack(
            side=tk.LEFT, padx=(0, 12)
        )
        ttk.Label(
            bread, textvariable=self.selection_var, style="MetaAlt.TLabel"
        ).pack(side=tk.LEFT)

        # Canvas
        canvas_card = tk.Frame(
            wrap,
            bg=THEME["canvas"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        canvas_card.pack(fill=tk.BOTH, expand=True)
        self.controller_canvas = ControllerCanvas(canvas_card, self._select_control)
        self.controller_canvas.widget().pack(fill=tk.BOTH, expand=True)

        # Profile + tuning grid
        grid = tk.Frame(wrap, bg=THEME["panel"])
        grid.pack(fill=tk.X, pady=(16, 0))
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        profile_card = tk.Frame(
            grid,
            bg=THEME["panel_alt"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        profile_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8), ipadx=16, ipady=14)
        ttk.Label(profile_card, text="PROFILE IDENTITY", style="KickerAlt.TLabel").pack(
            anchor="w", padx=14, pady=(2, 6)
        )
        self._build_profile_identity(profile_card)

        tuning_card = tk.Frame(
            grid,
            bg=THEME["panel_alt"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        tuning_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0), ipadx=16, ipady=14)
        ttk.Label(tuning_card, text="STICK TUNING", style="KickerAlt.TLabel").pack(
            anchor="w", padx=14, pady=(2, 6)
        )
        self._build_tuning_panel(tuning_card)

    def _build_profile_identity(self, parent: tk.Frame) -> None:
        body = tk.Frame(parent, bg=THEME["panel_alt"])
        body.pack(fill=tk.BOTH, expand=True, padx=14, pady=(4, 0))

        ttk.Label(body, text="PROFILE KEY", style="FieldLabelAlt.TLabel").pack(anchor="w")
        ttk.Entry(body, textvariable=self.app_name_var, style="Dark.TEntry").pack(
            fill=tk.X, pady=(6, 12)
        )
        ttk.Label(body, text="DISPLAY NAME", style="FieldLabelAlt.TLabel").pack(anchor="w")
        ttk.Entry(
            body, textvariable=self.display_name_var, style="Dark.TEntry"
        ).pack(fill=tk.X, pady=(6, 12))
        ttk.Label(body, text="NOTES", style="FieldLabelAlt.TLabel").pack(anchor="w")
        notes_wrap = tk.Frame(
            body,
            bg=THEME["input"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        notes_wrap.pack(fill=tk.BOTH, expand=True, pady=(6, 0))
        self.notes_text = tk.Text(
            notes_wrap,
            height=4,
            wrap="word",
            bg=THEME["input"],
            fg=THEME["text"],
            insertbackground=THEME["amber"],
            highlightthickness=0,
            bd=0,
            relief="flat",
            font=(FAMILY_TEXT, 11),
            padx=10,
            pady=8,
        )
        self.notes_text.pack(fill=tk.BOTH, expand=True)

    def _build_tuning_panel(self, parent: tk.Frame) -> None:
        body = tk.Frame(parent, bg=THEME["panel_alt"])
        body.pack(fill=tk.BOTH, expand=True, padx=14, pady=(4, 0))
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)

        self._tuning_field(
            body, "LEFT DEADZONE", self.left_deadzone_var, 0, 0, 0.0, 1.0, 0.01, "%.2f"
        )
        self._tuning_field(
            body,
            "MOUSE MULTIPLIER",
            self.left_multiplier_var,
            0,
            1,
            1.0,
            40.0,
            1.0,
            "%.1f",
        )
        self._tuning_field(
            body,
            "AMX SENSITIVITY",
            self.left_sensitivity_var,
            1,
            0,
            1,
            100,
            1,
            None,
        )
        self._tuning_field(
            body,
            "RIGHT DEADZONE",
            self.right_deadzone_var,
            1,
            1,
            0.0,
            1.0,
            0.01,
            "%.2f",
        )
        ttk.Label(
            body,
            text="Left stick drives the pointer. Right stick and triggers fire the bound actions.",
            style="MetaAlt.TLabel",
            wraplength=380,
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(14, 0))

    def _tuning_field(
        self,
        parent: tk.Frame,
        label: str,
        variable: tk.Variable,
        row: int,
        column: int,
        min_value: float | int,
        max_value: float | int,
        increment: float | int,
        fmt: str | None,
    ) -> None:
        field = tk.Frame(parent, bg=THEME["panel_alt"])
        field.grid(
            row=row,
            column=column,
            sticky="ew",
            padx=(0, 8) if column == 0 else (8, 0),
            pady=6,
        )
        ttk.Label(field, text=label, style="FieldLabelAlt.TLabel").pack(anchor="w")
        kwargs = {
            "from_": min_value,
            "to": max_value,
            "increment": increment,
            "textvariable": variable,
            "style": "Dark.TSpinbox",
        }
        if fmt:
            kwargs["format"] = fmt
        ttk.Spinbox(field, **kwargs).pack(fill=tk.X, pady=(6, 0))

    # -- inspector pane -----------------------------------------------------

    def _build_inspector(self, parent: tk.Frame) -> None:
        wrap = tk.Frame(parent, bg=THEME["panel"])
        wrap.pack(fill=tk.BOTH, expand=True)
        wrap.rowconfigure(0, weight=2)
        wrap.rowconfigure(1, weight=1)
        wrap.columnconfigure(0, weight=1)

        inspector_holder = tk.Frame(wrap, bg=THEME["panel"])
        inspector_holder.grid(row=0, column=0, sticky="nsew")
        self.inspector = ActionInspector(inspector_holder, self._update_binding)
        self.inspector.frame.pack(fill=tk.BOTH, expand=True)

        output_card = tk.Frame(
            wrap,
            bg=THEME["panel_alt"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        output_card.grid(row=1, column=0, sticky="nsew", padx=18, pady=(10, 18))
        ttk.Label(output_card, text="OUTPUT PREVIEW", style="KickerAlt.TLabel").pack(
            anchor="w", padx=14, pady=(12, 4)
        )
        self.output_paths_var = tk.StringVar(value="No generated output yet.")
        ttk.Label(
            output_card,
            textvariable=self.output_paths_var,
            style="MetaAlt.TLabel",
            wraplength=340,
        ).pack(anchor="w", padx=14, pady=(0, 10))
        preview_wrap = tk.Frame(
            output_card,
            bg=THEME["input"],
            highlightthickness=1,
            highlightbackground=THEME["hairline"],
        )
        preview_wrap.pack(fill=tk.BOTH, expand=True, padx=14, pady=(0, 14))
        self.preview_text = tk.Text(
            preview_wrap,
            wrap="none",
            bg=THEME["input"],
            fg=THEME["text_dim"],
            insertbackground=THEME["amber"],
            highlightthickness=0,
            bd=0,
            relief="flat",
            font=(FAMILY_MONO, 10),
            padx=10,
            pady=8,
        )
        self.preview_text.pack(fill=tk.BOTH, expand=True)

    # -- profile management -------------------------------------------------

    def _load_profile_list(self) -> None:
        self.profile_paths = {
            path.stem: path for path in sorted(self.bindings_dir.glob("*.json"))
        }
        current = self.current_app_name
        self.profile_list.delete(0, tk.END)
        for name in self.profile_paths:
            self.profile_list.insert(tk.END, f"  {name}")
        count = len(self.profile_paths)
        self.profile_count_var.set(
            f"{count} profile{'s' if count != 1 else ''} · {self.bindings_dir.name}/"
        )
        if current and current in self.profile_paths:
            index = list(self.profile_paths).index(current)
            self.profile_list.selection_set(index)
            self.profile_list.see(index)
        elif self.profile_paths:
            self.profile_list.selection_set(0)
        self._on_profile_select()

    def _on_profile_select(self, _event: object | None = None) -> None:
        selection = self.profile_list.curselection()
        if not selection:
            return
        name = self.profile_list.get(selection[0]).strip()
        self.load_profile(name)

    def load_profile(self, app_name: str) -> None:
        bindings = load_bindings(self.profile_paths[app_name])
        self.current_app_name = app_name
        self.app_name_var.set(bindings.app_name)
        self.display_name_var.set(bindings.display_name)
        self.notes_text.delete("1.0", tk.END)
        self.notes_text.insert("1.0", bindings.notes)
        self.left_deadzone_var.set(bindings.left_stick.deadzone)
        self.left_multiplier_var.set(bindings.left_stick.multiplier)
        self.left_sensitivity_var.set(bindings.left_stick.sensitivity)
        self.right_deadzone_var.set(bindings.right_stick.deadzone)

        self.bindings_state = {}
        for key, action in bindings.buttons.items():
            self.bindings_state[key] = action
        for direction in ("up", "down", "left", "right"):
            self.bindings_state[f"dpad_{direction}"] = bindings.dpad[direction]
            self.bindings_state[f"right_stick_{direction}"] = getattr(
                bindings.right_stick, direction
            )
        self.bindings_state["trigger_left"] = bindings.triggers.left
        self.bindings_state["trigger_right"] = bindings.triggers.right

        self._refresh_canvas_labels()
        next_key = (
            self.selected_control
            if self.selected_control in self.bindings_state
            else "a"
        )
        self._select_control(next_key)
        self._set_status(f"LOADED · {bindings.display_name}", kind="ok")
        self.refresh_preview()

    def collect_bindings(self) -> AppBindings:
        buttons = {
            key: self.bindings_state[key]
            for key in (
                "a",
                "b",
                "x",
                "y",
                "lb",
                "rb",
                "back",
                "start",
                "guide",
                "left_stick_press",
                "right_stick_press",
            )
        }
        dpad = {
            direction: self.bindings_state[f"dpad_{direction}"]
            for direction in ("up", "down", "left", "right")
        }
        right_stick = RightStickBinding(
            deadzone=self.right_deadzone_var.get(),
            up=self.bindings_state["right_stick_up"],
            down=self.bindings_state["right_stick_down"],
            left=self.bindings_state["right_stick_left"],
            right=self.bindings_state["right_stick_right"],
        )
        return AppBindings(
            schema_version=1,
            app_name=self.app_name_var.get().strip(),
            display_name=self.display_name_var.get().strip(),
            notes=self.notes_text.get("1.0", tk.END).strip(),
            left_stick=StickMoveBinding(
                mode="mouse_move",
                deadzone=self.left_deadzone_var.get(),
                multiplier=self.left_multiplier_var.get(),
                sensitivity=self.left_sensitivity_var.get(),
            ),
            right_stick=right_stick,
            triggers=TriggerBindings(
                left=self.bindings_state["trigger_left"],
                right=self.bindings_state["trigger_right"],
            ),
            buttons=buttons,
            dpad=dpad,
        )

    def save_profile(self) -> None:
        bindings = self.collect_bindings()
        if not bindings.app_name:
            messagebox.showerror("Missing name", "Profile key is required.")
            return
        save_bindings(bindings, self.bindings_dir / f"{bindings.app_name}.json")
        self.current_app_name = bindings.app_name
        self._load_profile_list()
        self._set_status(f"SAVED · {bindings.display_name}", kind="ok")

    def generate_outputs(self) -> None:
        bindings = self.collect_bindings()
        if not bindings.app_name:
            messagebox.showerror("Missing name", "Profile key is required.")
            return
        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        windows_path = write_antimicrox_profile(
            bindings,
            self.profiles_dir / f"{bindings.app_name}.windows.gamecontroller.amgp",
            target_platform="windows",
        )
        linux_path = write_antimicrox_profile(
            bindings,
            self.profiles_dir / f"{bindings.app_name}.linux.gamecontroller.amgp",
            target_platform="linux",
        )
        darwin_path = write_macos_runtime_config(
            bindings, self.profiles_dir / f"{bindings.app_name}.darwin.json"
        )
        self.output_paths_var.set(
            f"win → {windows_path.name}    linux → {linux_path.name}    macos → {darwin_path.name}"
        )
        self._set_status(f"GENERATED · {bindings.display_name}", kind="ok")
        self.refresh_preview()

    def save_and_generate(self) -> None:
        self.save_profile()
        self.generate_outputs()

    def refresh_preview(self) -> None:
        app_name = self.app_name_var.get().strip()
        target = self.preview_target_var.get()
        if not app_name:
            return
        suffix = (
            f"{app_name}.darwin.json"
            if target == "darwin"
            else f"{app_name}.{target}.gamecontroller.amgp"
        )
        path = self.profiles_dir / suffix
        self.preview_text.delete("1.0", tk.END)
        if not path.exists():
            self.preview_text.insert(
                "1.0", "// Generate outputs to preview the rendered file."
            )
            return
        self.preview_text.insert("1.0", path.read_text())

    def create_profile(self) -> None:
        name = simpledialog.askstring(
            "New profile",
            "Enter a short profile key, for example blender or fusion360:",
            parent=self.root,
        )
        if not name:
            return
        path = self.bindings_dir / f"{name}.json"
        if path.exists():
            messagebox.showerror("Exists", f"{path.name} already exists.")
            return
        base = (
            self.collect_bindings()
            if self.current_app_name
            else self._default_bindings(name)
        )
        bindings = replace(
            base,
            app_name=name,
            display_name=name.replace("-", " ").title(),
            notes="New generic profile. Review every mapping before use.",
        )
        save_bindings(bindings, path)
        self.current_app_name = name
        self._load_profile_list()
        self._set_status(f"CREATED · {bindings.display_name}", kind="ok")

    def duplicate_profile(self) -> None:
        if not self.current_app_name:
            return
        name = simpledialog.askstring(
            "Duplicate profile",
            f"Copy {self.current_app_name} to:",
            parent=self.root,
        )
        if not name:
            return
        target = self.bindings_dir / f"{name}.json"
        if target.exists():
            messagebox.showerror("Exists", f"{target.name} already exists.")
            return
        bindings = self.collect_bindings()
        clone = replace(
            bindings,
            app_name=name,
            display_name=f"{bindings.display_name} Copy",
        )
        save_bindings(clone, target)
        self.current_app_name = name
        self._load_profile_list()
        self._set_status(f"DUPLICATED → {name}", kind="ok")

    # -- live runtime -------------------------------------------------------

    def activate_mapping(self) -> None:
        bindings = self.collect_bindings()
        if not bindings.app_name:
            messagebox.showerror("Missing name", "Save the profile before activating it.")
            return
        self.save_and_generate()
        self.stop_active_mapping(silent=True)
        cmd = [sys.executable, "-m", "autodesk_controller.cli", "run", bindings.app_name]
        try:
            self.active_process = subprocess.Popen(
                cmd,
                cwd=self.project_root,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
            )
        except OSError as exc:
            messagebox.showerror("Activation failed", str(exc))
            return
        self.active_mapping_var.set(
            f"● {bindings.display_name}\nrunning on {platform.system()}.\nDisengage before switching."
        )
        self.live_state_var.set("● LIVE")
        self.live_label.configure(style="LiveActive.TLabel")
        self._set_status(f"ENGAGED · {bindings.display_name}", kind="live")

    def stop_active_mapping(self, silent: bool = False) -> None:
        if not self.active_process:
            if not silent:
                self._set_status("NO LIVE PROCESS", kind="warn")
            return
        if self.active_process.poll() is None:
            self.active_process.terminate()
        self.active_process = None
        self.active_mapping_var.set("No mapping engaged")
        self.live_state_var.set("● OFFLINE")
        self.live_label.configure(style="Live.TLabel")
        if not silent:
            self._set_status("DISENGAGED", kind="idle")

    # -- selection / state --------------------------------------------------

    def _select_control(self, key: str) -> None:
        if key not in self.bindings_state:
            return
        self.selected_control = key
        title, category = HOTSPOT_META[key]
        action = self.bindings_state[key]
        self.selection_var.set(
            f"{title}  ·  {category.replace('_', ' ').title()}  →  "
            f"{action.label}"
        )
        self.controller_canvas.select(key)
        self.inspector.select(key, action)

    def _update_binding(self, key: str, action: ActionBinding) -> None:
        self.bindings_state[key] = action
        self._refresh_canvas_labels()
        self.controller_canvas.select(key)
        title, category = HOTSPOT_META[key]
        self.selection_var.set(
            f"{title}  ·  {category.replace('_', ' ').title()}  →  {action.label}"
        )

    def _refresh_canvas_labels(self) -> None:
        labels = {key: action.label for key, action in self.bindings_state.items()}
        self.controller_canvas.set_bindings(labels)

    def _set_status(self, text: str, *, kind: str = "idle") -> None:
        prefix = {
            "ok": "✓  ",
            "warn": "!  ",
            "live": "●  ",
            "idle": "▸  ",
        }.get(kind, "▸  ")
        self.status_var.set(prefix + text)

    # -- defaults -----------------------------------------------------------

    def _default_bindings(self, name: str) -> AppBindings:
        return AppBindings(
            schema_version=1,
            app_name=name,
            display_name=name.replace("-", " ").title(),
            notes="New generic profile. Review every mapping before use.",
            left_stick=StickMoveBinding(
                mode="mouse_move",
                deadzone=0.12,
                multiplier=18.0,
                sensitivity=65,
            ),
            right_stick=RightStickBinding(
                deadzone=0.35,
                up=ActionBinding(type="key_hold", label="Pan Up", keys=["up"]),
                down=ActionBinding(type="key_hold", label="Pan Down", keys=["down"]),
                left=ActionBinding(type="key_hold", label="Pan Left", keys=["left"]),
                right=ActionBinding(type="key_hold", label="Pan Right", keys=["right"]),
            ),
            triggers=TriggerBindings(
                left=ActionBinding(type="scroll", label="Zoom In", delta_y=5, threshold=0.45),
                right=ActionBinding(
                    type="scroll", label="Zoom Out", delta_y=-5, threshold=0.45
                ),
            ),
            buttons={
                "a": ActionBinding(type="key_tap", label="Confirm", keys=["enter"]),
                "b": ActionBinding(type="key_tap", label="Cancel", keys=["escape"]),
                "x": ActionBinding(type="key_tap", label="Fit", keys=["f"]),
                "y": ActionBinding(type="key_tap", label="Orbit / Tool", keys=["space"]),
                "lb": ActionBinding(type="key_combo_hold", label="Alt Modifier", keys=["alt"]),
                "rb": ActionBinding(type="key_combo_hold", label="Shift Modifier", keys=["shift"]),
                "back": ActionBinding(type="key_tap", label="Properties", keys=["p"]),
                "start": ActionBinding(type="key_tap", label="Search / Command", keys=["s"]),
                "guide": ActionBinding(
                    type="special_tap", label="System Menu", special="system_menu"
                ),
                "left_stick_press": ActionBinding(
                    type="mouse_button_hold",
                    label="Orbit Hold",
                    mouse_button="middle",
                ),
                "right_stick_press": ActionBinding(
                    type="mouse_button_tap",
                    label="Context Click",
                    mouse_button="right",
                ),
            },
            dpad={
                "up": ActionBinding(type="key_tap", label="Up", keys=["up"]),
                "down": ActionBinding(type="key_tap", label="Down", keys=["down"]),
                "left": ActionBinding(type="key_tap", label="Left", keys=["left"]),
                "right": ActionBinding(type="key_tap", label="Right", keys=["right"]),
            },
        )

    def _on_close(self) -> None:
        self.stop_active_mapping(silent=True)
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def launch_ui(project_root: Path, bindings_dir: Path, profiles_dir: Path) -> None:
    app = ProfileEditorApp(project_root, bindings_dir, profiles_dir)
    app.run()
