from __future__ import annotations

import argparse
import json
import sys
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import tkinter as tk
    from tkinter import messagebox, ttk
except Exception:  # pragma: no cover
    tk = None
    ttk = None
    messagebox = None

from ur_client import ClientInterfaceAPI, interface_label


DEFAULT_HOST = "192.168.163.130"
DEFAULT_INTERFACE = "primary_ro"
POLL_MS = 500
DEFAULT_STALE_SECONDS = 3.0
DEFAULT_HISTORY_LIMIT = 200
SUPPORTED_INTERFACES = ["primary_ro", "primary"]
DEFAULT_LOG_FILE = ""


def build_api(host: str, interface_name: str, port: int | None, error_db_path: str = "ur_error_codes.sqlite3") -> ClientInterfaceAPI:
    return ClientInterfaceAPI(
        host=host,
        interface_name=interface_name,
        port=port,
        auto_start=False,
        wait_ready=False,
        connect_timeout=3.0,
        read_timeout=3.0,
        reconnect_delay=2.0,
        error_db_path=error_db_path,
        save_sqlite=False,
        save_ndjson=False,
        save_snapshot_json=False,
        diagnostics_enabled=False,
        message_history_limit=50,
        recent_packet_limit=120,
    )


def text_or_dash(value: Any) -> str:
    text = "" if value is None else str(value).strip()
    return text or "-"


def bool_text(value: Any) -> str:
    return "YES" if bool(value) else "NO"


def json_signature(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def parse_iso_datetime(value: Any) -> datetime | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def age_seconds(value: Any) -> float | None:
    dt = parse_iso_datetime(value)
    if dt is None:
        return None
    now = datetime.now(timezone.utc)
    try:
        return max(0.0, (now - dt.astimezone(timezone.utc)).total_seconds())
    except Exception:
        return None


def format_age(value: Any) -> str:
    seconds = age_seconds(value)
    if seconds is None:
        return "-"
    if seconds < 1.0:
        return f"{seconds:.1f}s"
    if seconds < 60.0:
        return f"{seconds:.0f}s"
    minutes, rem = divmod(int(seconds), 60)
    if minutes < 60:
        return f"{minutes}m {rem}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes}m"


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def compact_ts(value: Any) -> str:
    dt = parse_iso_datetime(value)
    if dt is None:
        return text_or_dash(value)
    return dt.astimezone().strftime("%Y-%m-%d %H:%M:%S")


def active_alarm_text(safety_mode: Any, protective_stop: Any, emergency_stop: Any) -> str:
    if bool(emergency_stop):
        return "ACTIVE - EMERGENCY STOP"
    if bool(protective_stop):
        return "ACTIVE - PROTECTIVE STOP"
    mode = str(safety_mode or "").strip().upper()
    if mode and mode != "NORMAL":
        return f"ACTIVE - {mode}"
    return "NORMAL"


def packet_stream_state(connected: Any, status: Any, last_packet_at: Any, stale_seconds: float) -> str:
    if not bool(connected):
        return str(status or "DISCONNECTED").upper()
    seconds = age_seconds(last_packet_at)
    if seconds is None:
        return "WAITING"
    if seconds > max(0.5, float(stale_seconds)):
        return "STALE"
    return "LIVE"


def is_meaningful_alarm(entry: dict[str, Any]) -> bool:
    if not entry:
        return False
    fields = [
        entry.get("error_code"),
        entry.get("code"),
        entry.get("description"),
        entry.get("group_title"),
        entry.get("explanation"),
        entry.get("display_title"),
    ]
    return any(str(value or "").strip() for value in fields)


def selected_alarm_entry(api: ClientInterfaceAPI, include_raw: bool) -> dict[str, Any]:
    entry = api.latest_message_error_details() or {}
    if is_meaningful_alarm(entry):
        return entry
    if include_raw:
        raw = api.latest_raw_error_details() or {}
        if is_meaningful_alarm(raw):
            return raw
    return {}


def popup_entry(api: ClientInterfaceAPI) -> dict[str, Any]:
    popup = {
        "received_at": api.read("messages.latest_popup.received_at", ""),
        "title": api.read("messages.latest_popup.title", ""),
        "text": api.read("messages.latest_popup.text", ""),
    }
    if popup["title"] or popup["text"]:
        return popup
    return {}


def latest_code_text(alarm: dict[str, Any]) -> str:
    return text_or_dash(alarm.get("error_code") or alarm.get("code")) if alarm else "-"


def current_view(api: ClientInterfaceAPI, include_raw: bool, stale_seconds: float) -> dict[str, Any]:
    alarm = selected_alarm_entry(api, include_raw=include_raw)
    last_packet_at = api.read("meta.last_packet_at", "")
    return {
        "connected": api.connected,
        "status": api.status,
        "packet_count": api.packet_count,
        "robot_mode": api.read("robot.mode", ""),
        "safety_mode": api.read("robot.safety_mode", ""),
        "protective_stop": bool(api.read("robot.is_protective_stopped", False)),
        "emergency_stop": bool(api.read("robot.is_emergency_stopped", False)),
        "last_error": api.read("meta.last_error", ""),
        "last_packet_at": last_packet_at,
        "last_heartbeat_at": api.read("meta.last_heartbeat_at", ""),
        "data_age": format_age(last_packet_at),
        "stream_state": packet_stream_state(api.connected, api.status, last_packet_at, stale_seconds),
        "alarm": alarm,
        "latest_code": latest_code_text(alarm),
        "popup": popup_entry(api),
    }


def format_alarm_text(entry: dict[str, Any]) -> str:
    if not entry:
        return "No detected alarm message."
    parts = [
        ("Observed", entry.get("observed_at")),
        ("Source", entry.get("source_kind")),
        ("Error code", entry.get("error_code") or entry.get("code")),
        ("Group", entry.get("group_title")),
        ("Description", entry.get("description") or entry.get("display_title")),
        ("Explanation", entry.get("explanation")),
        ("Suggestion", entry.get("suggestion")),
    ]
    return "\n\n".join(f"{label}\n{text_or_dash(value)}" for label, value in parts)


def format_popup_text(popup: dict[str, Any]) -> str:
    if not popup:
        return "No popup message."
    parts = [
        ("Observed", popup.get("received_at")),
        ("Title", popup.get("title")),
        ("Text", popup.get("text")),
    ]
    return "\n\n".join(f"{label}\n{text_or_dash(value)}" for label, value in parts)


def format_lookup_text(result: dict[str, Any] | None) -> str:
    if not result:
        return "No lookup result."
    parts = [
        ("Requested", result.get("input_code") or result.get("lookup_code") or result.get("error_code")),
        ("Resolved", result.get("error_code") or result.get("code")),
        ("Found", "YES" if result.get("found") else "NO"),
        ("Group", result.get("group_title")),
        ("Description", result.get("description")),
        ("Explanation", result.get("explanation")),
        ("Suggestion", result.get("suggestion")),
    ]
    return "\n\n".join(f"{label}\n{text_or_dash(value)}" for label, value in parts)


def format_search_results(results: list[dict[str, Any]]) -> str:
    if not results:
        return "No search results."
    lines: list[str] = []
    for index, item in enumerate(results, start=1):
        code = text_or_dash(item.get("error_code") or item.get("code"))
        title = text_or_dash(item.get("group_title") or item.get("description"))
        desc = text_or_dash(item.get("description"))
        lines.append(f"{index}. {code} | {title}\n   {desc}")
    return "\n\n".join(lines)


def alarm_key(entry: dict[str, Any]) -> str:
    if not entry:
        return ""
    key = {
        "source_kind": entry.get("source_kind"),
        "error_code": entry.get("error_code") or entry.get("code"),
        "group_title": entry.get("group_title"),
        "description": entry.get("description") or entry.get("display_title"),
        "explanation": entry.get("explanation"),
        "suggestion": entry.get("suggestion"),
    }
    return json_signature(key)


def popup_key(entry: dict[str, Any]) -> str:
    if not entry:
        return ""
    return json_signature({"title": entry.get("title"), "text": entry.get("text")})


class EventRecorder:
    def __init__(self, history_limit: int = DEFAULT_HISTORY_LIMIT, log_file: str = "") -> None:
        self.history_limit = max(10, int(history_limit))
        self.event_lines: deque[str] = deque(maxlen=self.history_limit)
        self.alarm_lines: deque[str] = deque(maxlen=self.history_limit)
        self._last_state_sig = ""
        self._last_alarm_key = ""
        self._last_popup_key = ""
        self.log_path = Path(log_file).expanduser().resolve() if str(log_file or "").strip() else None
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def reset(self) -> None:
        self.event_lines.clear()
        self.alarm_lines.clear()
        self._last_state_sig = ""
        self._last_alarm_key = ""
        self._last_popup_key = ""

    def _append_line(self, target: deque[str], line: str) -> None:
        target.append(line)

    def _write_event(self, event: dict[str, Any]) -> None:
        if self.log_path is None:
            return
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")

    def _make_event(self, kind: str, summary: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "ts": now_iso(),
            "kind": kind,
            "summary": summary,
            "payload": payload or {},
        }

    def process(self, view: dict[str, Any]) -> list[dict[str, Any]]:
        produced: list[dict[str, Any]] = []

        state_event = {
            "connected": view.get("connected"),
            "status": view.get("status"),
            "robot_mode": view.get("robot_mode"),
            "safety_mode": view.get("safety_mode"),
            "protective_stop": view.get("protective_stop"),
            "emergency_stop": view.get("emergency_stop"),
            "last_error": view.get("last_error"),
            "stream_state": view.get("stream_state"),
        }
        state_sig = json_signature(state_event)
        if state_sig != self._last_state_sig:
            self._last_state_sig = state_sig
            summary = (
                "STATE "
                f"connected={bool_text(view.get('connected'))} "
                f"status={text_or_dash(view.get('status'))} "
                f"stream={text_or_dash(view.get('stream_state'))} "
                f"robot={text_or_dash(view.get('robot_mode'))} "
                f"safety={text_or_dash(view.get('safety_mode'))} "
                f"protective={bool_text(view.get('protective_stop'))} "
                f"emergency={bool_text(view.get('emergency_stop'))}"
            )
            event = self._make_event("state", summary, state_event)
            self._append_line(self.event_lines, f"{compact_ts(event['ts'])}  {summary}")
            self._write_event(event)
            produced.append(event)
            if view.get("last_error"):
                connect_summary = f"CONNECT_ERROR {view['last_error']}"
                error_event = self._make_event("connect_error", connect_summary, {"last_error": view.get("last_error")})
                self._append_line(self.event_lines, f"{compact_ts(error_event['ts'])}  {connect_summary}")
                self._write_event(error_event)
                produced.append(error_event)

        alarm = view.get("alarm") or {}
        current_alarm_key = alarm_key(alarm)
        if current_alarm_key != self._last_alarm_key:
            if alarm:
                code = text_or_dash(alarm.get("error_code") or alarm.get("code"))
                title = text_or_dash(alarm.get("group_title") or alarm.get("description") or alarm.get("display_title"))
                summary = f"ALARM {code} | {title}"
                payload = {"alarm": alarm, "state": state_event}
                event = self._make_event("alarm", summary, payload)
                self._append_line(self.event_lines, f"{compact_ts(event['ts'])}  {summary}")
                self._append_line(self.alarm_lines, f"{compact_ts(event['ts'])}  {code} | {title}")
                self._write_event(event)
                produced.append(event)
            elif self._last_alarm_key:
                summary = "ALARM_CLEAR"
                payload = {"state": state_event}
                event = self._make_event("alarm_clear", summary, payload)
                self._append_line(self.event_lines, f"{compact_ts(event['ts'])}  {summary}")
                self._append_line(self.alarm_lines, f"{compact_ts(event['ts'])}  CLEAR")
                self._write_event(event)
                produced.append(event)
            self._last_alarm_key = current_alarm_key

        popup = view.get("popup") or {}
        current_popup_key = popup_key(popup)
        if popup and current_popup_key != self._last_popup_key:
            title = text_or_dash(popup.get("title"))
            text = text_or_dash(popup.get("text"))
            summary = f"POPUP {title} | {text}"
            event = self._make_event("popup", summary, {"popup": popup})
            self._append_line(self.event_lines, f"{compact_ts(event['ts'])}  {summary}")
            self._write_event(event)
            produced.append(event)
            self._last_popup_key = current_popup_key
        elif not popup:
            self._last_popup_key = ""

        return produced

    def event_log_text(self) -> str:
        return "\n".join(self.event_lines) if self.event_lines else ""

    def alarm_history_text(self) -> str:
        return "\n".join(self.alarm_lines) if self.alarm_lines else ""


class AlarmMonitorWindow:
    def __init__(
        self,
        root: tk.Tk,
        host: str,
        interface_name: str,
        port: int | None,
        *,
        stale_seconds: float,
        history_limit: int,
        log_file: str,
        include_raw: bool,
        beep: bool,
        error_db_path: str,
    ) -> None:
        self.root = root
        self.root.title("UR Alarm Monitor")
        self.root.geometry("1120x930")
        self.api: ClientInterfaceAPI | None = None
        self.stale_seconds = stale_seconds
        self.include_raw = include_raw
        self.beep = beep
        self.error_db_path = error_db_path
        self.recorder = EventRecorder(history_limit=history_limit, log_file=log_file)
        self.interface_label_to_name = {interface_label(name): name for name in SUPPORTED_INTERFACES}
        self.interface_name_to_label = {name: interface_label(name) for name in SUPPORTED_INTERFACES}
        self.host_var = tk.StringVar(value=host)
        self.interface_var = tk.StringVar(value=self.interface_name_to_label.get(interface_name, interface_label(DEFAULT_INTERFACE)))
        self.port_var = tk.StringVar(value="" if port is None else str(port))
        self.status_var = tk.StringVar(value="stopped")
        self.connected_var = tk.StringVar(value="NO")
        self.packet_var = tk.StringVar(value="0")
        self.robot_mode_var = tk.StringVar(value="-")
        self.safety_mode_var = tk.StringVar(value="-")
        self.protective_var = tk.StringVar(value="NO")
        self.emergency_var = tk.StringVar(value="NO")
        self.active_alarm_var = tk.StringVar(value="-")
        self.connection_error_var = tk.StringVar(value="-")
        self.stream_var = tk.StringVar(value="-")
        self.data_age_var = tk.StringVar(value="-")
        self.last_packet_var = tk.StringVar(value="-")
        self.latest_code_var = tk.StringVar(value="-")
        self.log_file_var = tk.StringVar(value=log_file or "-")
        self.lookup_var = tk.StringVar(value="")
        self._alarm_text_cache = ""
        self._popup_text_cache = ""
        self._lookup_text_cache = ""
        self._event_log_cache = ""
        self._alarm_history_cache = ""
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=10)
        outer.pack(fill="both", expand=True)

        config = ttk.LabelFrame(outer, text="Connection", padding=10)
        config.pack(fill="x")
        config.columnconfigure(1, weight=1)
        config.columnconfigure(3, weight=1)

        ttk.Label(config, text="Host").grid(row=0, column=0, sticky="w")
        ttk.Entry(config, textvariable=self.host_var, width=24).grid(row=0, column=1, sticky="ew", padx=(6, 12))

        ttk.Label(config, text="Interface").grid(row=0, column=2, sticky="w")
        interface_values = [self.interface_name_to_label[name] for name in SUPPORTED_INTERFACES]
        ttk.Combobox(config, textvariable=self.interface_var, values=interface_values, state="readonly", width=42).grid(row=0, column=3, sticky="ew", padx=(6, 12))

        ttk.Label(config, text="Port (optional)").grid(row=0, column=4, sticky="w")
        ttk.Entry(config, textvariable=self.port_var, width=10).grid(row=0, column=5, sticky="w", padx=(6, 12))

        ttk.Button(config, text="Start", command=self.start).grid(row=0, column=6, padx=4)
        ttk.Button(config, text="Stop", command=self.stop).grid(row=0, column=7, padx=4)
        ttk.Button(config, text="Clear Log", command=self.clear_log).grid(row=0, column=8, padx=4)

        ttk.Label(config, text="Log file").grid(row=1, column=0, sticky="nw", pady=(8, 0))
        ttk.Label(config, textvariable=self.log_file_var, justify="left", wraplength=920).grid(row=1, column=1, columnspan=8, sticky="nw", pady=(8, 0))

        status = ttk.LabelFrame(outer, text="Current State", padding=10)
        status.pack(fill="x", pady=(10, 0))
        status.columnconfigure(1, weight=1)
        status.columnconfigure(3, weight=1)

        rows = [
            ("Status", self.status_var, 0, 0),
            ("Connected", self.connected_var, 0, 2),
            ("Packets", self.packet_var, 1, 0),
            ("Robot mode", self.robot_mode_var, 1, 2),
            ("Safety mode", self.safety_mode_var, 2, 0),
            ("Protective stop", self.protective_var, 2, 2),
            ("Emergency stop", self.emergency_var, 3, 0),
            ("Alarm state", self.active_alarm_var, 3, 2),
            ("Stream", self.stream_var, 4, 0),
            ("Data age", self.data_age_var, 4, 2),
            ("Last packet", self.last_packet_var, 5, 0),
            ("Latest code", self.latest_code_var, 5, 2),
            ("Connection error", self.connection_error_var, 6, 0),
        ]
        for label, variable, row, column in rows:
            ttk.Label(status, text=label).grid(row=row, column=column, sticky="nw", pady=2)
            ttk.Label(status, textvariable=variable, justify="left", wraplength=420).grid(row=row, column=column + 1, sticky="nw", padx=(6, 16), pady=2)

        lookup_frame = ttk.LabelFrame(outer, text="Error DB Lookup", padding=10)
        lookup_frame.pack(fill="x", pady=(10, 0))
        lookup_frame.columnconfigure(1, weight=1)

        ttk.Label(lookup_frame, text="Code / query").grid(row=0, column=0, sticky="w")
        ttk.Entry(lookup_frame, textvariable=self.lookup_var).grid(row=0, column=1, sticky="ew", padx=(6, 12))
        ttk.Button(lookup_frame, text="Lookup", command=self.lookup_code).grid(row=0, column=2, padx=4)
        ttk.Button(lookup_frame, text="Search", command=self.search_text).grid(row=0, column=3, padx=4)
        ttk.Button(lookup_frame, text="Use latest code", command=self.use_latest_code).grid(row=0, column=4, padx=4)

        self.lookup_text = tk.Text(lookup_frame, wrap="word", height=8)
        self.lookup_text.grid(row=1, column=0, columnspan=5, sticky="nsew", pady=(8, 0))
        lookup_frame.rowconfigure(1, weight=1)

        upper = ttk.Frame(outer)
        upper.pack(fill="both", expand=True, pady=(10, 0))
        upper.columnconfigure(0, weight=1)
        upper.columnconfigure(1, weight=1)
        upper.rowconfigure(0, weight=1)

        alarm_frame = ttk.LabelFrame(upper, text="Latest Alarm", padding=6)
        alarm_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        self.alarm_text = tk.Text(alarm_frame, wrap="word", height=18)
        self.alarm_text.pack(fill="both", expand=True)

        popup_frame = ttk.LabelFrame(upper, text="Latest Popup", padding=6)
        popup_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        self.popup_text = tk.Text(popup_frame, wrap="word", height=18)
        self.popup_text.pack(fill="both", expand=True)

        history_frame = ttk.LabelFrame(outer, text="Recent Alarm History", padding=6)
        history_frame.pack(fill="both", expand=False, pady=(10, 0))
        self.alarm_history_text = tk.Text(history_frame, wrap="word", height=8)
        self.alarm_history_text.pack(fill="both", expand=True)

        log_frame = ttk.LabelFrame(outer, text="Event Log", padding=6)
        log_frame.pack(fill="both", expand=True, pady=(10, 0))
        self.log_text = tk.Text(log_frame, wrap="word")
        self.log_text.pack(fill="both", expand=True)

        self._set_text(self.alarm_text, "No detected alarm message.")
        self._set_text(self.popup_text, "No popup message.")
        self._set_text(self.lookup_text, "No lookup result.")
        self._set_text(self.alarm_history_text, "")
        self._set_text(self.log_text, "")

    def _set_text(self, widget: tk.Text, value: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")

    def _maybe_set_text(self, widget: tk.Text, value: str, cache_name: str) -> None:
        cached = getattr(self, cache_name)
        if value == cached:
            return
        setattr(self, cache_name, value)
        self._set_text(widget, value)

    def clear_log(self) -> None:
        self.recorder.reset()
        self._event_log_cache = ""
        self._alarm_history_cache = ""
        self._set_text(self.log_text, "")
        self._set_text(self.alarm_history_text, "")

    def start(self) -> None:
        try:
            self.stop()
            host = self.host_var.get().strip() or DEFAULT_HOST
            label = self.interface_var.get().strip()
            interface_name = self.interface_label_to_name.get(label, DEFAULT_INTERFACE)
            port_text = self.port_var.get().strip()
            port = int(port_text) if port_text else None
            self.api = build_api(host, interface_name, port, error_db_path=self.error_db_path)
            self.api.start()
            self._append_manual_event(f"START host={host} interface={interface_name} port={port or '-'}")
        except Exception as exc:
            if messagebox is not None:
                messagebox.showerror("Start Failed", str(exc))
            else:
                print(f"Start Failed: {exc}", file=sys.stderr)

    def stop(self) -> None:
        if self.api is None:
            return
        try:
            self.api.close()
        finally:
            self.api = None
            self.status_var.set("stopped")
            self.connected_var.set("NO")
            self.packet_var.set("0")
            self.connection_error_var.set("-")
            self.stream_var.set("-")
            self.data_age_var.set("-")
            self.last_packet_var.set("-")
            self.latest_code_var.set("-")
            self._append_manual_event("STOP")

    def _append_manual_event(self, summary: str) -> None:
        event = {
            "ts": now_iso(),
            "kind": "manual",
            "summary": summary,
            "payload": {},
        }
        self.recorder.event_lines.append(f"{compact_ts(event['ts'])}  {summary}")
        self.recorder._write_event(event)
        self._event_log_cache = ""

    def _poll(self) -> None:
        try:
            if self.api is not None:
                view = current_view(self.api, include_raw=self.include_raw, stale_seconds=self.stale_seconds)
                produced = self.recorder.process(view)
                self._render(view)
                if self.beep and any(event.get("kind") == "alarm" for event in produced):
                    try:
                        self.root.bell()
                    except Exception:
                        pass
        except Exception as exc:
            self.connection_error_var.set(text_or_dash(exc))
        finally:
            self.root.after(POLL_MS, self._poll)

    def _render(self, view: dict[str, Any]) -> None:
        self.status_var.set(text_or_dash(view.get("status")))
        self.connected_var.set(bool_text(view.get("connected")))
        self.packet_var.set(str(view.get("packet_count") or 0))
        self.robot_mode_var.set(text_or_dash(view.get("robot_mode")))
        self.safety_mode_var.set(text_or_dash(view.get("safety_mode")))
        self.protective_var.set(bool_text(view.get("protective_stop")))
        self.emergency_var.set(bool_text(view.get("emergency_stop")))
        self.active_alarm_var.set(active_alarm_text(view.get("safety_mode"), view.get("protective_stop"), view.get("emergency_stop")))
        self.connection_error_var.set(text_or_dash(view.get("last_error")))
        self.stream_var.set(text_or_dash(view.get("stream_state")))
        self.data_age_var.set(text_or_dash(view.get("data_age")))
        self.last_packet_var.set(compact_ts(view.get("last_packet_at")))
        self.latest_code_var.set(text_or_dash(view.get("latest_code")))
        self._maybe_set_text(self.alarm_text, format_alarm_text(view.get("alarm") or {}), "_alarm_text_cache")
        self._maybe_set_text(self.popup_text, format_popup_text(view.get("popup") or {}), "_popup_text_cache")
        self._maybe_set_text(self.alarm_history_text, self.recorder.alarm_history_text(), "_alarm_history_cache")
        self._maybe_set_text(self.log_text, self.recorder.event_log_text(), "_event_log_cache")

    def _temporary_db_api(self) -> ClientInterfaceAPI:
        return build_api("0.0.0.0", DEFAULT_INTERFACE, None, error_db_path=self.error_db_path)

    def use_latest_code(self) -> None:
        code = self.latest_code_var.get().strip()
        if code and code != "-":
            self.lookup_var.set(code)
            self.lookup_code()

    def lookup_code(self) -> None:
        query = self.lookup_var.get().strip()
        if not query:
            self._maybe_set_text(self.lookup_text, "Enter an error code.", "_lookup_text_cache")
            return
        api = self.api
        owns_api = False
        if api is None:
            api = self._temporary_db_api()
            owns_api = True
        try:
            result = api.lookup_error(query)
            self._maybe_set_text(self.lookup_text, format_lookup_text(result), "_lookup_text_cache")
        except Exception as exc:
            self._maybe_set_text(self.lookup_text, f"Lookup failed\n\n{text_or_dash(exc)}", "_lookup_text_cache")
        finally:
            if owns_api:
                api.close()

    def search_text(self) -> None:
        query = self.lookup_var.get().strip()
        if not query:
            self._maybe_set_text(self.lookup_text, "Enter a search term.", "_lookup_text_cache")
            return
        api = self.api
        owns_api = False
        if api is None:
            api = self._temporary_db_api()
            owns_api = True
        try:
            results = api.client.search_errors(query, limit=10)
            self._maybe_set_text(self.lookup_text, format_search_results(results), "_lookup_text_cache")
        except Exception as exc:
            self._maybe_set_text(self.lookup_text, f"Search failed\n\n{text_or_dash(exc)}", "_lookup_text_cache")
        finally:
            if owns_api:
                api.close()

    def _on_close(self) -> None:
        self.stop()
        self.root.destroy()


class ConsoleMonitor:
    def __init__(
        self,
        host: str,
        interface_name: str,
        port: int | None,
        *,
        interval: float,
        stale_seconds: float,
        history_limit: int,
        log_file: str,
        include_raw: bool,
        beep: bool,
        error_db_path: str,
    ) -> None:
        self.api = build_api(host, interface_name, port, error_db_path=error_db_path)
        self.interval = max(0.1, interval)
        self.stale_seconds = stale_seconds
        self.include_raw = include_raw
        self.beep = beep
        self.recorder = EventRecorder(history_limit=history_limit, log_file=log_file)
        self.host = host
        self.interface_name = interface_name
        self.port = port

    def run(self) -> int:
        try:
            self.api.start()
            start_summary = f"START host={self.host} interface={self.interface_name} port={self.port or '-'}"
            print(start_summary)
            while True:
                view = current_view(self.api, include_raw=self.include_raw, stale_seconds=self.stale_seconds)
                produced = self.recorder.process(view)
                for event in produced:
                    print(f"{compact_ts(event['ts'])}  {event['summary']}")
                    if event.get("kind") == "alarm":
                        print("\nALARM\n" + format_alarm_text(view.get("alarm") or {}) + "\n")
                        if self.beep:
                            print("\a", end="", flush=True)
                    elif event.get("kind") == "popup":
                        print("\nPOPUP\n" + format_popup_text(view.get("popup") or {}) + "\n")
                time.sleep(self.interval)
        except KeyboardInterrupt:
            return 0
        finally:
            self.api.close()
            stop_event = {"ts": now_iso(), "kind": "manual", "summary": "STOP", "payload": {}}
            self.recorder._write_event(stop_event)
            print("STOP")


def cli_lookup(code: str, error_db_path: str) -> int:
    api = build_api("0.0.0.0", DEFAULT_INTERFACE, None, error_db_path=error_db_path)
    try:
        result = api.lookup_error(code)
        print(format_lookup_text(result))
        return 0
    finally:
        api.close()


def cli_search(query: str, limit: int, error_db_path: str) -> int:
    api = build_api("0.0.0.0", DEFAULT_INTERFACE, None, error_db_path=error_db_path)
    try:
        results = api.client.search_errors(query, limit=max(1, int(limit)))
        print(format_search_results(results))
        return 0
    finally:
        api.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="UR robot alarm-only monitor")
    parser.add_argument("--host", default=DEFAULT_HOST, help="robot IP address")
    parser.add_argument("--interface", choices=SUPPORTED_INTERFACES, default=DEFAULT_INTERFACE, help="UR Client Interface port family")
    parser.add_argument("--port", type=int, default=None, help="manual port override")
    parser.add_argument("--console", action="store_true", help="run in console mode")
    parser.add_argument("--interval", type=float, default=0.5, help="console poll interval in seconds")
    parser.add_argument("--stale-seconds", type=float, default=DEFAULT_STALE_SECONDS, help="mark stream stale when packet age exceeds this value")
    parser.add_argument("--history-limit", type=int, default=DEFAULT_HISTORY_LIMIT, help="event/alarm history length")
    parser.add_argument("--log-file", default=DEFAULT_LOG_FILE, help="optional NDJSON event log file")
    parser.add_argument("--include-raw", action="store_true", help="allow raw-packet error fallback when message alarm is missing")
    parser.add_argument("--beep", action="store_true", help="beep on new alarm")
    parser.add_argument("--error-db", default="ur_error_codes.sqlite3", help="error code sqlite path")
    parser.add_argument("--lookup", default="", help="lookup one error code from sqlite DB and exit")
    parser.add_argument("--search", default="", help="search error DB text and exit")
    parser.add_argument("--search-limit", type=int, default=10, help="search result limit")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.lookup:
        return cli_lookup(args.lookup, error_db_path=args.error_db)
    if args.search:
        return cli_search(args.search, limit=args.search_limit, error_db_path=args.error_db)
    if args.console or tk is None or ttk is None:
        monitor = ConsoleMonitor(
            args.host,
            args.interface,
            args.port,
            interval=args.interval,
            stale_seconds=args.stale_seconds,
            history_limit=args.history_limit,
            log_file=args.log_file,
            include_raw=args.include_raw,
            beep=args.beep,
            error_db_path=args.error_db,
        )
        return monitor.run()
    root = tk.Tk()
    AlarmMonitorWindow(
        root,
        args.host,
        args.interface,
        args.port,
        stale_seconds=args.stale_seconds,
        history_limit=args.history_limit,
        log_file=args.log_file,
        include_raw=args.include_raw,
        beep=args.beep,
        error_db_path=args.error_db,
    )
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
