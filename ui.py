"""
ui.py - Tkinter user interface for the Internet Speed project.

Tabs:  Data entry  |  Results (tables + tests)  |  Charts
Every measurement you add is saved immediately to data.csv.
"""
import datetime
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

import pandas as pd

import project as P


def make_table(parent):
    """A Treeview with scrollbars; returns the tree."""
    frame = ttk.Frame(parent)
    frame.pack(fill="both", expand=True)
    tree = ttk.Treeview(frame, show="headings")
    vs = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    hs = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
    vs.pack(side="right", fill="y")
    hs.pack(side="bottom", fill="x")
    tree.pack(fill="both", expand=True)
    return tree


def fill_table(tree, df):
    tree.delete(*tree.get_children())
    tree["columns"] = list(df.columns)
    for c in df.columns:
        tree.heading(c, text=c)
        tree.column(c, width=120, anchor="center")
    for i, row in df.iterrows():
        tree.insert("", "end", iid=str(i), values=[str(v) for v in row])


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Internet Speed vs Time of Day - Probability & Statistics")
        self.geometry("1100x740")
        self.df = pd.DataFrame(columns=P.COLUMNS)
        self.path = os.path.join(P.BASE_DIR, "data.csv")
        self.figs = {}
        self.photo = None
        self._build()
        if os.path.exists(self.path):
            self._load(self.path)

    # ------------------------------------------------------------ layout
    def _build(self):
        top = ttk.Frame(self, padding=6)
        top.pack(fill="x")
        ttk.Button(top, text="Open CSV", command=self._open).pack(side="left")
        ttk.Button(top, text="Save as...", command=self._save_as).pack(side="left", padx=4)
        self.file_lbl = ttk.Label(top, text=self.path)
        self.file_lbl.pack(side="left", padx=8)
        ttk.Button(top, text="Run analysis", command=self._run).pack(side="right")

        sf = ttk.LabelFrame(self, text="Settings", padding=6)
        sf.pack(fill="x", padx=6)
        d = P.Settings()
        self.v_dl = tk.StringVar(value=f"{d.dl_target:g}")
        self.v_ul = tk.StringVar(value=f"{d.ul_target:g}")
        self.v_ping = tk.StringVar(value=f"{d.ping_limit:g}")
        self.v_alpha = tk.StringVar(value=f"{d.alpha:g}")
        self.v_peak = tk.StringVar(value="; ".join(d.peak_slots))
        for text, var, w in (("Download target (Mbps)", self.v_dl, 6),
                             ("Upload target (Mbps)", self.v_ul, 6),
                             ("Ping limit (ms)", self.v_ping, 6),
                             ("alpha", self.v_alpha, 6),
                             ("Peak slots (separate with ;)", self.v_peak, 32)):
            ttk.Label(sf, text=text).pack(side="left", padx=(6, 2))
            ttk.Entry(sf, textvariable=var, width=w).pack(side="left")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=6, pady=6)
        self._build_data_tab()
        self._build_results_tab()
        self._build_charts_tab()
        self.status = tk.StringVar(value="Ready.")
        ttk.Label(self, textvariable=self.status, anchor="w").pack(fill="x", padx=8, pady=(0, 4))

    def _build_data_tab(self):
        tab = ttk.Frame(self.nb, padding=6)
        self.nb.add(tab, text="Data entry")
        form = ttk.LabelFrame(tab, text="New measurement", padding=6)
        form.pack(fill="x")
        self.f_date = tk.StringVar(value=datetime.date.today().isoformat())
        self.f_slot = tk.StringVar(value=P.DEFAULT_SLOTS[0])
        self.f_dl, self.f_ul, self.f_ping = tk.StringVar(), tk.StringVar(), tk.StringVar()
        ttk.Label(form, text="Date").grid(row=0, column=0)
        ttk.Entry(form, textvariable=self.f_date, width=12).grid(row=1, column=0, padx=4)
        ttk.Label(form, text="Time slot").grid(row=0, column=1)
        ttk.Combobox(form, textvariable=self.f_slot, values=P.DEFAULT_SLOTS,
                     width=18).grid(row=1, column=1, padx=4)
        for col, (text, var) in enumerate((("Download (Mbps)", self.f_dl),
                                           ("Upload (Mbps)", self.f_ul),
                                           ("Ping (ms)", self.f_ping)), start=2):
            ttk.Label(form, text=text).grid(row=0, column=col)
            ttk.Entry(form, textvariable=var, width=14).grid(row=1, column=col, padx=4)
        ttk.Button(form, text="Add", command=self._add).grid(row=1, column=5, padx=8)
        ttk.Button(form, text="Delete selected row",
                   command=self._delete).grid(row=1, column=6)
        self.data_tree = make_table(tab)
        fill_table(self.data_tree, self.df)

    def _build_results_tab(self):
        tab = ttk.Frame(self.nb, padding=6)
        self.nb.add(tab, text="Results")
        inner = ttk.Notebook(tab)
        inner.pack(fill="both", expand=True)
        self.tables = {}
        for key, title in (("summary", "Descriptive statistics"),
                           ("probabilities", "Probabilities"),
                           ("ci", "95% Confidence intervals")):
            f = ttk.Frame(inner)
            inner.add(f, text=title)
            self.tables[key] = make_table(f)
        f = ttk.Frame(inner)
        inner.add(f, text="Hypothesis tests")
        self.tests_box = ScrolledText(f, font=("Courier", 10), wrap="none")
        self.tests_box.pack(fill="both", expand=True)

    def _build_charts_tab(self):
        tab = ttk.Frame(self.nb, padding=6)
        self.nb.add(tab, text="Charts")
        self.chart_var = tk.StringVar()
        self.chart_box = ttk.Combobox(tab, textvariable=self.chart_var,
                                      state="readonly", width=34)
        self.chart_box.pack(anchor="w")
        self.chart_box.bind("<<ComboboxSelected>>", lambda e: self._show_chart())
        self.chart_lbl = ttk.Label(tab, text="Run the analysis to see charts.")
        self.chart_lbl.pack(fill="both", expand=True, pady=6)

    # ----------------------------------------------------------- actions
    def _refresh_data(self):
        self.df = self.df.reset_index(drop=True)
        fill_table(self.data_tree, self.df)
        self.file_lbl.config(text=self.path)

    def _load(self, path):
        try:
            self.df = P.read_csv(path)
        except Exception as e:
            messagebox.showerror("Cannot open file", str(e))
            return
        self.path = path
        self._refresh_data()
        self.status.set(f"Loaded {len(self.df)} measurements from {os.path.basename(path)}")

    def _open(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if path:
            self._load(path)

    def _save_as(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV files", "*.csv")])
        if path:
            self.path = path
            P.save_csv(self.df, path)
            self._refresh_data()
            self.status.set(f"Saved to {path}")

    def _add(self):
        try:
            row = P.validate_row(self.f_date.get(), self.f_slot.get(),
                                 self.f_dl.get(), self.f_ul.get(), self.f_ping.get())
        except ValueError as e:
            messagebox.showwarning("Check the values", str(e))
            return
        self.df = pd.concat([self.df, pd.DataFrame([row])], ignore_index=True)
        P.save_csv(self.df, self.path)
        self._refresh_data()
        for v in (self.f_dl, self.f_ul, self.f_ping):
            v.set("")
        self.status.set(f"Added. {len(self.df)} measurements saved to {os.path.basename(self.path)}")

    def _delete(self):
        sel = self.data_tree.selection()
        if not sel:
            messagebox.showinfo("Delete", "Select a row first.")
            return
        self.df = self.df.drop(index=[int(i) for i in sel])
        P.save_csv(self.df, self.path)
        self._refresh_data()

    def _settings(self):
        try:
            peak = [s.strip() for s in self.v_peak.get().split(";") if s.strip()]
            st = P.Settings(dl_target=float(self.v_dl.get()),
                            ul_target=float(self.v_ul.get()),
                            ping_limit=float(self.v_ping.get()),
                            alpha=float(self.v_alpha.get()), peak_slots=peak)
        except ValueError:
            raise ValueError("Targets, limit and alpha must be numbers.")
        if not 0 < st.alpha < 1:
            raise ValueError("alpha must be between 0 and 1 (e.g. 0.05).")
        return st

    def _run(self):
        try:
            res = P.analyze(self.df, self._settings())
        except ValueError as e:
            messagebox.showwarning("Cannot run analysis", str(e))
            return
        except Exception as e:  # unexpected problem: show it instead of crashing
            messagebox.showerror("Analysis error", repr(e))
            return
        for key, tree in self.tables.items():
            fill_table(tree, res[key])
        self.tests_box.delete("1.0", "end")
        self.tests_box.insert("1.0", res["tests"])
        self.figs = res["figures"]
        self.chart_box["values"] = list(self.figs)
        self.chart_var.set(next(iter(self.figs)))
        self._show_chart()
        self.nb.select(1)
        self.status.set("Analysis done. Tables and charts saved in the 'results' folder.")

    def _show_chart(self):
        path = self.figs.get(self.chart_var.get())
        if path and os.path.exists(path):
            self.photo = tk.PhotoImage(file=path)  # keep a reference
            self.chart_lbl.config(image=self.photo, text="")
