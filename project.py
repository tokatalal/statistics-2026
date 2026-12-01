"""
project.py - analysis logic (no user interface here).

Mini Project: Does Internet Speed Change During Different Times of the Day?
Metrics: Download (Mbps), Upload (Mbps), Ping (ms).
"""
import os
from dataclasses import dataclass, field

import matplotlib
matplotlib.use("Agg")  # draw to files only; the UI shows the PNGs
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COLUMNS = ["Date", "Time_Slot", "Download", "Upload", "Ping"]
DEFAULT_SLOTS = ["Dawn (3AM)", "Morning (8AM)", "Afternoon (2PM)",
                 "Evening (8PM)", "Night (11PM)"]
DEFAULT_PEAK = ["Evening (8PM)", "Night (11PM)"]
METRICS = {"Download": "Mbps", "Upload": "Mbps", "Ping": "ms"}


@dataclass
class Settings:
    dl_target: float = 20.0      # Mbps -> P(Download >= dl_target)
    ul_target: float = 5.0       # Mbps -> P(Upload   >= ul_target)
    ping_limit: float = 100.0    # ms   -> P(Ping     >  ping_limit)
    alpha: float = 0.05
    peak_slots: list = field(default_factory=lambda: list(DEFAULT_PEAK))
    out_dir: str = os.path.join(BASE_DIR, "results")


# ------------------------------------------------------------------ data
def validate_row(date, slot, download, upload, ping):
    """Return a clean row dict or raise ValueError with a readable message."""
    slot = str(slot).strip()
    if not slot:
        raise ValueError("Time slot is empty.")
    try:
        date = pd.to_datetime(str(date).strip()).strftime("%Y-%m-%d")
    except Exception:
        raise ValueError("Date is not valid. Use YYYY-MM-DD.")
    vals = {}
    for name, v in (("Download", download), ("Upload", upload), ("Ping", ping)):
        try:
            x = float(v)
        except (TypeError, ValueError):
            raise ValueError(f"{name} must be a number.")
        if x < 0:
            raise ValueError(f"{name} cannot be negative.")
        vals[name] = x
    return {"Date": date, "Time_Slot": slot, **vals}


def read_csv(path):
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    missing = [c for c in COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns in CSV: {missing}")
    df = df[COLUMNS].copy()
    df["Time_Slot"] = df["Time_Slot"].astype(str).str.strip()
    for m in METRICS:
        df[m] = pd.to_numeric(df[m], errors="coerce")
    return df.dropna(subset=list(METRICS)).reset_index(drop=True)


def save_csv(df, path):
    df[COLUMNS].to_csv(path, index=False)


def prepare(df):
    """Order the time slots and check there is enough data to analyze."""
    if df.empty:
        raise ValueError("No data yet. Add or load measurements first.")
    present = list(df["Time_Slot"].unique())
    slots = [s for s in DEFAULT_SLOTS if s in present]
    slots += sorted(s for s in present if s not in DEFAULT_SLOTS)
    if len(slots) < 2:
        raise ValueError("Need measurements from at least 2 time slots.")
    counts = df["Time_Slot"].value_counts()
    thin = [s for s in slots if counts[s] < 3]
    if thin:
        raise ValueError(f"Need at least 3 measurements per slot. Too few in: {thin}")
    df = df.copy()
    df["Time_Slot"] = pd.Categorical(df["Time_Slot"], categories=slots, ordered=True)
    return df, slots


# ------------------------------------------------------------ statistics
def descriptive(df):
    rows = []
    for m in METRICS:
        for s, g in df.groupby("Time_Slot", observed=True):
            x = g[m]
            rows.append({"Metric": m, "Time_Slot": s, "n": len(x),
                         "Mean": x.mean(), "Median": x.median(),
                         "Std_Dev": x.std(ddof=1), "Variance": x.var(ddof=1),
                         "Min": x.min(), "Max": x.max()})
    return pd.DataFrame(rows).round(3)


def probabilities(df, st):
    """Theoretical (Normal model) vs empirical probability per slot."""
    cases = [("Download", ">=", st.dl_target), ("Upload", ">=", st.ul_target),
             ("Ping", ">", st.ping_limit)]
    rows = []
    for m, op, thr in cases:
        for s, g in df.groupby("Time_Slot", observed=True):
            x = g[m]
            mu, sd = x.mean(), x.std(ddof=1)
            if sd > 0:
                p_th = stats.norm.sf(thr, mu, sd)
            else:
                p_th = float(mu >= thr) if op == ">=" else float(mu > thr)
            p_emp = (x >= thr).mean() if op == ">=" else (x > thr).mean()
            rows.append({"Event": f"P({m} {op} {thr:g})", "Time_Slot": s,
                         "Theoretical_Normal": p_th, "Empirical": p_emp})
    return pd.DataFrame(rows).round(4)


def conf_intervals(df, st):
    rows = []
    for m in METRICS:
        for s, g in df.groupby("Time_Slot", observed=True):
            x = g[m]
            n, mean, se = len(x), x.mean(), stats.sem(x)
            if se > 0:
                lo, hi = stats.t.interval(1 - st.alpha, n - 1, loc=mean, scale=se)
            else:
                lo = hi = mean
            rows.append({"Metric": m, "Time_Slot": s, "n": n, "Mean": mean,
                         "CI_Lower": lo, "CI_Upper": hi})
    return pd.DataFrame(rows).round(3)


def hypothesis_tests(df, slots, st):
    a = st.alpha
    out = [f"=== Normality check (Shapiro-Wilk, H0: data is Normal, alpha={a}) ==="]
    for m in METRICS:
        for s in slots:
            x = df.loc[df["Time_Slot"] == s, m]
            if len(x) >= 3 and x.nunique() > 1:
                w, p = stats.shapiro(x)
                out.append(f"{m:9s} | {s:16s} | W={w:.3f}  p={p:.4f}  "
                           f"{'Normal OK' if p > a else 'NOT normal'}")
    out += ["", "=== One-way ANOVA (H0: mean is equal in all time slots) ==="]
    for m in METRICS:
        groups = [df.loc[df["Time_Slot"] == s, m].values for s in slots]
        f, p = stats.f_oneway(*groups)
        _, pk = stats.kruskal(*groups)
        verdict = "REJECT H0 (significant difference)" if p < a else "Fail to reject H0"
        out.append(f"{m:9s} | F={f:.3f}  p={p:.4g}  -> {verdict}"
                   f"   [Kruskal-Wallis backup: p={pk:.4g}]")
    peak = [s for s in st.peak_slots if s in slots]
    off = [s for s in slots if s not in peak]
    out.append("")
    if peak and off:
        out.append(f"=== Welch t-test: peak {peak} vs off-peak {off} ===")
        for m in METRICS:
            x = df.loc[df["Time_Slot"].isin(peak), m]
            y = df.loc[df["Time_Slot"].isin(off), m]
            t, p = stats.ttest_ind(x, y, equal_var=False)
            out.append(f"{m:9s} | peak mean={x.mean():.2f}  off-peak mean={y.mean():.2f}"
                       f"  t={t:.3f}  p={p:.4g}  -> "
                       f"{'significant' if p < a else 'not significant'}")
    else:
        out.append("(Peak vs off-peak t-test skipped: peak slots not found in data.)")
    out += ["", "=== Correlation (Pearson) ==="]
    for u, v in [("Ping", "Download"), ("Ping", "Upload"), ("Download", "Upload")]:
        r, p = stats.pearsonr(df[u], df[v])
        out.append(f"{u} vs {v}: r={r:.3f}  p={p:.4g}")
    return "\n".join(out)


# --------------------------------------------------------------- figures
def figures(df, slots, st):
    """Save report figures as PNG; return {chart name: file path}."""
    os.makedirs(st.out_dir, exist_ok=True)
    paths = {}

    def save(name):
        p = os.path.join(st.out_dir, f"{name}.png")
        plt.tight_layout()
        plt.savefig(p, dpi=100)
        plt.close()
        paths[name] = p

    for m, unit in METRICS.items():
        data = [df.loc[df["Time_Slot"] == s, m] for s in slots]
        plt.figure(figsize=(8, 4.8))
        plt.boxplot(data)
        plt.xticks(range(1, len(slots) + 1), slots, rotation=20)
        plt.ylabel(f"{m} ({unit})")
        plt.title(f"{m} by Time of Day")
        plt.grid(alpha=0.3)
        save(f"boxplot_{m.lower()}")

    plt.figure(figsize=(8, 4.8))
    for m in METRICS:
        means = df.groupby("Time_Slot", observed=True)[m].mean()
        plt.plot(slots, means.values, marker="o", label=m)
    plt.ylabel("Mean value (Mbps / ms)")
    plt.title("Mean Download, Upload and Ping through the Day")
    plt.xticks(rotation=20)
    plt.legend()
    plt.grid(alpha=0.3)
    save("line_means")

    x = df["Download"]
    plt.figure(figsize=(8, 4.8))
    plt.hist(x, bins="auto", density=True, alpha=0.6, edgecolor="black")
    if x.std(ddof=1) > 0:
        xs = np.linspace(x.min(), x.max(), 200)
        plt.plot(xs, stats.norm.pdf(xs, x.mean(), x.std(ddof=1)), "r-", lw=2,
                 label="Normal fit")
        plt.legend()
    plt.xlabel("Download (Mbps)")
    plt.ylabel("Density")
    plt.title("Download Speed Distribution (all data)")
    save("hist_download")

    plt.figure(figsize=(8, 4.8))
    plt.scatter(df["Ping"], df["Download"], alpha=0.6)
    if df["Ping"].nunique() > 1:
        res = stats.linregress(df["Ping"], df["Download"])
        xs = np.linspace(df["Ping"].min(), df["Ping"].max(), 100)
        plt.plot(xs, res.intercept + res.slope * xs, "r-",
                 label=f"r={res.rvalue:.2f}, R²={res.rvalue ** 2:.2f}")
        plt.legend()
    plt.xlabel("Ping (ms)")
    plt.ylabel("Download (Mbps)")
    plt.title("Ping vs Download")
    plt.grid(alpha=0.3)
    save("scatter_ping_download")
    return paths


# ------------------------------------------------------------- one call
def analyze(raw_df, st=None):
    """Run everything. Returns a dict with all tables, text and figure paths."""
    st = st or Settings()
    df, slots = prepare(raw_df)
    res = {
        "slots": slots,
        "summary": descriptive(df),
        "probabilities": probabilities(df, st),
        "ci": conf_intervals(df, st),
        "tests": hypothesis_tests(df, slots, st),
        "figures": figures(df, slots, st),
    }
    os.makedirs(st.out_dir, exist_ok=True)
    res["summary"].to_csv(os.path.join(st.out_dir, "summary_statistics.csv"), index=False)
    res["probabilities"].to_csv(os.path.join(st.out_dir, "probabilities.csv"), index=False)
    res["ci"].to_csv(os.path.join(st.out_dir, "confidence_intervals.csv"), index=False)
    with open(os.path.join(st.out_dir, "hypothesis_tests.txt"), "w", encoding="utf-8") as f:
        f.write(res["tests"])
    return res


def print_report(res):
    print("--- Descriptive statistics ---\n", res["summary"].to_string(index=False))
    print("\n--- Probabilities ---\n", res["probabilities"].to_string(index=False))
    print("\n--- Confidence intervals ---\n", res["ci"].to_string(index=False))
    print("\n" + res["tests"])
