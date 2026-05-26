"""Temporal dynamics: how graph topology evolves during attacks.

Builds time-window graphs and tracks metrics over time.
"""
import networkx as nx
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
from collections import defaultdict

OUT_DIR = Path("D:/project/complex-networks-paper/results/figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)

DATA_PATH = "D:/project/complex-networks-paper/data/raw/NF-CICIDS2018-v3.csv"


def build_window_graphs(window_sec: int = 60):
    """Build one graph per time window, tracking attack presence."""
    cols = ["FLOW_START_MILLISECONDS", "IPV4_SRC_ADDR", "IPV4_DST_ADDR", "Attack"]

    # First pass: get time range
    chunks = pd.read_csv(DATA_PATH, usecols=cols, dtype={"IPV4_SRC_ADDR": str, "IPV4_DST_ADDR": str},
                         chunksize=2000000)
    t_min, t_max = float("inf"), 0
    for ch in chunks:
        ch_t = ch["FLOW_START_MILLISECONDS"]
        t_min = min(t_min, ch_t.min())
        t_max = max(t_max, ch_t.max())

    t_min_ms = int(t_min)
    t_max_ms = int(t_max)
    window_ms = window_sec * 1000

    n_windows = (t_max_ms - t_min_ms) // window_ms + 1
    print(f"Time range: {t_min_ms} → {t_max_ms} ({n_windows} windows of {window_sec}s)")

    # Second pass: assign flows to windows and build graphs
    window_graphs = {i: nx.DiGraph() for i in range(n_windows)}
    window_attacks = defaultdict(set)

    chunks = pd.read_csv(DATA_PATH, usecols=cols, dtype={"IPV4_SRC_ADDR": str, "IPV4_DST_ADDR": str},
                         chunksize=2000000)
    for ch in chunks:
        ch["window"] = ((ch["FLOW_START_MILLISECONDS"] - t_min_ms) // window_ms).astype(int)
        for w, grp in ch.groupby("window"):
            if w < 0 or w >= n_windows:
                continue
            for _, row in grp.iterrows():
                src, dst, lbl = row["IPV4_SRC_ADDR"], row["IPV4_DST_ADDR"], row["Attack"]
                g = window_graphs[w]
                if g.has_edge(src, dst):
                    g[src][dst]["flow_count"] += 1
                else:
                    g.add_edge(src, dst, flow_count=1)
                if lbl != "Benign":
                    window_attacks[w].add(lbl)

    return window_graphs, window_attacks


def compute_window_metrics(window_graphs, window_attacks, sample: int = 500):
    """Compute topological metrics per window. Sample for large graphs."""
    results = []
    for w in sorted(window_graphs.keys()):
        G = window_graphs[w]
        n = G.number_of_nodes()
        m = G.number_of_edges()
        if n < 3:
            results.append({"window": w, "nodes": n, "edges": m, "attacks": sorted(window_attacks.get(w, []))})
            continue

        # Undirected for clustering & components
        ug = G.to_undirected()
        cc = nx.average_clustering(ug)

        # Giant component
        conn = list(nx.connected_components(ug))
        giant_size = max(len(c) for c in conn) if conn else 0

        # Sample-based modularity (expensive for large graphs)
        mod = float("nan")
        if m > 20 and n > 10:
            try:
                communities = nx.community.louvain_communities(ug, seed=42)
                mod = nx.community.modularity(ug, communities)
            except Exception:
                pass

        results.append({
            "window": w,
            "nodes": n,
            "edges": m,
            "clustering": cc,
            "giant_pct": giant_size / n if n > 0 else 0,
            "modularity": mod,
            "attacks": sorted(window_attacks.get(w, [])),
        })

    return results


def plot_dynamics(metrics, name: str):
    """Plot topological metrics over time windows."""
    df = pd.DataFrame(metrics)
    # Skip windows with <3 nodes
    df = df[df["nodes"] >= 3].copy()
    if len(df) < 2:
        print(f"  Not enough windows for dynamics plot ({len(df)} windows)")
        return

    # Mark windows with attacks
    attack_mask = df["attacks"].apply(lambda x: len(x) > 0)
    attack_types = set()
    for a_list in df["attacks"]:
        attack_types.update(a_list)

    fig, axes = plt.subplots(4, 1, figsize=(14, 12), sharex=True)

    metrics_to_plot = ["nodes", "edges", "clustering", "modularity"]
    labels = ["Nodes", "Edges", "Clustering coeff.", "Modularity"]

    for ax, col, ylabel in zip(axes, metrics_to_plot, labels):
        ax.plot(df.index, df[col], "b-", lw=0.8, alpha=0.7)
        # Highlight attack windows
        if attack_mask.any():
            ax.scatter(df.index[attack_mask], df[col][attack_mask],
                       c="red", s=20, zorder=5, alpha=0.7, label="Attack windows")
        ax.set_ylabel(ylabel)
        ax.legend(fontsize=7, loc="upper right")

    axes[-1].set_xlabel("Time window")
    fig.suptitle(f"Temporal dynamics of graph topology — {name}\n"
                 f"Attack types: {', '.join(sorted(attack_types))}",
                 fontsize=11)
    plt.tight_layout()
    fig.savefig(OUT_DIR / f"temporal_dynamics_{name}.png", dpi=150)
    plt.close(fig)

    # Print summary
    benign_rows = df[~attack_mask]
    attack_rows = df[attack_mask]
    if len(benign_rows) > 0 and len(attack_rows) > 0:
        print(f"\n  --- Attack vs Benign window comparison ---")
        for col, lbl in zip(metrics_to_plot, labels):
            b_val = benign_rows[col].mean()
            a_val = attack_rows[col].mean()
            print(f"  {lbl}: Benign mean={b_val:.4f}  Attack mean={a_val:.4f}")


def main():
    print("Building time-window graphs (60s windows)...")
    window_graphs, window_attacks = build_window_graphs(window_sec=60)

    print("\nComputing window metrics...")
    metrics = compute_window_metrics(window_graphs, window_attacks)
    print(f"Computed metrics for {len(metrics)} windows")

    # Find windows with attacks
    attack_windows = [m for m in metrics if m["attacks"]]
    print(f"Windows with attacks: {len(attack_windows)}")
    for aw in attack_windows[:5]:
        print(f"  Window {aw['window']}: {aw['nodes']} nodes, {aw['edges']} edges, attacks={aw['attacks']}")

    plot_dynamics(metrics, "NF-CICIDS2018")
    print("Done.")


if __name__ == "__main__":
    main()
