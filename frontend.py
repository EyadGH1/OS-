import importlib.util
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox

from simulator.scheduling_part1.request    import Request
from simulator.scheduling_part1.FCFS       import fcfs
from simulator.scheduling_part1.SJF        import sjf
from simulator.scheduling_part1.SRTF       import srtf
from simulator.scheduling_part1.Priority   import priority_schedule
from simulator.scheduling_part1.RoundRobin import round_robin
from simulator.deadlock.Banker       import (
    SAFE_EXAMPLE,
    UNSAFE_EXAMPLE,
    request_resources,
    safety_algorithm,
)
from simulator.memory.Memory         import (
    BLOCK_SIZE,
    DEPT_COLORS,
    FIXED_EXAMPLE,
    STRATEGIES,
    VARIABLE_EXAMPLE,
    VARIABLE_EXAMPLE_2,
    PatientFile,
    best_strategy,
    fixed_partitions,
    not_served,
    variable_partitions,
)
from simulator.sync.Sync             import DEFAULT_SETTINGS, run_without_sync, run_with_sync

EXTRA_DEVICES = ["X-Ray", "MRI", "CT Scanner", "Ultrasound", "PET Scan"]
EXTRA_DEPTS   = ["Emergency", "Laboratory", "Radiology", "Pharmacy", "ICU", "Surgery"]

# only the 4 hospital departments (Emergency has highest priority = 1)
DEPARTMENTS = ["Emergency", "Laboratory", "Radiology", "Pharmacy"]
DEPT_PRIORITY = {
    "Emergency": 1,
    "Laboratory": 2,
    "Radiology": 3,
    "Pharmacy": 4,
}
ALGORITHMS = ["FCFS", "SJF", "SRTF", "Priority (Preemptive)", "Round Robin"]

# color palette
BG        = "#f4f6f9"
SIDEBAR   = "#1e2a3a"
WHITE     = "#ffffff"
ACCENT    = "#2563eb"
TEXT      = "#1f2937"
SUBTEXT   = "#6b7280"
BORDER    = "#e5e7eb"
ROW_ALT   = "#f9fafb"

PROJECT_ROOT = Path(__file__).resolve().parent


class SchedulerApp(tk.Tk):
    def __init__(self, initial_requests=None):
        super().__init__()
        self.title("Hospital Server OS Simulator")
        self.geometry("1150x700")
        self.configure(bg=BG)
        self.resizable(True, True)

        self.requests = list(initial_requests) if initial_requests else []
        self._counter = len(self.requests) + 1

        self._setup_styles()
        self._build_layout()
        self._refresh_table()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("Treeview",
                        background=WHITE,
                        foreground=TEXT,
                        fieldbackground=WHITE,
                        rowheight=28,
                        font=("Segoe UI", 9),
                        borderwidth=0)
        style.configure("Treeview.Heading",
                        background=BG,
                        foreground=SUBTEXT,
                        font=("Segoe UI", 9, "bold"),
                        relief="flat")
        style.map("Treeview",
                  background=[("selected", ACCENT)],
                  foreground=[("selected", WHITE)])
        style.configure("TCombobox", fieldbackground=WHITE, background=WHITE)

    def _build_layout(self):
        # left sidebar
        sidebar = tk.Frame(self, bg=SIDEBAR, width=220)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(sidebar, text="Hospital Server",
                 bg=SIDEBAR, fg=WHITE,
                 font=("Segoe UI", 14, "bold")).pack(fill="x", pady=(20, 2))

        tk.Label(sidebar, text="OS Simulator",
                 bg=SIDEBAR, fg="#94a3b8",
                 font=("Segoe UI", 10)).pack(fill="x")

        tk.Frame(sidebar, bg="#2d3f52", height=1).pack(fill="x", padx=16, pady=20)

        # nav buttons
        self._nav_buttons = {}
        nav_items = [
            ("Requests", "requests"),
            ("Run Algorithm", "run"),
            ("Deadlock (Banker)", "deadlock"),
            ("Memory (Fit)", "memory"),
            ("Synchronization", "sync"),
            ("Testing", "testing"),
        ]
        for label, key in nav_items:
            btn = tk.Button(sidebar, text=label,
                            bg=SIDEBAR, fg="#cbd5e1",
                            font=("Segoe UI", 10),
                            relief="flat", anchor="w",
                            padx=20, pady=10, cursor="hand2",
                            activebackground="#2d3f52",
                            activeforeground=WHITE,
                            command=lambda k=key: self._show_page(k))
            btn.pack(fill="x")
            self._nav_buttons[key] = btn

        # main content area
        self._content = tk.Frame(self, bg=BG)
        self._content.pack(side="left", fill="both", expand=True)

        # build pages
        self._pages = {}
        self._build_page_requests()
        self._build_page_run()
        self._build_page_deadlock()
        self._build_page_memory()
        self._build_page_sync()
        self._build_page_testing()
        self._show_page("requests")

    def _show_page(self, name):
        for page in self._pages.values():
            page.pack_forget()
        for key, btn in self._nav_buttons.items():
            if key == name:
                btn.configure(bg="#2d3f52", fg=WHITE)
            else:
                btn.configure(bg=SIDEBAR, fg="#cbd5e1")
        self._pages[name].pack(fill="both", expand=True)

    def _page_header(self, parent, title, subtitle=""):
        hdr = tk.Frame(parent, bg=BG)
        hdr.pack(fill="x", padx=30, pady=(24, 10))
        tk.Label(hdr, text=title, bg=BG, fg=TEXT,
                 font=("Segoe UI", 16, "bold")).pack(anchor="w")
        if subtitle:
            tk.Label(hdr, text=subtitle, bg=BG, fg=SUBTEXT,
                     font=("Segoe UI", 9)).pack(anchor="w")
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", padx=30, pady=(0, 16))

    def _card(self, parent, **pack_kwargs):
        card = tk.Frame(parent, bg=WHITE, relief="flat",
                        highlightbackground=BORDER, highlightthickness=1)
        card.pack(**pack_kwargs)
        return card

    def _field_label(self, parent, text):
        tk.Label(parent, text=text, bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 8)).pack(anchor="w")

    def _entry(self, parent, var, width=14):
        e = tk.Entry(parent, textvariable=var, width=width,
                     bg="#f9fafb", fg=TEXT, relief="flat",
                     font=("Segoe UI", 10),
                     highlightbackground=BORDER,
                     highlightthickness=1,
                     insertbackground=TEXT)
        e.pack(anchor="w", pady=(0, 10))
        return e

    def _button(self, parent, text, cmd, color=ACCENT):
        return tk.Button(parent, text=text, command=cmd,
                         bg=color, fg=WHITE,
                         font=("Segoe UI", 9, "bold"),
                         relief="flat", padx=14, pady=7,
                         cursor="hand2",
                         activebackground="#1d4ed8",
                         activeforeground=WHITE)

    # -------------------------------------------------------------------------
    # PAGE: Requests
    # -------------------------------------------------------------------------
    def _build_page_requests(self):
        page = tk.Frame(self._content, bg=BG)
        self._pages["requests"] = page

        self._page_header(page, "Hospital Requests",
                          "Manage requests from Emergency, Laboratory, Radiology, and Pharmacy")

        # form card
        form_card = self._card(page, fill="x", padx=30, pady=(0, 16))
        inner = tk.Frame(form_card, bg=WHITE, padx=20, pady=16)
        inner.pack(fill="x")

        tk.Label(inner, text="New Request", bg=WHITE, fg=TEXT,
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0, 12))

        row = tk.Frame(inner, bg=WHITE)
        row.pack(fill="x")

        # fields
        self.name_var     = tk.StringVar(value=f"P{self._counter}")
        self.arrival_var  = tk.StringVar()
        self.burst_var    = tk.StringVar()
        self.dept_var     = tk.StringVar(value="Emergency")
        self.priority_var = tk.StringVar(value="1")

        for label, var, w in [
            ("Process Name", self.name_var, 12),
            ("Arrival Time", self.arrival_var, 12),
            ("Burst Time",   self.burst_var, 12),
        ]:
            col = tk.Frame(row, bg=WHITE)
            col.pack(side="left", padx=(0, 20))
            self._field_label(col, label)
            self._entry(col, var, w)

        # department dropdown (Emergency, Laboratory, Radiology, Pharmacy)
        col = tk.Frame(row, bg=WHITE)
        col.pack(side="left", padx=(0, 20))
        self._field_label(col, "Department")
        dept_cb = ttk.Combobox(col, textvariable=self.dept_var,
                               values=DEPARTMENTS, state="readonly",
                               width=14, font=("Segoe UI", 10))
        dept_cb.pack(anchor="w", pady=(0, 10))
        dept_cb.bind("<<ComboboxSelected>>", self._on_dept_change)

        # priority field (auto-set based on department, but can be customized)
        col_pri = tk.Frame(row, bg=WHITE)
        col_pri.pack(side="left", padx=(0, 20))
        self._field_label(col_pri, "Priority (1=High)")
        self._entry(col_pri, self.priority_var, 8)

        # buttons
        btn_row = tk.Frame(inner, bg=WHITE)
        btn_row.pack(anchor="w", pady=(4, 0))
        self._button(btn_row, "Add Request",     self._add_request).pack(side="left", padx=(0, 8))
        self._button(btn_row, "Remove Selected", self._del_request, "#ef4444").pack(side="left", padx=(0, 8))
        self._button(btn_row, "Clear All",       self._clear_all, "#6b7280").pack(side="left")

        # table card
        tbl_card = self._card(page, fill="both", expand=True, padx=30, pady=(0, 24))
        tbl_inner = tk.Frame(tbl_card, bg=WHITE, padx=4, pady=4)
        tbl_inner.pack(fill="both", expand=True)

        cols = ("Name", "Department", "Arrival", "Burst", "Priority")
        self.req_tree = ttk.Treeview(tbl_inner, columns=cols,
                                     show="headings", height=14)
        widths = [100, 160, 100, 100, 100]
        for c, w in zip(cols, widths):
            self.req_tree.heading(c, text=c)
            self.req_tree.column(c, width=w, anchor="center")

        sb = ttk.Scrollbar(tbl_inner, orient="vertical",
                           command=self.req_tree.yview)
        self.req_tree.configure(yscrollcommand=sb.set)
        self.req_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

    def _on_dept_change(self, _=None):
        self.priority_var.set(str(DEPT_PRIORITY.get(self.dept_var.get(), 1)))

    def _add_request(self):
        name = self.name_var.get().strip() or f"P{self._counter}"
        try:
            arrival = int(self.arrival_var.get())
            burst = int(self.burst_var.get())
            priority = int(self.priority_var.get())
        except ValueError:
            messagebox.showerror("Input Error", "Arrival, burst, and priority must be valid numbers.")
            return

        if burst <= 0:
            messagebox.showerror("Input Error", "Burst time must be greater than 0.")
            return
        if arrival < 0:
            messagebox.showerror("Input Error", "Arrival time cannot be negative.")
            return

        dept = self.dept_var.get()
        req = Request(name, arrival, burst, priority, dept)
        self.requests.append(req)
        self._counter += 1
        self.req_tree.insert("", "end",
                             values=(req.name, req.department,
                                     req.Arrival_Time, req.burst_time,
                                     req.priority))
        self.name_var.set(f"P{self._counter}")
        self.arrival_var.set("")
        self.burst_var.set("")

    def _del_request(self):
        for item in self.req_tree.selection():
            idx = self.req_tree.index(item)
            self.req_tree.delete(item)
            if idx < len(self.requests):
                del self.requests[idx]

    def _clear_all(self):
        self.requests.clear()
        self._counter = 1
        for item in self.req_tree.get_children():
            self.req_tree.delete(item)
        self.name_var.set("P1")

    def _refresh_table(self):
        for item in self.req_tree.get_children():
            self.req_tree.delete(item)
        for r in self.requests:
            self.req_tree.insert("", "end",
                                 values=(r.name, r.department,
                                         r.Arrival_Time, r.burst_time,
                                         r.priority))

    # -------------------------------------------------------------------------
    # PAGE: Run Algorithm
    # -------------------------------------------------------------------------
    def _build_page_run(self):
        page = tk.Frame(self._content, bg=BG)
        self._pages["run"] = page

        self._page_header(page, "Run Algorithm",
                          "Select a scheduling algorithm and view process completion details")

        # controls card
        ctrl_card = self._card(page, fill="x", padx=30, pady=(0, 16))
        ctrl_inner = tk.Frame(ctrl_card, bg=WHITE, padx=20, pady=16)
        ctrl_inner.pack(fill="x")

        row = tk.Frame(ctrl_inner, bg=WHITE)
        row.pack(fill="x")

        # algorithm picker
        col1 = tk.Frame(row, bg=WHITE)
        col1.pack(side="left", padx=(0, 24))
        self._field_label(col1, "Algorithm")
        self.algo_var = tk.StringVar(value=ALGORITHMS[0])
        ttk.Combobox(col1, textvariable=self.algo_var,
                     values=ALGORITHMS, state="readonly",
                     width=22, font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 10))

        # quantum
        col2 = tk.Frame(row, bg=WHITE)
        col2.pack(side="left", padx=(0, 24))
        self._field_label(col2, "Time Quantum (RR)")
        self.quantum_var = tk.StringVar(value="2")
        self._entry(col2, self.quantum_var, 6)

        # run button aligned with fields
        col3 = tk.Frame(row, bg=WHITE)
        col3.pack(side="left", anchor="s", pady=(14, 0))
        self._button(col3, "Run", self._run_algorithm).pack()

        # results table
        tbl_card = self._card(page, fill="both", expand=True, padx=30, pady=(0, 24))
        tbl_inner = tk.Frame(tbl_card, bg=WHITE, padx=4, pady=4)
        tbl_inner.pack(fill="both", expand=True)

        cols = ("Name", "Department", "AT", "BT", "Priority",
                "CT", "TAT", "WT", "RT")
        self.res_tree = ttk.Treeview(tbl_inner, columns=cols,
                                     show="headings", height=14)
        widths = [80, 130, 60, 60, 70, 60, 60, 60, 60]
        for c, w in zip(cols, widths):
            self.res_tree.heading(c, text=c)
            self.res_tree.column(c, width=w, anchor="center")

        sb2 = ttk.Scrollbar(tbl_inner, orient="vertical",
                            command=self.res_tree.yview)
        self.res_tree.configure(yscrollcommand=sb2.set)
        self.res_tree.pack(side="left", fill="both", expand=True)
        sb2.pack(side="right", fill="y")

    def _run_algorithm(self):
        if not self.requests:
            messagebox.showwarning("No Requests", "Add at least one request first.")
            return

        try:
            quantum = int(self.quantum_var.get())
        except ValueError:
            messagebox.showerror("Error", "Time quantum must be a number.")
            return

        if quantum <= 0:
            messagebox.showerror("Error", "Time quantum must be greater than 0.")
            return

        algo = self.algo_var.get()
        if algo == "FCFS":
            procs = fcfs(self.requests)
        elif algo == "SJF":
            procs = sjf(self.requests)
        elif algo == "SRTF":
            procs = srtf(self.requests)
        elif "Priority" in algo:
            procs = priority_schedule(self.requests)
        else:
            procs = round_robin(self.requests, quantum)

        for item in self.res_tree.get_children():
            self.res_tree.delete(item)
        for p in procs:
            self.res_tree.insert("", "end", values=(
                p.name, p.department,
                p.Arrival_Time, p.burst_time, p.priority,
                p.completion_time, p.turnaround_time,
                p.waiting_time, p.response_time,
            ))

    # -------------------------------------------------------------------------
    # PAGE: Deadlock (Banker's Algorithm)
    # -------------------------------------------------------------------------
    def _build_page_deadlock(self):
        page = tk.Frame(self._content, bg=BG)
        self._pages["deadlock"] = page

        self._page_header(
            page,
            "Deadlock Prevention (Banker's Algorithm)",
            "Manage shared Radiology devices across departments, find a safe sequence, and test resource requests",
        )

        # state matrix card
        mat_card = self._card(page, fill="x", padx=30, pady=(0, 12))
        mat_inner = tk.Frame(mat_card, bg=WHITE, padx=20, pady=14)
        mat_inner.pack(fill="x")

        # top controls: grid dimensions + safe/unsafe presets
        top_row = tk.Frame(mat_inner, bg=WHITE)
        top_row.pack(fill="x", pady=(0, 10))

        self._dept_count_var = tk.StringVar(value="4")
        self._dev_count_var  = tk.StringVar(value="3")

        tk.Label(top_row, text="Departments:", bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, 6))
        tk.Entry(top_row, textvariable=self._dept_count_var, width=4,
                 bg="#f9fafb", fg=TEXT, relief="flat", font=("Segoe UI", 9),
                 highlightbackground=BORDER, highlightthickness=1,
                 justify="center").pack(side="left", padx=(0, 14))

        tk.Label(top_row, text="Radiology Devices:", bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, 6))
        tk.Entry(top_row, textvariable=self._dev_count_var, width=4,
                 bg="#f9fafb", fg=TEXT, relief="flat", font=("Segoe UI", 9),
                 highlightbackground=BORDER, highlightthickness=1,
                 justify="center").pack(side="left", padx=(0, 12))

        self._button(top_row, "Resize Grid", self._resize_banker_grid, "#6b7280").pack(side="left")

        preset_box = tk.Frame(top_row, bg=WHITE)
        preset_box.pack(side="right")
        self._button(preset_box, "Load Safe Example",
                     lambda: self._load_banker_preset(SAFE_EXAMPLE)).pack(side="left", padx=(0, 8))
        self._button(preset_box, "Load Unsafe Example",
                     lambda: self._load_banker_preset(UNSAFE_EXAMPLE), "#ef4444").pack(side="left")

        # available devices bar
        self._avail_frame = tk.Frame(mat_inner, bg=WHITE)
        self._avail_frame.pack(fill="x", pady=(0, 10))

        # department Allocation / Max / Need grid
        self._banker_grid_frame = tk.Frame(mat_inner, bg=WHITE)
        self._banker_grid_frame.pack(fill="x")

        # request & action card
        req_card = self._card(page, fill="x", padx=30, pady=(0, 12))
        req_inner = tk.Frame(req_card, bg=WHITE, padx=20, pady=12)
        req_inner.pack(fill="x")

        self._req_controls_row = tk.Frame(req_inner, bg=WHITE)
        self._req_controls_row.pack(fill="x")

        # result & trace card
        res_card = self._card(page, fill="both", expand=True, padx=30, pady=(0, 20))
        res_inner = tk.Frame(res_card, bg=WHITE, padx=16, pady=12)
        res_inner.pack(fill="both", expand=True)

        self.banker_status_lbl = tk.Label(
            res_inner,
            text="Configure Radiology devices and click 'Check Safe Sequence' or 'Request Resources'.",
            bg="#f3f4f6", fg=TEXT,
            font=("Segoe UI", 9, "bold"),
            anchor="w", padx=12, pady=8,
        )
        self.banker_status_lbl.pack(fill="x", pady=(0, 8))

        tbl_frame = tk.Frame(res_inner, bg=WHITE)
        tbl_frame.pack(fill="both", expand=True)

        cols = ("Step", "Department", "Need", "Work Before", "Allocation", "Work After")
        self.banker_tree = ttk.Treeview(tbl_frame, columns=cols,
                                        show="headings", height=7)
        widths = [55, 130, 150, 150, 150, 150]
        for c, w in zip(cols, widths):
            self.banker_tree.heading(c, text=c)
            self.banker_tree.column(c, width=w, anchor="center")

        sb3 = ttk.Scrollbar(tbl_frame, orient="vertical",
                            command=self.banker_tree.yview)
        self.banker_tree.configure(yscrollcommand=sb3.set)
        self.banker_tree.pack(side="left", fill="both", expand=True)
        sb3.pack(side="right", fill="y")

        # populate default safe example without running immediately
        self._load_banker_preset(SAFE_EXAMPLE, run_check=False)

    def _small_entry(self, parent, var, width=5):
        return tk.Entry(
            parent, textvariable=var, width=width,
            bg="#f9fafb", fg=TEXT, relief="flat",
            font=("Segoe UI", 9), justify="center",
            highlightbackground=BORDER, highlightthickness=1,
            insertbackground=TEXT,
        )

    def _rebuild_banker_grid(self, processes, devices, available, allocation, max_need):
        self._banker_devices = list(devices)
        self._avail_vars     = []
        self._dept_vars      = []
        self._alloc_vars     = []
        self._max_vars       = []
        self._need_labels    = []
        self._req_dev_vars   = []

        for w in self._avail_frame.winfo_children():
            w.destroy()
        for w in self._banker_grid_frame.winfo_children():
            w.destroy()
        for w in self._req_controls_row.winfo_children():
            w.destroy()

        # available devices inputs
        tk.Label(self._avail_frame, text="Available Devices:", bg=WHITE, fg=TEXT,
                 font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 12))
        for j, dev in enumerate(devices):
            tk.Label(self._avail_frame, text=f"{dev}:", bg=WHITE, fg=SUBTEXT,
                     font=("Segoe UI", 9)).pack(side="left", padx=(0, 4))
            var = tk.StringVar(value=str(available[j]))
            self._small_entry(self._avail_frame, var, 5).pack(side="left", padx=(0, 12))
            self._avail_vars.append(var)

        # matrix headers
        m = len(devices)
        tk.Label(self._banker_grid_frame, text="Department", bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 8, "bold")).grid(row=0, column=0, padx=(0, 10), pady=2, sticky="w")
        tk.Label(self._banker_grid_frame, text="Allocation", bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 8, "bold")).grid(row=0, column=1, columnspan=m, padx=8, pady=2)
        tk.Label(self._banker_grid_frame, text="Max", bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 8, "bold")).grid(row=0, column=1 + m, columnspan=m, padx=8, pady=2)
        tk.Label(self._banker_grid_frame, text="Need (Max - Alloc)", bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 8, "bold")).grid(row=0, column=1 + 2 * m, padx=(10, 0), pady=2)

        for j, dev in enumerate(devices):
            tk.Label(self._banker_grid_frame, text=dev, bg=WHITE, fg=SUBTEXT,
                     font=("Segoe UI", 8)).grid(row=1, column=1 + j, padx=3, pady=(0, 4))
            tk.Label(self._banker_grid_frame, text=dev, bg=WHITE, fg=SUBTEXT,
                     font=("Segoe UI", 8)).grid(row=1, column=1 + m + j, padx=3, pady=(0, 4))

        # matrix rows
        for i, proc in enumerate(processes):
            r = i + 2
            d_var = tk.StringVar(value=proc)
            d_ent = tk.Entry(
                self._banker_grid_frame, textvariable=d_var, width=13,
                bg="#f9fafb", fg=TEXT, relief="flat", font=("Segoe UI", 9),
                highlightbackground=BORDER, highlightthickness=1,
            )
            d_ent.grid(row=r, column=0, padx=(0, 10), pady=2, sticky="w")
            d_ent.bind("<KeyRelease>", lambda _e: self._sync_request_depts())
            self._dept_vars.append(d_var)

            row_alloc = []
            for j in range(m):
                v = tk.StringVar(value=str(allocation[i][j]))
                e = self._small_entry(self._banker_grid_frame, v, 5)
                e.grid(row=r, column=1 + j, padx=3, pady=2)
                e.bind("<KeyRelease>", lambda _e: self._update_need_preview())
                row_alloc.append(v)
            self._alloc_vars.append(row_alloc)

            row_max = []
            for j in range(m):
                v = tk.StringVar(value=str(max_need[i][j]))
                e = self._small_entry(self._banker_grid_frame, v, 5)
                e.grid(row=r, column=1 + m + j, padx=3, pady=2)
                e.bind("<KeyRelease>", lambda _e: self._update_need_preview())
                row_max.append(v)
            self._max_vars.append(row_max)

            need_lbl = tk.Label(self._banker_grid_frame, text="", bg=WHITE, fg=TEXT,
                                font=("Segoe UI", 9))
            need_lbl.grid(row=r, column=1 + 2 * m, padx=(12, 0), pady=2)
            self._need_labels.append(need_lbl)

        self._update_need_preview()

        # action & resource request bar
        self._button(self._req_controls_row, "Check Safe Sequence",
                     self._check_safe_state).pack(side="left", padx=(0, 20))

        tk.Frame(self._req_controls_row, bg=BORDER, width=1, height=28).pack(side="left", padx=(0, 20))

        tk.Label(self._req_controls_row, text="Dept:", bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, 6))
        self._req_dept_var = tk.StringVar(value=processes[0])
        self._req_dept_cb = ttk.Combobox(
            self._req_controls_row, textvariable=self._req_dept_var,
            values=processes, state="readonly", width=13, font=("Segoe UI", 9),
        )
        self._req_dept_cb.pack(side="left", padx=(0, 12))

        for dev in devices:
            tk.Label(self._req_controls_row, text=f"{dev}:", bg=WHITE, fg=SUBTEXT,
                     font=("Segoe UI", 9)).pack(side="left", padx=(0, 4))
            rv = tk.StringVar(value="0")
            self._small_entry(self._req_controls_row, rv, 4).pack(side="left", padx=(0, 10))
            self._req_dev_vars.append(rv)

        self._button(self._req_controls_row, "Request Resources",
                     self._check_resource_request, "#0f766e").pack(side="left", padx=(6, 0))

    def _sync_request_depts(self):
        names = [v.get().strip() or f"P{i}" for i, v in enumerate(self._dept_vars)]
        self._req_dept_cb.configure(values=names)
        if self._req_dept_var.get() not in names and names:
            self._req_dept_var.set(names[0])

    def _update_need_preview(self):
        for i in range(len(self._dept_vars)):
            try:
                alloc_row = [int(v.get()) for v in self._alloc_vars[i]]
                max_row   = [int(v.get()) for v in self._max_vars[i]]
                need_row  = [mx - al for mx, al in zip(max_row, alloc_row)]
                if any(x < 0 for x in alloc_row) or any(x < 0 for x in max_row) or any(x < 0 for x in need_row):
                    self._need_labels[i].configure(text="Invalid", fg="#b91c1c")
                else:
                    self._need_labels[i].configure(text=str(need_row), fg=TEXT)
            except ValueError:
                self._need_labels[i].configure(text="...", fg=SUBTEXT)

    def _read_banker_state(self):
        processes  = [v.get().strip() or f"P{i}" for i, v in enumerate(self._dept_vars)]
        available  = [int(v.get()) for v in self._avail_vars]
        allocation = [[int(v.get()) for v in row] for row in self._alloc_vars]
        max_need   = [[int(v.get()) for v in row] for row in self._max_vars]
        return processes, available, max_need, allocation

    def _load_banker_preset(self, preset, run_check=True):
        self._dept_count_var.set(str(len(preset["processes"])))
        self._dev_count_var.set(str(len(preset["devices"])))
        self._rebuild_banker_grid(
            preset["processes"],
            preset["devices"],
            preset["available"],
            preset["allocation"],
            preset["max_need"],
        )
        if run_check:
            self._check_safe_state()
        else:
            self._clear_banker_results(
                "Configure Radiology devices and click 'Check Safe Sequence' or 'Request Resources'."
            )

    def _resize_banker_grid(self):
        try:
            n = int(self._dept_count_var.get())
            m = int(self._dev_count_var.get())
        except ValueError:
            messagebox.showerror("Input Error", "Department and device counts must be numbers.")
            return

        if not (2 <= n <= 6) or not (1 <= m <= 5):
            messagebox.showerror("Input Error", "Use 2-6 departments and 1-5 Radiology devices.")
            return

        processes  = [EXTRA_DEPTS[i] if i < len(EXTRA_DEPTS) else f"Dept {i + 1}" for i in range(n)]
        devices    = [EXTRA_DEVICES[j] if j < len(EXTRA_DEVICES) else f"Device {j + 1}" for j in range(m)]
        available  = [1] * m
        allocation = [[0] * m for _ in range(n)]
        max_need   = [[1] * m for _ in range(n)]
        self._rebuild_banker_grid(processes, devices, available, allocation, max_need)
        self._clear_banker_results("Grid resized. Enter values and run Banker's Algorithm.")

    def _clear_banker_results(self, message):
        self.banker_status_lbl.configure(text=message, bg="#f3f4f6", fg=TEXT)
        for item in self.banker_tree.get_children():
            self.banker_tree.delete(item)

    def _populate_banker_trace(self, steps):
        for item in self.banker_tree.get_children():
            self.banker_tree.delete(item)
        for s in steps:
            self.banker_tree.insert("", "end", values=(
                s["step"],
                s["process"],
                str(s["need"]),
                str(s["work_before"]),
                str(s["allocation"]),
                str(s["work_after"]),
            ))

    def _check_safe_state(self):
        try:
            processes, available, max_need, allocation = self._read_banker_state()
            res = safety_algorithm(available, max_need, allocation, processes)
        except ValueError as exc:
            messagebox.showerror("Input Error", str(exc))
            return

        self._populate_banker_trace(res["steps"])
        if res["safe"]:
            seq = " -> ".join(res["safe_sequence"])
            self.banker_status_lbl.configure(
                text=f"SAFE STATE — Safe Sequence: {seq}",
                bg="#dcfce7", fg="#166534",
            )
        else:
            stuck = ", ".join(res["unfinished"])
            self.banker_status_lbl.configure(
                text=f"UNSAFE STATE — No safe sequence exists (Stuck: {stuck})",
                bg="#fee2e2", fg="#991b1b",
            )

    def _check_resource_request(self):
        try:
            processes, available, max_need, allocation = self._read_banker_state()
            req_vec  = [int(v.get()) for v in self._req_dev_vars]
            dept_idx = self._req_dept_cb.current()
            if dept_idx < 0:
                dept_idx = 0
            res = request_resources(available, max_need, allocation, dept_idx, req_vec, processes)
        except ValueError as exc:
            messagebox.showerror("Input Error", str(exc))
            return

        self._populate_banker_trace(res["steps"])
        if res["granted"]:
            seq = " -> ".join(res["safe_sequence"])
            self.banker_status_lbl.configure(
                text=f"{res['reason']}  |  Safe Sequence: {seq}",
                bg="#dcfce7", fg="#166534",
            )
            # update UI matrices with the granted state
            for j, val in enumerate(res["available"]):
                self._avail_vars[j].set(str(val))
            for i, row in enumerate(res["allocation"]):
                for j, val in enumerate(row):
                    self._alloc_vars[i][j].set(str(val))
            for rv in self._req_dev_vars:
                rv.set("0")
            self._update_need_preview()
        else:
            self.banker_status_lbl.configure(
                text=res["reason"],
                bg="#fee2e2", fg="#991b1b",
            )

    # -------------------------------------------------------------------------
    # PAGE: Real Memory (First / Best / Worst Fit)
    # -------------------------------------------------------------------------
    def _build_page_memory(self):
        page = tk.Frame(self._content, bg=BG)
        self._pages["memory"] = page

        self._page_header(
            page,
            "Real Memory (First / Best / Worst Fit)",
            "Load patient files into memory and compare internal and external fragmentation",
        )

        # settings + input card
        set_card = self._card(page, fill="x", padx=30, pady=(0, 10))
        set_inner = tk.Frame(set_card, bg=WHITE, padx=20, pady=12)
        set_inner.pack(fill="x")

        left = tk.Frame(set_inner, bg=WHITE)
        left.pack(side="left", fill="y", padx=(0, 24))

        self.mem_example_var = tk.StringVar(value="Fixed partitions")
        self.mem_model_var   = tk.StringVar(value="Fixed partitions")
        self.mem_parts_var   = tk.StringVar()
        self.mem_size_var    = tk.StringVar()
        self.mem_os_var      = tk.StringVar()
        self.mem_block_var   = tk.StringVar(value=str(BLOCK_SIZE))

        # row 1: model, example, buttons
        row1 = tk.Frame(left, bg=WHITE)
        row1.pack(anchor="w")
        col = tk.Frame(row1, bg=WHITE)
        col.pack(side="left", padx=(0, 12))
        self._field_label(col, "Memory Model")
        ttk.Combobox(col, textvariable=self.mem_model_var,
                     values=["Fixed partitions", "Variable partitions"],
                     state="readonly", width=17, font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 8))

        col = tk.Frame(row1, bg=WHITE)
        col.pack(side="left", padx=(0, 8))
        self._field_label(col, "Example")
        ttk.Combobox(col, textvariable=self.mem_example_var,
                     values=["Fixed partitions", "Variable test 1", "Variable test 2"],
                     state="readonly", width=15, font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 8))

        col = tk.Frame(row1, bg=WHITE)
        col.pack(side="left", anchor="s", pady=(0, 8))
        self._button(col, "Load", self._load_memory_example, "#6b7280").pack(side="left", padx=(0, 8))
        self._button(col, "Run All Three", self._run_memory).pack(side="left")

        # row 2: sizes
        row2 = tk.Frame(left, bg=WHITE)
        row2.pack(anchor="w")
        for label, var, w in [("Partitions KB (fixed)", self.mem_parts_var, 26),
                              ("Memory KB", self.mem_size_var, 7),
                              ("OS KB", self.mem_os_var, 6),
                              ("Block KB", self.mem_block_var, 6)]:
            col = tk.Frame(row2, bg=WHITE)
            col.pack(side="left", padx=(0, 12))
            self._field_label(col, label)
            self._entry(col, var, w)

        right = tk.Frame(set_inner, bg=WHITE)
        right.pack(side="left", fill="both", expand=True)
        self._field_label(right, "Files:  name dept size   /   free name")
        self.mem_text = tk.Text(right, height=6, width=24,
                                bg="#f9fafb", fg=TEXT, relief="flat",
                                font=("Consolas", 10),
                                highlightbackground=BORDER, highlightthickness=1,
                                insertbackground=TEXT)
        sb_mem = ttk.Scrollbar(right, orient="vertical", command=self.mem_text.yview)
        self.mem_text.configure(yscrollcommand=sb_mem.set)
        self.mem_text.pack(side="left", fill="both", expand=True)
        sb_mem.pack(side="right", fill="y")

        # memory maps card
        map_card = self._card(page, fill="x", padx=30, pady=(0, 10))
        self.mem_canvas = tk.Canvas(map_card, bg=WHITE, height=168, highlightthickness=0)
        self.mem_canvas.pack(fill="x", padx=10, pady=8)
        self.mem_canvas.bind("<Configure>", lambda _e: self._draw_memory_maps())

        # results card: comparison table + steps of one strategy
        res_card = self._card(page, fill="both", expand=True, padx=30, pady=(0, 20))
        res_inner = tk.Frame(res_card, bg=WHITE, padx=12, pady=10)
        res_inner.pack(fill="both", expand=True)

        self.mem_status_lbl = tk.Label(
            res_inner, text="Load an example or write your own files, then click 'Run All Three'.",
            bg="#f3f4f6", fg=TEXT, font=("Segoe UI", 9, "bold"),
            anchor="w", padx=12, pady=6,
        )
        self.mem_status_lbl.pack(fill="x", pady=(0, 8))

        bottom = tk.Frame(res_inner, bg=WHITE)
        bottom.pack(fill="both", expand=True)

        cols = ("Strategy", "Loaded", "Waiting", "Internal", "External",
                "Free", "Largest", "Util %")
        self.mem_tree = ttk.Treeview(bottom, columns=cols, show="headings", height=3)
        for c, w in zip(cols, [78, 56, 58, 62, 64, 50, 60, 54]):
            self.mem_tree.heading(c, text=c)
            self.mem_tree.column(c, width=w, anchor="center")
        self.mem_tree.tag_configure("best", background="#dcfce7")
        self.mem_tree.pack(side="left", fill="y", anchor="n")

        log_col = tk.Frame(bottom, bg=WHITE)
        log_col.pack(side="left", fill="both", expand=True, padx=(12, 0))
        log_top = tk.Frame(log_col, bg=WHITE)
        log_top.pack(fill="x")
        tk.Label(log_top, text="Steps of:", bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 9)).pack(side="left", padx=(0, 6))
        self.mem_log_var = tk.StringVar(value=STRATEGIES[0])
        log_cb = ttk.Combobox(log_top, textvariable=self.mem_log_var, values=STRATEGIES,
                              state="readonly", width=12, font=("Segoe UI", 9))
        log_cb.pack(side="left")
        log_cb.bind("<<ComboboxSelected>>", lambda _e: self._show_memory_steps())

        self.mem_log = tk.Text(log_col, height=5, bg="#f9fafb", fg=TEXT, relief="flat",
                               font=("Consolas", 9), wrap="word",
                               highlightbackground=BORDER, highlightthickness=1)
        self.mem_log.pack(fill="both", expand=True, pady=(6, 0))

        self._mem_results = []
        self._load_memory_example()

    def _load_memory_example(self):
        name = self.mem_example_var.get()
        if name == "Fixed partitions":
            self.mem_model_var.set("Fixed partitions")
            self.mem_parts_var.set(", ".join(str(p) for p in FIXED_EXAMPLE["partitions"]))
            lines = [f"{f.name} {f.department} {f.size}" for f in FIXED_EXAMPLE["files"]]
        else:
            ex = VARIABLE_EXAMPLE if name == "Variable test 1" else VARIABLE_EXAMPLE_2
            self.mem_model_var.set("Variable partitions")
            self.mem_size_var.set(str(ex["memory_size"]))
            self.mem_os_var.set(str(ex["os_size"]))
            lines = []
            for action, item in ex["events"]:
                if action == "load":
                    lines.append(f"{item.name} {item.department} {item.size}")
                else:
                    lines.append(f"free {item}")
        if not self.mem_size_var.get():
            self.mem_size_var.set(str(VARIABLE_EXAMPLE["memory_size"]))
            self.mem_os_var.set(str(VARIABLE_EXAMPLE["os_size"]))
        self.mem_text.delete("1.0", "end")
        self.mem_text.insert("1.0", "\n".join(lines))

    def _read_memory_events(self, allow_free):
        events = []
        loaded = set()
        for n, line in enumerate(self.mem_text.get("1.0", "end").splitlines(), 1):
            parts = line.split()
            if not parts:
                continue
            if parts[0].lower() == "free":
                if not allow_free:
                    raise ValueError(f"Line {n}: 'free' is only used with variable partitions.")
                if len(parts) != 2:
                    raise ValueError(f"Line {n}: write  free name  (example: free F2)")
                events.append(("free", parts[1]))
                continue

            if len(parts) != 3:
                raise ValueError(f"Line {n}: write  name department size  (example: F1 Emergency 150)")
            name, dept, size = parts
            try:
                size = int(size)
            except ValueError:
                raise ValueError(f"Line {n}: the size must be a whole number of KB.")
            if size <= 0:
                raise ValueError(f"Line {n}: the size must be greater than 0.")
            if name in loaded:
                raise ValueError(f"Line {n}: the name {name} is used twice.")
            loaded.add(name)
            events.append(("load", PatientFile(name, size, dept)))

        if not loaded:
            raise ValueError("Write at least one patient file.")
        return events

    def _run_memory(self):
        fixed = self.mem_model_var.get() == "Fixed partitions"
        try:
            events = self._read_memory_events(allow_free=not fixed)
            if fixed:
                try:
                    parts = [int(x) for x in self.mem_parts_var.get().replace(",", " ").split()]
                except ValueError:
                    raise ValueError("Partition sizes must be whole numbers, for example: 100, 250, 300")
                files = [item for _, item in events]
                self._mem_results = [fixed_partitions(parts, files, s) for s in STRATEGIES]
            else:
                try:
                    size  = int(self.mem_size_var.get())
                    os_kb = int(self.mem_os_var.get())
                    block = int(self.mem_block_var.get())
                except ValueError:
                    raise ValueError("Memory, OS and block sizes must be whole numbers of KB.")
                self._mem_results = [variable_partitions(size, os_kb, events, s, block)
                                     for s in STRATEGIES]
        except ValueError as exc:
            messagebox.showerror("Input Error", str(exc))
            return

        best = best_strategy(self._mem_results)
        for item in self.mem_tree.get_children():
            self.mem_tree.delete(item)
        for r in self._mem_results:
            in_mem = r["placed"] if fixed else r["loaded"]
            self.mem_tree.insert("", "end", tags=("best",) if r["strategy"] in best else (), values=(
                r["strategy"], in_mem, not_served(r), r["internal"], r["external"],
                r["total_free"], r["largest"], f"{r['utilization']:.1f}",
            ))

        r     = next(x for x in self._mem_results if x["strategy"] in best)
        names = " and ".join(best)
        if not_served(r) == 0:
            msg = f"Best: {names} - all files got memory, {r['internal'] + r['external']} KB lost to fragmentation"
        else:
            msg = f"Best: {names} - still {not_served(r)} file(s) could not get memory"
        self.mem_status_lbl.configure(text=msg, bg="#dcfce7", fg="#166534")

        self._draw_memory_maps()
        self._show_memory_steps()

    def _show_memory_steps(self):
        self.mem_log.delete("1.0", "end")
        for r in self._mem_results:
            if r["strategy"] == self.mem_log_var.get():
                for i, s in enumerate(r["steps"], 1):
                    text = s if isinstance(s, str) else s["text"]
                    self.mem_log.insert("end", f"{i:>2}. {text}\n")

    def _draw_memory_maps(self):
        c = self.mem_canvas
        c.delete("all")
        if not self._mem_results:
            return

        width = c.winfo_width()
        x0, x1 = 90, width - 15
        bar_h  = 26

        for row, r in enumerate(self._mem_results):
            y = 18 + row * 50
            c.create_text(8, y + bar_h / 2, text=r["strategy"], anchor="w",
                          font=("Segoe UI", 9, "bold"), fill=TEXT)

            # pieces: (start, size, color, label)
            pieces = []
            if "partitions" in r:
                total, start = sum(r["partitions"]), 0
                for size, f in zip(r["partitions"], r["owner"]):
                    if f:
                        pieces.append((start, f.size, DEPT_COLORS.get(f.department, "#6250d6"), f.name))
                        pieces.append((start + f.size, size - f.size, "#d6d5d0", ""))
                    else:
                        pieces.append((start, size, WHITE, "free"))
                    start += size
                info = f"internal {r['internal']} KB   external {r['external']} KB   waiting {len(r['waiting'])}"
            else:
                total = r["memory_size"]
                for start, size, f in r["memory"]:
                    if f is None:
                        pieces.append((start, size, WHITE, "free"))
                    else:
                        pieces.append((start, f.size, DEPT_COLORS.get(f.department, "#6250d6"), f.name))
                        pieces.append((start + f.size, size - f.size, "#d6d5d0", ""))
                info = (f"internal {r['internal']} KB   external {r['external']} KB "
                        f"({r['ext_pct']:.0f}%)   failed loads {len(r['failed'])}")

            scale = (x1 - x0) / total
            for start, size, color, label in pieces:
                if size <= 0:
                    continue
                a = x0 + start * scale
                b = x0 + (start + size) * scale
                c.create_rectangle(a, y, b, y + bar_h, fill=color, outline="#9ca3af")
                if label and b - a > 8 * len(label):
                    fg = WHITE if label == "OS" else TEXT
                    c.create_text((a + b) / 2, y + bar_h / 2, text=label, fill=fg,
                                  font=("Segoe UI", 8))
            c.create_text(x0, y + bar_h + 8, text=info, anchor="w",
                          font=("Segoe UI", 8), fill=SUBTEXT)

        c.create_text(x1, 4, anchor="ne", font=("Segoe UI", 8), fill=SUBTEXT,
                      text="gray = internal fragmentation   white = free hole")
    # PAGE: Synchronization (Producer-Consumer)
    # -------------------------------------------------------------------------
    def _build_page_sync(self):
        page = tk.Frame(self._content, bg=BG)
        self._pages["sync"] = page

        self._page_header(
            page,
            "Synchronization (Producer-Consumer)",
            "The Laboratory puts test results in a shared buffer and the doctors read them",
        )

        # settings card
        set_card = self._card(page, fill="x", padx=30, pady=(0, 12))
        set_inner = tk.Frame(set_card, bg=WHITE, padx=20, pady=14)
        set_inner.pack(fill="x")

        self.sync_results_var = tk.StringVar(value=str(DEFAULT_SETTINGS["num_results"]))
        self.sync_buffer_var  = tk.StringVar(value=str(DEFAULT_SETTINGS["buffer_size"]))
        self.sync_doctors_var = tk.StringVar(value=str(DEFAULT_SETTINGS["num_doctors"]))

        fields = [
            ("Test Results", self.sync_results_var),
            ("Buffer Size", self.sync_buffer_var),
            ("Doctors", self.sync_doctors_var),
        ]
        for label, var in fields:
            col = tk.Frame(set_inner, bg=WHITE)
            col.pack(side="left", padx=(0, 20))
            self._field_label(col, label)
            self._entry(col, var, 8)

        btn_box = tk.Frame(set_inner, bg=WHITE)
        btn_box.pack(side="right")
        self._button(btn_box, "Run Without Sync",
                     lambda: self._run_sync(False), "#ef4444").pack(side="left", padx=(0, 8))
        self._button(btn_box, "Run With Mutex + Semaphores",
                     lambda: self._run_sync(True)).pack(side="left")

        # result card
        res_card = self._card(page, fill="both", expand=True, padx=30, pady=(0, 20))
        res_inner = tk.Frame(res_card, bg=WHITE, padx=16, pady=12)
        res_inner.pack(fill="both", expand=True)

        self.sync_status_lbl = tk.Label(
            res_inner,
            text="Choose a run: without synchronization or with mutex and semaphores.",
            bg="#f3f4f6", fg=TEXT,
            font=("Segoe UI", 9, "bold"),
            anchor="w", padx=12, pady=8,
        )
        self.sync_status_lbl.pack(fill="x", pady=(0, 4))

        self.sync_summary_lbl = tk.Label(res_inner, text="", bg=WHITE, fg=SUBTEXT,
                                         font=("Segoe UI", 9), anchor="w", justify="left")
        self.sync_summary_lbl.pack(fill="x", pady=(0, 8))

        tbl_frame = tk.Frame(res_inner, bg=WHITE)
        tbl_frame.pack(fill="both", expand=True)

        cols = ("Step", "Thread", "Action", "Result", "Count After")
        self.sync_tree = ttk.Treeview(tbl_frame, columns=cols,
                                      show="headings", height=10)
        widths = [60, 130, 160, 100, 110]
        for c, w in zip(cols, widths):
            self.sync_tree.heading(c, text=c)
            self.sync_tree.column(c, width=w, anchor="center")

        sb4 = ttk.Scrollbar(tbl_frame, orient="vertical",
                            command=self.sync_tree.yview)
        self.sync_tree.configure(yscrollcommand=sb4.set)
        self.sync_tree.pack(side="left", fill="both", expand=True)
        sb4.pack(side="right", fill="y")

    def _run_sync(self, use_sync):
        try:
            results = int(self.sync_results_var.get())
            size    = int(self.sync_buffer_var.get())
            doctors = int(self.sync_doctors_var.get())
        except ValueError:
            messagebox.showerror("Error", "All fields must be numbers.")
            return

        try:
            if use_sync:
                res = run_with_sync(results, size, doctors)
            else:
                res = run_without_sync(results, size, doctors)
        except ValueError as e:
            messagebox.showerror("Error", str(e))
            return

        for row in self.sync_tree.get_children():
            self.sync_tree.delete(row)
        for ev in res["events"]:
            self.sync_tree.insert("", "end", values=(
                ev["step"], ev["thread"], ev["action"], ev["item"], ev["count"],
            ))

        self.sync_summary_lbl.configure(
            text=f"Produced: {res['produced']}   |   Consumed: {res['consumed']}   |   "
                 f"Final count: {res['final_count']} (should be 0)   |   "
                 f"Lost: {', '.join(res['lost']) or 'none'}   |   "
                 f"Read twice: {', '.join(res['duplicates']) or 'none'}   |   "
                 f"Empty reads: {res['empty_reads']}"
        )

        if res["correct"]:
            self.sync_status_lbl.configure(
                text="Correct: every result was read exactly once and the count ended at 0.",
                bg="#dcfce7", fg="#166534",
            )
        else:
            self.sync_status_lbl.configure(
                text="Race condition: threads changed the buffer at the same time, so results were lost and the count is wrong.",
                bg="#fee2e2", fg="#991b1b",
            )

    # -------------------------------------------------------------------------
    # PAGE: Testing
    # -------------------------------------------------------------------------
    def _build_page_testing(self):
        page = tk.Frame(self._content, bg=BG)
        self._pages["testing"] = page

        self._page_header(
            page,
            "Testing",
            "Run the complete pytest suite and watch every result stream in real time",
        )

        ctrl_card = self._card(page, fill="x", padx=30, pady=(0, 12))
        ctrl_inner = tk.Frame(ctrl_card, bg=WHITE, padx=20, pady=12)
        ctrl_inner.pack(fill="x")

        self._test_status_var = tk.StringVar(value="Ready.")
        self._test_verbose_var = tk.BooleanVar(value=False)

        self._test_run_btn = self._button(ctrl_inner, "Run All Tests",
                                          self._start_tests)
        self._test_run_btn.pack(side="left", padx=(0, 8))
        self._test_stop_btn = self._button(ctrl_inner, "Stop",
                                           self._stop_tests, "#ef4444")
        self._test_stop_btn.pack(side="left", padx=(0, 8))
        self._test_stop_btn.configure(state="disabled")
        self._button(ctrl_inner, "Clear", self._clear_test_console,
                     "#6b7280").pack(side="left", padx=(0, 18))

        tk.Checkbutton(
            ctrl_inner, text="Verbose (show every test)",
            variable=self._test_verbose_var,
            bg=WHITE, fg=TEXT, activebackground=WHITE,
            selectcolor=WHITE, font=("Segoe UI", 9),
        ).pack(side="left")

        tk.Label(ctrl_inner, textvariable=self._test_status_var,
                 bg=WHITE, fg=SUBTEXT,
                 font=("Segoe UI", 9, "bold")).pack(side="right")

        console_card = self._card(page, fill="both", expand=True,
                                  padx=30, pady=(0, 24))
        console_inner = tk.Frame(console_card, bg="#0b1220",
                                 padx=8, pady=8)
        console_inner.pack(fill="both", expand=True)

        self.test_console = tk.Text(
            console_inner, bg="#0b1220", fg="#d1d5db",
            insertbackground=WHITE, relief="flat",
            font=("Consolas", 9), wrap="word", state="disabled",
            selectbackground="#334155",
        )
        scrollbar = ttk.Scrollbar(console_inner, orient="vertical",
                                  command=self.test_console.yview)
        self.test_console.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.test_console.pack(side="left", fill="both", expand=True)

        self.test_console.tag_configure("pass", foreground="#4ade80")
        self.test_console.tag_configure("fail", foreground="#f87171")
        self.test_console.tag_configure("warn", foreground="#fbbf24")
        self.test_console.tag_configure("info", foreground="#60a5fa")
        self.test_console.tag_configure("dim", foreground="#94a3b8")

        self._test_queue = queue.Queue()
        self._test_process = None
        self._test_thread = None
        self._test_poll_id = None
        self._test_stop_id = None
        self._test_stopping = False
        self._append_test_console(
            'Console ready. Click "Run All Tests" to start pytest.\n', "dim")

    def _test_command(self, verbose):
        args = ["--tb=short", "--color=no", "-p", "no:cacheprovider"]
        args.append("-v" if verbose else "-q")

        try:
            has_pytest = importlib.util.find_spec("pytest") is not None
        except (ImportError, ValueError):
            has_pytest = False

        if has_pytest:
            return [sys.executable, "-m", "pytest", *args]

        uv = shutil.which("uv")
        if uv:
            return [uv, "run", "--with", "pytest", "pytest", *args]
        return None

    def _start_tests(self):
        if self._test_process is not None and self._test_process.poll() is None:
            return
        if self._test_thread is not None and self._test_thread.is_alive():
            return

        cmd = self._test_command(bool(self._test_verbose_var.get()))
        if cmd is None:
            self._append_test_console(
                "pytest was not found.\n"
                "Install it with:  python -m pip install pytest\n"
                "or install uv and run the app again.\n",
                "fail",
            )
            self._test_status_var.set("pytest not found")
            return

        self._clear_test_console()
        self._append_test_console("$ " + " ".join(cmd) + "\n\n", "info")
        self._test_status_var.set("Running...")
        self._test_run_btn.configure(state="disabled")
        self._test_stop_btn.configure(state="normal")
        self._test_stopping = False
        self._test_queue = queue.Queue()

        env = os.environ.copy()
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["UV_NO_PROGRESS"] = "1"

        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(PROJECT_ROOT),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                **kwargs,
            )
        except OSError as exc:
            self._test_run_btn.configure(state="normal")
            self._test_stop_btn.configure(state="disabled")
            self._test_status_var.set("Could not start pytest")
            self._append_test_console(f"Could not start pytest: {exc}\n", "fail")
            return

        self._test_process = proc
        self._test_thread = threading.Thread(
            target=self._read_test_output,
            args=(proc, self._test_queue),
            daemon=True,
        )
        self._test_thread.start()
        self._test_poll_id = self.after(50, self._poll_test_output)

    @staticmethod
    def _read_test_output(proc, out_queue):
        try:
            if proc.stdout is not None:
                for line in proc.stdout:
                    out_queue.put(("line", line.rstrip("\r\n")))
            code = proc.wait()
        except Exception as exc:                    # pragma: no cover - pipe errors
            out_queue.put(("error", f"Runner error: {exc}"))
            try:
                code = proc.wait()
            except Exception:
                code = -1
        out_queue.put(("done", code))

    @staticmethod
    def _tag_for_test_line(line):
        upper = line.upper()
        if "TRACEBACK" in upper or "FAILED" in upper or "ERROR" in upper:
            return "fail"
        if "XFAIL" in upper or "WARNING" in upper or "SKIPPED" in upper:
            return "warn"
        if "PASSED" in upper or " PASSED" in upper:
            return "pass"
        if line.startswith("=") or "test session starts" in line:
            return "info"
        return None

    def _append_test_console(self, text, tag=None):
        self.test_console.configure(state="normal")
        if tag:
            self.test_console.insert("end", text, tag)
        else:
            self.test_console.insert("end", text)
        self.test_console.see("end")
        self.test_console.configure(state="disabled")

    def _clear_test_console(self):
        self.test_console.configure(state="normal")
        self.test_console.delete("1.0", "end")
        self.test_console.configure(state="disabled")

    def _poll_test_output(self):
        self._test_poll_id = None
        finished = False
        code = None

        while True:
            try:
                kind, payload = self._test_queue.get_nowait()
            except queue.Empty:
                break

            if kind == "line":
                self._append_test_console(
                    payload + "\n", self._tag_for_test_line(payload))
            elif kind == "error":
                self._append_test_console(payload + "\n", "fail")
            elif kind == "done":
                finished = True
                code = payload

        if finished:
            self._finish_tests(code)
        elif self._test_process is not None:
            self._test_poll_id = self.after(50, self._poll_test_output)

    def _finish_tests(self, code):
        self._test_process = None
        self._test_thread = None
        self._test_run_btn.configure(state="normal")
        self._test_stop_btn.configure(state="disabled")

        if self._test_stop_id is not None:
            try:
                self.after_cancel(self._test_stop_id)
            except tk.TclError:
                pass
            self._test_stop_id = None

        if self._test_stopping:
            message = "Test run stopped."
            tag = "warn"
        elif code == 0:
            message = "All tests passed."
            tag = "pass"
        else:
            message = f"Test run finished with exit code {code}."
            tag = "fail"

        self._test_stopping = False
        self._test_status_var.set(message.rstrip("."))
        self._append_test_console(f"\n[{message}]\n", tag)

    def _stop_tests(self):
        proc = self._test_process
        if proc is None or proc.poll() is not None:
            return

        self._test_stopping = True
        self._test_status_var.set("Stopping...")
        self._test_stop_btn.configure(state="disabled")
        self._terminate_test_process(proc, force=False)
        self._test_stop_id = self.after(
            1500, lambda p=proc: self._force_stop_tests(p))

    def _force_stop_tests(self, proc):
        self._test_stop_id = None
        if proc.poll() is None:
            self._terminate_test_process(proc, force=True)

    @staticmethod
    def _terminate_test_process(proc, force=False):
        try:
            if os.name == "nt":
                if force:
                    proc.kill()
                else:
                    proc.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                sig = signal.SIGKILL if force else signal.SIGTERM
                os.killpg(os.getpgid(proc.pid), sig)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                if force:
                    proc.kill()
                else:
                    proc.terminate()
            except OSError:
                pass

    def _on_close(self):
        proc = getattr(self, "_test_process", None)
        if proc is not None and proc.poll() is None:
            self._terminate_test_process(proc, force=True)
            try:
                proc.wait(timeout=2)
            except (subprocess.TimeoutExpired, OSError):
                pass

        for attr in ("_test_poll_id", "_test_stop_id"):
            after_id = getattr(self, attr, None)
            if after_id is not None:
                try:
                    self.after_cancel(after_id)
                except tk.TclError:
                    pass
        self.destroy()


if __name__ == "__main__":
    from simulator.scheduling_part1.request import Request
    requests = [
        Request("P1", 0, 8, 1, "Emergency"),
        Request("P2", 2, 4, 2, "Laboratory"),
        Request("P3", 4, 5, 3, "Radiology"),
        Request("P4", 6, 3, 4, "Pharmacy"),
    ]
    app = SchedulerApp(requests)
    app.mainloop()
