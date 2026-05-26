"""Macro-scale complex network analysis.

Degree distribution, small-world coefficient, assortativity, modularity.
"""
import networkx as nx
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
from collections import Counter

OUT_DIR = Path("D:/project/complex-networks-paper/results/figures")


def load_graph(edgelist_path: str) -> nx.DiGraph:
    G = nx.read_edgelist(edgelist_path, data=True, create_using=nx.DiGraph())
    G.remove_nodes_from(list(nx.isolates(G)))
    return G


def degree_distribution(G: nx.DiGraph, name: str):
    """Log-log degree distribution plot + power-law fitting attempt."""
    in_degs = np.array([d for _, d in G.in_degree()])
    out_degs = np.array([d for _, d in G.out_degree()])
    total_degs = in_degs + out_degs

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))

    for ax, degs, title in [
        (axes[0], total_degs, "Total degree"),
        (axes[1], in_degs, "In-degree"),
        (axes[2], out_degs, "Out-degree"),
    ]:
        counts = Counter(degs)
        x = np.array(sorted(counts.keys()))
        y = np.array([counts[k] for k in x])
        # Remove zeros
        mask = (x > 0) & (y > 0)
        x, y = x[mask], y[mask]

        ax.loglog(x, y, "o", markersize=3, alpha=0.6)
        ax.set_xlabel("k")
        ax.set_ylabel("P(k)")
        ax.set_title(f"{name} — {title}")

        # Try power-law fit via linear regression on log-log
        if len(x) > 5:
            logx = np.log10(x)
            logy = np.log10(y)
            coeffs = np.polyfit(logx, logy, 1)
            alpha = -coeffs[0]
            ax.loglog(x, 10 ** (coeffs[1]) * x ** coeffs[0], "r--", lw=1.5,
                      label=f"α ≈ {alpha:.2f}")
            ax.legend(fontsize=8)

    plt.tight_layout()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_DIR / f"degree_{name}.png", dpi=150)
    plt.close(fig)
    print(f"  Degree plot saved: degree_{name}.png")

    # Summary stats
    print(f"  In-degree:  mean={in_degs.mean():.1f}  max={in_degs.max()}")
    print(f"  Out-degree: mean={out_degs.mean():.1f}  max={out_degs.max()}")


def small_world_coefficient(G: nx.DiGraph, name: str, n_rand: int = 10):
    """Compute small-world σ = (C/C_rand) / (L/L_rand).

    Compared against Erdős–Rényi random graphs with same n, m.
    """
    n = G.number_of_nodes()
    m = G.number_of_edges()

    # Clustering on undirected projection (sampled for large graphs)
    ug = G.to_undirected()
    nodes_list = list(ug.nodes())
    if n > 50000:
        rng = np.random.default_rng(42)
        sample_nodes = rng.choice(nodes_list, 50000, replace=False).tolist()
        C = nx.average_clustering(ug.subgraph(sample_nodes))
    else:
        C = nx.average_clustering(ug)

    # Average shortest path via pair sampling on largest CC
    rng = np.random.default_rng(42)
    largest_cc = max(nx.connected_components(ug), key=len)
    sub = ug.subgraph(largest_cc)
    nodes = list(sub.nodes())
    # Adaptive sampling: large graphs get fewer sample points
    if len(nodes) > 100000:
        n_sample = 100
    elif len(nodes) > 10000:
        n_sample = 300
    else:
        n_sample = min(500, len(nodes))
    sampled = rng.choice(nodes, n_sample, replace=False).tolist()
    # Use smaller cutoff for BFS on large graphs
    bfs_cutoff = 30 if len(nodes) > 100000 else 50
    L = 0.0
    L_count = 0
    for i, s in enumerate(sampled):
        lengths = nx.single_source_shortest_path_length(sub, s, cutoff=bfs_cutoff)
        for t in sampled[i + 1:]:
            if t in lengths:
                L += lengths[t]
                L_count += 1
    L = L / L_count if L_count > 0 else float("nan")

    # Random graph baseline (undirected, same n, m)
    C_rand_vals, L_rand_vals = [], []
    for _ in range(n_rand):
        rG = nx.gnm_random_graph(n, m)
        C_rand_vals.append(nx.average_clustering(rG))
        r_cc = max(nx.connected_components(rG), key=len)
        rg = rG.subgraph(r_cc)
        r_nodes = list(rg.nodes())
        r_sampled = rng.choice(r_nodes, min(100, len(r_nodes)), replace=False).tolist()
        rL = 0.0
        rL_count = 0
        for i, s in enumerate(r_sampled):
            lengths = nx.single_source_shortest_path_length(rg, s, cutoff=50)
            for t in r_sampled[i + 1:]:
                if t in lengths:
                    rL += lengths[t]
                    rL_count += 1
        if rL_count > 0:
            L_rand_vals.append(rL / rL_count)

    C_rand = np.mean(C_rand_vals) if C_rand_vals else float("nan")
    L_rand = np.mean(L_rand_vals) if L_rand_vals else float("nan")

    if C_rand > 0 and L_rand > 0:
        sigma = (C / C_rand) / (L / L_rand)
    else:
        sigma = float("nan")

    print(f"\n  --- Small-world: {name} ---")
    print(f"  C={C:.4f}  C_rand={C_rand:.4f}")
    print(f"  L={L:.2f}  L_rand={L_rand:.2f}")
    print(f"  σ = {sigma:.2f}  (>>1 → small-world)")

    return {"C": C, "C_rand": C_rand, "L": L, "L_rand": L_rand, "sigma": sigma}


def modularity_and_assortativity(G: nx.DiGraph, name: str):
    """Louvain modularity and degree assortativity."""
    ug = G.to_undirected()

    # Louvain community detection
    communities = nx.community.louvain_communities(ug, seed=42)
    n_comm = len(communities)
    sizes = sorted([len(c) for c in communities], reverse=True)

    modularity = nx.community.modularity(ug, communities)

    # Assortativity (degree correlation)
    try:
        assortativity = nx.degree_assortativity_coefficient(G)
    except Exception:
        assortativity = float("nan")

    print(f"\n  --- Modularity & Assortativity: {name} ---")
    print(f"  Communities: {n_comm}")
    print(f"  Top-5 community sizes: {sizes[:5]}")
    print(f"  Modularity Q = {modularity:.4f}")
    print(f"  Assortativity r = {assortativity:.4f}")

    # Community size distribution
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.loglog(range(1, len(sizes) + 1), sorted(sizes, reverse=True), "o-", ms=4)
    ax.set_xlabel("Community rank")
    ax.set_ylabel("Community size")
    ax.set_title(f"Community size distribution — {name}")
    fig.savefig(OUT_DIR / f"community_sizes_{name}.png", dpi=150)
    plt.close(fig)

    return modularity, assortativity, n_comm


def run_all(G: nx.DiGraph, name: str):
    print(f"\n{'='*60}")
    print(f"MACRO ANALYSIS: {name}")
    print(f"Nodes: {G.number_of_nodes():,}  Edges: {G.number_of_edges():,}")
    print(f"{'='*60}")

    degree_distribution(G, name)
    sw = small_world_coefficient(G, name)
    mod, ass, n_comm = modularity_and_assortativity(G, name)

    return {
        "nodes": G.number_of_nodes(),
        "edges": G.number_of_edges(),
        **sw,
        "modularity": mod,
        "assortativity": ass,
        "n_communities": n_comm,
    }


if __name__ == "__main__":
    edgelist = "D:/project/complex-networks-paper/data/subgraph_BENIGN.edgelist"
    G = load_graph(edgelist)
    run_all(G, "BENIGN")
