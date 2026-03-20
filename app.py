from __future__ import annotations

import hashlib
from typing import Any

try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except Exception:  # pragma: no cover
    tk = None
    ttk = None
    messagebox = None

from ur_client import (
    AppSettings,
    URClient,
    format_value,
    interface_label,
    interface_note,
    interface_options,
    pretty_json,
    resolve_port,
)


SETTINGS = AppSettings(
    host="192.168.163.128",
    interface_name="primary",
    port=None,
    connect_timeout=5.0,
    read_timeout=5.0,
    reconnect_delay=2.0,
    save_sqlite=True,
    sqlite_path="runtime/ur_monitor.sqlite3",
    save_ndjson=True,
    ndjson_path="runtime/events.ndjson",
    save_snapshot_json=True,
    snapshot_json_path="runtime/latest_snapshot.json",
    diagnostics_enabled=True,
    diagnostics_path="runtime/diagnostics.ndjson",
    diagnostics_export_dir="runtime/debug_exports",
    error_db_enabled=True,
    error_db_path="ur_error_codes.sqlite3",
    recent_packet_limit=400,
    auto_start=True,
    favorite_keys=[
        "robot.mode",
        "robot.control_mode",
        "robot.safety_mode",
        "robot.is_program_running",
        "robot.is_protective_stopped",
        "tcp.pose.x",
        "tcp.pose.y",
        "tcp.pose.z",
        "joints.base.q_actual",
        "joints.shoulder.q_actual",
        "joints.elbow.q_actual",
        "joints.wrist_1.q_actual",
        "joints.wrist_2.q_actual",
        "joints.wrist_3.q_actual",
        "messages.latest_key.robot_message_code",
        "messages.latest_key.robot_message_title",
        "messages.latest_key.key_text_message",
        "messages.latest_with_code.robot_message_code",
        "messages.latest_with_code.formatted_error_code",
        "messages.latest_with_code.category",
        "messages.latest_with_code.text",
        "messages.latest_nonzero_code.robot_message_code",
        "messages.latest_detected_error.detected_error_code",
        "messages.latest_detected_error.title",
        "messages.latest_popup.title",
        "messages.latest_popup.text",
        "diagnostics.latest_raw_detected_error.suspected_error_code",
        "diagnostics.last_export_path",
        "errors.latest.error_code",
        "errors.latest.code",
        "errors.latest.group_title",
        "errors.latest.description",
        "errors.latest.explanation",
        "errors.latest.suggestion",
    ],
)


def format_error_lookup_text(entry: dict[str, Any] | None) -> str:
    if not entry:
        return "Error code\n-\n\nDescription\n-\n\nExplanation\n-\n\nSuggestion\n-"
    error_code = entry.get("error_code") or entry.get("code") or entry.get("lookup_code") or entry.get("normalized_code") or "-"
    description = entry.get("description") or "-"
    explanation = entry.get("explanation") or "-"
    suggestion = entry.get("suggestion") or "-"
    source_document = entry.get("source_document") or ""
    page_start = entry.get("page_start")
    page_end = entry.get("page_end")
    source_kind = entry.get("source_kind") or ""
    found = "yes" if entry.get("found") else "no"
    meta_parts: list[str] = [f"found={found}"]
    if source_kind:
        meta_parts.append(f"source_kind={source_kind}")
    if source_document:
        meta_parts.append(f"source={source_document}")
    if page_start and page_end and page_start == page_end:
        meta_parts.append(f"page={page_start}")
    elif page_start or page_end:
        meta_parts.append(f"page={page_start}-{page_end}")
    if entry.get("section_no"):
        meta_parts.append(f"section={entry.get('section_no')}")
    meta_text = " | ".join(meta_parts)
    return (
        f"Error code\n{error_code}\n\n"
        f"Description\n{description}\n\n"
        f"Explanation\n{explanation}\n\n"
        f"Suggestion\n{suggestion}\n\n"
        f"Info\n{meta_text}"
    ).strip()


class MonitorWindow:
    def __init__(self, root: tk.Tk, settings: AppSettings) -> None:
        self.root = root
        self.root.title("UR Client Interface App")
        self.root.geometry("1740x980")
        self.settings = settings
        self.favorite_keys = list(dict.fromkeys(settings.favorite_keys))
        self.monitor = URClient(settings)
        self.interface_name_by_label = {label: name for name, label in interface_options()}
        self.interface_label_by_name = {name: label for name, label in interface_options()}
        self.status_labels: dict[str, ttk.Label] = {}
        self.key_filter_var = tk.StringVar(value="")
        self.host_var = tk.StringVar(value=settings.host)
        self.interface_var = tk.StringVar(value=self.interface_label_by_name.get(settings.interface_name, interface_label(settings.interface_name)))
        self.port_var = tk.StringVar(value="" if settings.port is None else str(settings.port))
        self.connect_timeout_var = tk.StringVar(value=str(settings.connect_timeout))
        self.read_timeout_var = tk.StringVar(value=str(settings.read_timeout))
        self.reconnect_delay_var = tk.StringVar(value=str(settings.reconnect_delay))
        self.sqlite_path_var = tk.StringVar(value=settings.sqlite_path)
        self.ndjson_path_var = tk.StringVar(value=settings.ndjson_path)
        self.snapshot_json_path_var = tk.StringVar(value=settings.snapshot_json_path)
        self.diagnostics_path_var = tk.StringVar(value=settings.diagnostics_path)
        self.diagnostics_export_dir_var = tk.StringVar(value=settings.diagnostics_export_dir)
        self.error_db_path_var = tk.StringVar(value=settings.error_db_path)
        self.interface_help_var = tk.StringVar(value="")
        self.available_key_preview_var = tk.StringVar(value="")
        self.favorite_key_preview_var = tk.StringVar(value="")
        self.message_detail_var = tk.StringVar(value="Select a message to inspect detected/code/arg/title/text in one line.")
        self._last_message_selection = ""
        self._message_payload_by_iid: dict[str, dict[str, object]] = {}
        self._build_ui()
        self._update_interface_help()
        self._refresh_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        if settings.auto_start:
            self.start_monitor()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=10)
        outer.pack(fill="both", expand=True)

        config = ttk.LabelFrame(outer, text="Settings (edit default values in SETTINGS at the top of app.py)", padding=10)
        config.pack(fill="x")

        ttk.Label(config, text="Host").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.host_var, width=18).grid(row=0, column=1, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(config, text="Interface").grid(row=0, column=2, sticky="w", padx=(0, 6), pady=4)
        self.interface_combo = ttk.Combobox(
            config,
            textvariable=self.interface_var,
            state="readonly",
            values=list(self.interface_name_by_label.keys()),
            width=46,
        )
        self.interface_combo.grid(row=0, column=3, sticky="ew", padx=(0, 10), pady=4)
        self.interface_combo.bind("<<ComboboxSelected>>", lambda _event: self._update_interface_help())

        ttk.Label(config, text="Custom Port").grid(row=0, column=4, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.port_var, width=10).grid(row=0, column=5, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(config, text="Connect Timeout").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.connect_timeout_var, width=10).grid(row=1, column=1, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(config, text="Read Timeout").grid(row=1, column=2, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.read_timeout_var, width=10).grid(row=1, column=3, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(config, text="Reconnect Delay").grid(row=1, column=4, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.reconnect_delay_var, width=10).grid(row=1, column=5, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(config, text="SQLite").grid(row=2, column=0, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.sqlite_path_var, width=40).grid(row=2, column=1, columnspan=2, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(config, text="NDJSON").grid(row=2, column=3, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.ndjson_path_var, width=40).grid(row=2, column=4, columnspan=2, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(config, text="Snapshot JSON").grid(row=3, column=0, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.snapshot_json_path_var, width=40).grid(row=3, column=1, columnspan=5, sticky="ew", pady=4)

        ttk.Label(config, text="Diagnostics NDJSON").grid(row=4, column=0, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.diagnostics_path_var, width=40).grid(row=4, column=1, columnspan=2, sticky="ew", padx=(0, 10), pady=4)

        ttk.Label(config, text="Debug Export Dir").grid(row=4, column=3, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.diagnostics_export_dir_var, width=40).grid(row=4, column=4, columnspan=2, sticky="ew", pady=4)

        ttk.Label(config, text="Error Code DB").grid(row=5, column=0, sticky="w", padx=(0, 6), pady=4)
        ttk.Entry(config, textvariable=self.error_db_path_var, width=40).grid(row=5, column=1, columnspan=5, sticky="ew", pady=4)

        ttk.Label(config, textvariable=self.interface_help_var, anchor="w").grid(row=6, column=0, columnspan=6, sticky="ew", pady=(6, 0))

        for col in range(6):
            config.columnconfigure(col, weight=1)

        buttons = ttk.Frame(outer)
        buttons.pack(fill="x", pady=(10, 8))
        ttk.Button(buttons, text="Apply Settings", command=self.apply_settings_from_ui).pack(side="left")
        ttk.Button(buttons, text="Start", command=self.start_monitor).pack(side="left", padx=6)
        ttk.Button(buttons, text="Stop", command=self.stop_monitor).pack(side="left")
        ttk.Button(buttons, text="Reset Storage", command=self.reset_storage).pack(side="left", padx=6)
        ttk.Button(buttons, text="Export Debug Bundle", command=self.export_debug_bundle).pack(side="left", padx=6)
        ttk.Button(buttons, text="Restore Default Fields", command=self.restore_default_favorites).pack(side="left", padx=6)

        main = ttk.PanedWindow(outer, orient="horizontal")
        main.pack(fill="both", expand=True)

        left = ttk.Frame(main, padding=4)
        right = ttk.Frame(main, padding=4)
        main.add(left, weight=0)
        main.add(right, weight=1)

        status_frame = ttk.LabelFrame(left, text="Status", padding=8)
        status_frame.pack(fill="x")
        status_keys = [
            "running",
            "connected",
            "status",
            "host",
            "port",
            "interface_name",
            "packet_count",
            "last_packet_at",
            "last_heartbeat_at",
            "last_error",
            "last_debug_export",
            "error_db_available",
            "latest_error_code",
            "latest_error_title",
        ]
        for row, key in enumerate(status_keys):
            ttk.Label(status_frame, text=key, width=18).grid(row=row, column=0, sticky="nw", padx=(0, 8), pady=2)
            label = ttk.Label(status_frame, text="", width=54)
            label.grid(row=row, column=1, sticky="w", pady=2)
            self.status_labels[key] = label
        status_frame.columnconfigure(1, weight=1)

        key_frame = ttk.LabelFrame(left, text="Field Selection", padding=8)
        key_frame.pack(fill="both", expand=True, pady=(8, 0))

        filter_row = ttk.Frame(key_frame)
        filter_row.pack(fill="x")
        ttk.Label(filter_row, text="Filter").pack(side="left")
        key_filter_entry = ttk.Entry(filter_row, textvariable=self.key_filter_var)
        key_filter_entry.pack(side="left", fill="x", expand=True, padx=(6, 0))
        key_filter_entry.bind("<KeyRelease>", lambda _event: self.refresh_available_keys())

        list_row = ttk.Frame(key_frame)
        list_row.pack(fill="both", expand=True, pady=(8, 0))

        available_frame = ttk.LabelFrame(list_row, text="All Available Fields", padding=6)
        available_frame.grid(row=0, column=0, sticky="nsew")
        self.available_keys_listbox = tk.Listbox(available_frame, selectmode="extended", exportselection=False, width=48)
        available_y = ttk.Scrollbar(available_frame, orient="vertical", command=self.available_keys_listbox.yview)
        available_x = ttk.Scrollbar(available_frame, orient="horizontal", command=self.available_keys_listbox.xview)
        self.available_keys_listbox.configure(yscrollcommand=available_y.set, xscrollcommand=available_x.set)
        self.available_keys_listbox.grid(row=0, column=0, sticky="nsew")
        available_y.grid(row=0, column=1, sticky="ns")
        available_x.grid(row=1, column=0, sticky="ew")
        self.available_keys_listbox.bind("<<ListboxSelect>>", lambda _event: self._update_available_preview())
        self.available_keys_listbox.bind("<Double-Button-1>", lambda _event: self.add_selected_keys())
        ttk.Entry(available_frame, textvariable=self.available_key_preview_var, state="readonly").grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        available_frame.columnconfigure(0, weight=1)
        available_frame.rowconfigure(0, weight=1)

        middle_buttons = ttk.Frame(list_row)
        middle_buttons.grid(row=0, column=1, sticky="ns", padx=8)
        ttk.Button(middle_buttons, text="Add ->", command=self.add_selected_keys).pack(fill="x", pady=2)
        ttk.Button(middle_buttons, text="<- Remove", command=self.remove_selected_favorites).pack(fill="x", pady=2)
        ttk.Button(middle_buttons, text="Clear All", command=self.clear_favorites).pack(fill="x", pady=2)

        favorite_frame = ttk.LabelFrame(list_row, text="Selected Fields", padding=6)
        favorite_frame.grid(row=0, column=2, sticky="nsew")
        self.favorite_listbox = tk.Listbox(favorite_frame, selectmode="extended", exportselection=False, width=48)
        favorite_y = ttk.Scrollbar(favorite_frame, orient="vertical", command=self.favorite_listbox.yview)
        favorite_x = ttk.Scrollbar(favorite_frame, orient="horizontal", command=self.favorite_listbox.xview)
        self.favorite_listbox.configure(yscrollcommand=favorite_y.set, xscrollcommand=favorite_x.set)
        self.favorite_listbox.grid(row=0, column=0, sticky="nsew")
        favorite_y.grid(row=0, column=1, sticky="ns")
        favorite_x.grid(row=1, column=0, sticky="ew")
        self.favorite_listbox.bind("<<ListboxSelect>>", lambda _event: self._update_favorite_preview())
        self.favorite_listbox.bind("<Double-Button-1>", lambda _event: self.remove_selected_favorites())
        ttk.Entry(favorite_frame, textvariable=self.favorite_key_preview_var, state="readonly").grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        favorite_frame.columnconfigure(0, weight=1)
        favorite_frame.rowconfigure(0, weight=1)

        list_row.columnconfigure(0, weight=1)
        list_row.columnconfigure(2, weight=1)
        list_row.rowconfigure(0, weight=1)

        notebook = ttk.Notebook(right)
        notebook.pack(fill="both", expand=True)

        selected_tab = ttk.Frame(notebook, padding=6)
        messages_tab = ttk.Frame(notebook, padding=6)
        key_message_tab = ttk.Frame(notebook, padding=6)
        code_message_tab = ttk.Frame(notebook, padding=6)
        error_info_tab = ttk.Frame(notebook, padding=6)
        snapshot_tab = ttk.Frame(notebook, padding=6)
        notebook.add(selected_tab, text="Selected Values")
        notebook.add(messages_tab, text="Message History")
        notebook.add(key_message_tab, text="Latest KeyMessage")
        notebook.add(code_message_tab, text="Latest Code Message")
        notebook.add(error_info_tab, text="Error Details")
        notebook.add(snapshot_tab, text="Full Snapshot")

        self.selected_tree = ttk.Treeview(selected_tab, columns=("key", "value"), show="headings")
        self.selected_tree.heading("key", text="Key")
        self.selected_tree.heading("value", text="Value")
        self.selected_tree.column("key", width=480, anchor="w")
        self.selected_tree.column("value", width=940, anchor="w")
        selected_y = ttk.Scrollbar(selected_tab, orient="vertical", command=self.selected_tree.yview)
        selected_x = ttk.Scrollbar(selected_tab, orient="horizontal", command=self.selected_tree.xview)
        self.selected_tree.configure(yscrollcommand=selected_y.set, xscrollcommand=selected_x.set)
        self.selected_tree.grid(row=0, column=0, sticky="nsew")
        selected_y.grid(row=0, column=1, sticky="ns")
        selected_x.grid(row=1, column=0, sticky="ew")
        selected_tab.columnconfigure(0, weight=1)
        selected_tab.rowconfigure(0, weight=1)

        history_top = ttk.Frame(messages_tab)
        history_top.pack(fill="both", expand=True)
        columns = ("received_at", "category", "detected_code", "code", "arg", "source", "title", "text")
        self.message_tree = ttk.Treeview(history_top, columns=columns, show="headings", height=12)
        headings = {
            "received_at": "Timestamp",
            "category": "category",
            "detected_code": "detected",
            "code": "code",
            "arg": "arg",
            "source": "source",
            "title": "title",
            "text": "text",
        }
        widths = {
            "received_at": 210,
            "category": 130,
            "detected_code": 110,
            "code": 80,
            "arg": 80,
            "source": 140,
            "title": 260,
            "text": 620,
        }
        for key, heading in headings.items():
            self.message_tree.heading(key, text=heading)
            self.message_tree.column(key, width=widths[key], anchor="w", stretch=True)
        message_y = ttk.Scrollbar(history_top, orient="vertical", command=self.message_tree.yview)
        message_x = ttk.Scrollbar(history_top, orient="horizontal", command=self.message_tree.xview)
        self.message_tree.configure(yscrollcommand=message_y.set, xscrollcommand=message_x.set)
        self.message_tree.grid(row=0, column=0, sticky="nsew")
        message_y.grid(row=0, column=1, sticky="ns")
        message_x.grid(row=1, column=0, sticky="ew")
        history_top.columnconfigure(0, weight=1)
        history_top.rowconfigure(0, weight=1)
        self.message_tree.bind("<<TreeviewSelect>>", self._on_message_selected)

        ttk.Label(messages_tab, textvariable=self.message_detail_var, anchor="w").pack(fill="x", pady=(8, 6))
        self.message_detail_text = tk.Text(messages_tab, wrap="word", height=18)
        self.message_detail_text.pack(fill="both", expand=True)

        self.key_message_text = tk.Text(key_message_tab, wrap="word")
        self.key_message_text.pack(fill="both", expand=True)

        self.code_message_text = tk.Text(code_message_tab, wrap="word")
        self.code_message_text.pack(fill="both", expand=True)

        self.error_info_text = tk.Text(error_info_tab, wrap="word")
        self.error_info_text.pack(fill="both", expand=True)

        self.snapshot_text = tk.Text(snapshot_tab, wrap="word")
        self.snapshot_text.pack(fill="both", expand=True)

        ttk.Label(
            outer,
            anchor="w",
            text=(
                "latest is only the most recent message, so it can be overwritten immediately by another safety_mode message. "
                "If an error occurs but is not visible on screen, click [Export Debug Bundle] and send the generated ZIP file as-is."
            ),
        ).pack(fill="x", pady=(8, 0))

    def _safe_error(self, title: str, message: str) -> None:
        if messagebox is not None:
            messagebox.showerror(title, message)
            return
        raise RuntimeError(message)

    def _safe_ask_yes_no(self, title: str, message: str) -> bool:
        if messagebox is None:
            return False
        return bool(messagebox.askyesno(title, message))

    def _selected_interface_name(self) -> str:
        label = self.interface_var.get().strip()
        return self.interface_name_by_label.get(label, "primary_ro")

    def _selected_port(self) -> int:
        interface_name = self._selected_interface_name()
        port_text = self.port_var.get().strip()
        port = int(port_text) if port_text else None
        return resolve_port(interface_name, port)

    def _update_interface_help(self) -> None:
        try:
            interface_name = self._selected_interface_name()
            port_text = self.port_var.get().strip()
            if interface_name == "custom":
                help_text = "Enter a custom port manually. Example: 30011"
            elif port_text:
                help_text = f"Selected: {interface_label(interface_name)} | Manual port override: {port_text}"
            else:
                help_text = f"Selected: {interface_label(interface_name)} | Auto port: {resolve_port(interface_name, None)}"
            help_text += f" | {interface_note(interface_name)}"
            self.interface_help_var.set(help_text)
        except Exception as exc:
            self.interface_help_var.set(str(exc))

    def apply_settings_from_ui(self) -> None:
        try:
            if self.monitor.running:
                raise RuntimeError("You cannot change settings while the monitor is running. Stop it first.")
            interface_name = self._selected_interface_name()
            port_text = self.port_var.get().strip()
            port = int(port_text) if port_text else None
            if interface_name == "custom" and port is None:
                raise ValueError("Please enter a custom port.")
            self.settings.host = self.host_var.get().strip()
            self.settings.interface_name = interface_name
            self.settings.port = port
            self.settings.connect_timeout = float(self.connect_timeout_var.get().strip())
            self.settings.read_timeout = float(self.read_timeout_var.get().strip())
            self.settings.reconnect_delay = float(self.reconnect_delay_var.get().strip())
            self.settings.sqlite_path = self.sqlite_path_var.get().strip()
            self.settings.ndjson_path = self.ndjson_path_var.get().strip()
            self.settings.snapshot_json_path = self.snapshot_json_path_var.get().strip()
            self.settings.diagnostics_path = self.diagnostics_path_var.get().strip()
            self.settings.diagnostics_export_dir = self.diagnostics_export_dir_var.get().strip()
            self.settings.error_db_path = self.error_db_path_var.get().strip()
            self.settings.favorite_keys = list(self.favorite_keys)
            self.monitor.close()
            self.monitor = URClient(self.settings)
            self._update_interface_help()
            self._refresh_ui_now()
        except Exception as exc:
            self._safe_error("Settings Error", str(exc))

    def start_monitor(self) -> None:
        try:
            self.apply_settings_from_ui()
            self.monitor.start()
            self._refresh_ui_now()
        except Exception as exc:
            self._safe_error("Start Failed", str(exc))

    def stop_monitor(self) -> None:
        self.monitor.stop()
        self._refresh_ui_now()

    def reset_storage(self) -> None:
        answer = self._safe_ask_yes_no("Reset Storage", "Delete files in the runtime directory and start fresh?")
        if not answer:
            return
        try:
            self.apply_settings_from_ui()
            self.monitor.reset_storage()
            self._refresh_ui_now()
        except Exception as exc:
            self._safe_error("Reset Failed", str(exc))

    def export_debug_bundle(self) -> None:
        try:
            note = (
                "Please send this ZIP as-is. Even if messages.latest_detected_error is empty, raw packets remain in recent_packets.json and diagnostics.ndjson."
            )
            path = self.monitor.export_debug_bundle(note=note)
            self._refresh_ui_now()
            if messagebox is not None:
                messagebox.showinfo("Debug Bundle Exported", f"The file was saved.\n{path}\n\nPlease send this ZIP file as-is.")
        except Exception as exc:
            self._safe_error("Debug Export Failed", str(exc))

    def restore_default_favorites(self) -> None:
        self.favorite_keys = list(dict.fromkeys(AppSettings().favorite_keys))
        self.refresh_favorite_listbox()
        self._refresh_ui_now()

    def add_selected_keys(self) -> None:
        selected_indices = self.available_keys_listbox.curselection()
        new_keys = [self.available_keys_listbox.get(index) for index in selected_indices]
        self.favorite_keys = list(dict.fromkeys([*self.favorite_keys, *new_keys]))
        self.refresh_favorite_listbox()
        self._refresh_ui_now()

    def remove_selected_favorites(self) -> None:
        selected_indices = list(self.favorite_listbox.curselection())
        selected_values = {self.favorite_listbox.get(index) for index in selected_indices}
        self.favorite_keys = [key for key in self.favorite_keys if key not in selected_values]
        self.refresh_favorite_listbox()
        self._refresh_ui_now()

    def clear_favorites(self) -> None:
        self.favorite_keys = []
        self.refresh_favorite_listbox()
        self._refresh_ui_now()

    def _update_available_preview(self) -> None:
        selected = self.available_keys_listbox.curselection()
        self.available_key_preview_var.set(self.available_keys_listbox.get(selected[0]) if selected else "")

    def _update_favorite_preview(self) -> None:
        selected = self.favorite_listbox.curselection()
        self.favorite_key_preview_var.set(self.favorite_listbox.get(selected[0]) if selected else "")

    def refresh_favorite_listbox(self) -> None:
        current_selection = {self.favorite_listbox.get(i) for i in self.favorite_listbox.curselection()}
        self.favorite_listbox.delete(0, "end")
        for index, key in enumerate(self.favorite_keys):
            self.favorite_listbox.insert("end", key)
            if key in current_selection:
                self.favorite_listbox.selection_set(index)
        self._update_favorite_preview()

    def refresh_available_keys(self) -> None:
        selected_values = {self.available_keys_listbox.get(i) for i in self.available_keys_listbox.curselection()}
        all_keys = self.monitor.keys()
        filter_text = self.key_filter_var.get().strip().lower()
        filtered = [key for key in all_keys if filter_text in key.lower()]
        current = list(self.available_keys_listbox.get(0, "end"))
        if current == filtered:
            self._update_available_preview()
            return
        self.available_keys_listbox.delete(0, "end")
        for index, key in enumerate(filtered):
            self.available_keys_listbox.insert("end", key)
            if key in selected_values:
                self.available_keys_listbox.selection_set(index)
        self._update_available_preview()

    def _refresh_ui(self) -> None:
        self._refresh_ui_now()
        self.root.after(self.settings.window_refresh_ms, self._refresh_ui)

    def _refresh_ui_now(self) -> None:
        snapshot = self.monitor.snapshot()
        meta = snapshot.get("meta", {})
        latest_error = self.monitor.latest_error_details() or {}
        derived_status = {
            "error_db_available": self.monitor.read("error_db.available", ""),
            "latest_error_code": latest_error.get("error_code") or latest_error.get("code", ""),
            "latest_error_title": latest_error.get("group_title") or latest_error.get("description") or "",
        }
        for key, label in self.status_labels.items():
            value = meta.get(key, derived_status.get(key, ""))
            label.config(text=str(value))
        self.refresh_available_keys()
        self.refresh_favorite_listbox()
        self._refresh_selected_tree()
        self._refresh_message_tree()
        self._set_text(self.key_message_text, pretty_json(self.monitor.latest_key_message_dict()))
        self._set_text(self.code_message_text, pretty_json({
            "latest_with_code": self.monitor.latest_code_message_dict(),
            "latest_nonzero_code": self.monitor.latest_nonzero_code_message_dict(),
            "latest_detected_error": self.monitor.latest_detected_error_message_dict(),
            "latest_popup": self.monitor.latest_popup_message_dict(),
            "latest_raw_detected_error": self.monitor.read("diagnostics.latest_raw_detected_error", {}),
        }))
        latest_error_text = "\n\n".join([
            "[latest]\n" + format_error_lookup_text(self.monitor.latest_error_details()),
            "[from message]\n" + format_error_lookup_text(self.monitor.latest_message_error_details()),
            "[from raw packet]\n" + format_error_lookup_text(self.monitor.latest_raw_error_details()),
        ])
        self._set_text(self.error_info_text, latest_error_text)
        self._set_text(self.snapshot_text, pretty_json(snapshot))
        self._update_interface_help()

    def _refresh_selected_tree(self) -> None:
        selected_key = ""
        selected_items = self.selected_tree.selection()
        if selected_items:
            values = self.selected_tree.item(selected_items[0], "values")
            if values:
                selected_key = str(values[0])
        for item in self.selected_tree.get_children():
            self.selected_tree.delete(item)
        selected_iid = None
        for index, key in enumerate(self.favorite_keys):
            iid = f"favorite-{index}"
            self.selected_tree.insert("", "end", iid=iid, values=(key, format_value(self.monitor.get(key, None))))
            if key == selected_key:
                selected_iid = iid
        if selected_iid is not None:
            self.selected_tree.selection_set(selected_iid)
            self.selected_tree.see(selected_iid)

    def _message_iid(self, message_dict: dict[str, object]) -> str:
        raw = "|".join(
            [
                str(message_dict.get("received_at", "")),
                str(message_dict.get("category", "")),
                str(message_dict.get("robot_message_code", "")),
                str(message_dict.get("robot_message_argument", "")),
                str(message_dict.get("title", "")),
                str(message_dict.get("text", "")),
            ]
        )
        return hashlib.sha1(raw.encode("utf-8", errors="replace")).hexdigest()

    def _refresh_message_tree(self) -> None:
        selected = self.message_tree.selection()
        if selected:
            self._last_message_selection = selected[0]
        messages = [item.to_dict() for item in self.monitor.messages(limit=self.settings.message_history_limit)]
        self._message_payload_by_iid = {}
        for item in self.message_tree.get_children():
            self.message_tree.delete(item)
        for message_dict in messages:
            iid = self._message_iid(message_dict)
            self._message_payload_by_iid[iid] = message_dict
            code = message_dict.get("robot_message_code")
            arg = message_dict.get("robot_message_argument")
            detected_code = message_dict.get("detected_error_code") or message_dict.get("formatted_error_code") or ""
            title = str(message_dict.get("title") or "")
            text = str(message_dict.get("text") or "")
            source = str(message_dict.get("source_name") or message_dict.get("source") or "")
            self.message_tree.insert(
                "",
                "end",
                iid=iid,
                values=(
                    str(message_dict.get("received_at") or ""),
                    str(message_dict.get("category") or ""),
                    str(detected_code),
                    "" if code is None else str(code),
                    "" if arg is None else str(arg),
                    source,
                    title,
                    text.replace("\n", " "),
                ),
            )
        if self._last_message_selection and self._last_message_selection in self._message_payload_by_iid:
            self.message_tree.selection_set(self._last_message_selection)
            self.message_tree.see(self._last_message_selection)
            self._show_message_detail(self._message_payload_by_iid[self._last_message_selection])
        elif messages:
            first_iid = self._message_iid(messages[0])
            self.message_tree.selection_set(first_iid)
            self.message_tree.see(first_iid)
            self._last_message_selection = first_iid
            self._show_message_detail(messages[0])
        else:
            self._last_message_selection = ""
            self.message_detail_var.set("No messages have been received yet.")
            self._set_text(self.message_detail_text, "")

    def _on_message_selected(self, _event: object | None = None) -> None:
        selected = self.message_tree.selection()
        if not selected:
            return
        iid = selected[0]
        self._last_message_selection = iid
        payload = self._message_payload_by_iid.get(iid)
        if payload is not None:
            self._show_message_detail(payload)

    def _show_message_detail(self, payload: dict[str, object]) -> None:
        code = payload.get("robot_message_code")
        arg = payload.get("robot_message_argument")
        detected = payload.get("detected_error_code") or payload.get("formatted_error_code") or ""
        title = payload.get("title") or ""
        text = payload.get("text") or ""
        self.message_detail_var.set(
            f"category={payload.get('category') or ''} | detected={detected} | code={'' if code is None else code} | arg={'' if arg is None else arg} | title={title} | text={text}"
        )
        lookup = self.monitor.lookup_error(str(detected)) if detected else None
        detail_payload: dict[str, Any] = {"message": payload}
        if lookup is not None:
            detail_payload["error_lookup"] = lookup
        pretty = pretty_json(detail_payload)
        if lookup is not None:
            pretty += "\n\n===== Error code / Description / Explanation / Suggestion =====\n" + format_error_lookup_text(lookup)
        self._set_text(self.message_detail_text, pretty)

    @staticmethod
    def _set_text(widget: tk.Text, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def _on_close(self) -> None:
        try:
            self.monitor.close()
        finally:
            self.root.destroy()


def main() -> int:
    if tk is None or ttk is None:
        raise RuntimeError("tkinter is not available. Please check your Windows Python installation.")
    root = tk.Tk()
    style = ttk.Style(root)
    if "vista" in style.theme_names():
        style.theme_use("vista")
    MonitorWindow(root, SETTINGS)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
