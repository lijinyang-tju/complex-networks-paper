"""Meso- and micro-scale complex network analysis.

Community detection, 3-node motif counts, node centrality + k-core.
"""
import networkx as nx
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
from collections import Counter

OUT_DIR = Path("D:/project/complex-networks-paper/results/figures")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# 16 triad codes used by networkx triadic_census
# 003=empty, 012=single edge, 102=mutual+empty, 021D/U/C=out/in/cyclic star,
# 111D/U=star+edge, 030T/C=transitive/cyclic triplet,
# 201=star+mutual, 120D/U/C=double-edge variants, 210=mutual+out, 300=complete
TRIAD_CODES = ["003", "012", "102", "021D", "021U", "021C",
               "111D", "111U", "030T", "030C",
               "201", "120D", "120U", "120C", "210", "300"]


def load_graph(path: str) -> nx.DiGraph:
    G = nx.read_edgelist(path, data=True, create_using=nx.DiGraph())
    G.remove_nodes_from(list(nx.isolates(G)))
    return G


def community_analysis(G: nx.DiGraph, name: str):
    """Louvain community detection and community size distribution."""
    ug = G.to_undirected()
    communities = nx.community.louvain_communities(ug, seed=42)
    sizes = sorted([len(c) for c in communities], reverse=True)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    # Community size rank plot
    ax = axes[0]
    ax.plot(range(1, len(sizes) + 1), sizes, "o-", ms=4)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Community rank")
    ax.set_ylabel("Community size")
    ax.set_title(f"Community size distribution — {name}")

    # Histogram
    ax = axes[1]
    ax.hist(sizes, bins=30, edgecolor="black", alpha=0.7)
    ax.set_xlabel("Community size")
    ax.set_ylabel("Count")
    ax.set_title(f"Community size histogram — {name}")

    plt.tight_layout()
    fig.savefig(OUT_DIR / f"community_{name}.png", dpi=150)
    plt.close(fig)

    n_comm = len(communities)
    print(f"  Communities: {n_comm},  Largest: {sizes[0]},  Smallest: {sizes[-1]}")
    print(f"  Modularity: {nx.community.modularity(ug, communities):.4f}")
    return communities


def motif_analysis(G: nx.DiGraph, name: str, n_rand: int = 20, sample_scale: float = 0.3):
    """Count 3-node directed motifs and compute Z-scores vs configuration model.

    Uses node sampling for large graphs.
    """
    n = G.number_of_nodes()
    # Sample nodes to keep runtime manageable
    rng = np.random.default_rng(42)
    sample_n = max(2000, int(n * sample_scale))
    sample_n = min(sample_n, n)
    nodes = rng.choice(list(G.nodes()), sample_n, replace=False).tolist()
    sub = G.subgraph(nodes).copy()
    sub.remove_nodes_from(list(nx.isolates(sub)))
    print(f"  Motif analysis on sampled subgraph: {sub.number_of_nodes()} nodes, {sub.number_of_edges()} edges")

    # Count 3-node motifs in the real subgraph
    try:
        real_counts = nx.triadic_census(sub)
        real_vec = np.array([real_counts.get(t, 0) for t in TRIAD_CODES], dtype=float)
    except Exception as e:
        print(f"  Motif counting error: {e}")
        return None

    # Random baseline: configuration model (swap edges preserving degrees)
    rand_counts = np.zeros((n_rand, len(TRIAD_CODES)))
    for i in range(n_rand):
        try:
            rG = nx.directed_configuration_model(
                [d for _, d in sub.in_degree()],
                [d for _, d in sub.out_degree()],
                seed=42 + i,
            )
            rG = nx.DiGraph(rG)
            rG.remove_edges_from(nx.selfloop_edges(rG))
            rc = nx.triadic_census(rG)
            for j, t in enumerate(TRIAD_CODES):
                rand_counts[i, j] = rc.get(t, 0)
        except Exception:
            rand_counts[i, :] = np.nan

    # Z-scores
    rand_mean = np.nanmean(rand_counts, axis=0)
    rand_std = np.nanstd(rand_counts, axis=0)
    rand_std[rand_std == 0] = 1
    z_scores = (real_vec - rand_mean) / rand_std

    print(f"  Motif Z-scores (top 5 overexpressed):")
    top_idx = np.argsort(z_scores)[::-1][:5]
    for i in top_idx:
        print(f"    {TRIAD_CODES[i]}: Z={z_scores[i]:+.1f}")

    # Motif concentration profile heatmap-style bar chart
    fig, ax = plt.subplots(figsize=(10, 4))
    colors = ["#d62728" if z > 2 else "#1f77b4" if z < -2 else "#aaaaaa" for z in z_scores]
    bars = ax.bar(range(len(TRIAD_CODES)), z_scores, color=colors, edgecolor="white")
    ax.axhline(y=0, color="black", lw=0.5)
    ax.axhline(y=2, color="red", ls="--", lw=0.8, alpha=0.5)
    ax.axhline(y=-2, color="red", ls="--", lw=0.8, alpha=0.5)
    ax.set_xticks(range(len(TRIAD_CODES)))
    ax.set_xticklabels(TRIAD_CODES, fontsize=7)
    ax.set_ylabel("Z-score")
    ax.set_title(f"3-node motif concentration profile — {name}\n(red = overexpressed, blue = underexpressed)")
    fig.savefig(OUT_DIR / f"motif_{name}.png", dpi=150)
    plt.close(fig)

    return {"z_scores": z_scores.tolist(), "motif_names": TRIAD_CODES}


def centrality_analysis(G: nx.DiGraph, name: str):
    """Node-level centrality measures and k-core decomposition."""
    n = G.number_of_nodes()

    # Degree centrality (normalized)
    deg_cent = nx.degree_centrality(G)

    # Betweenness centrality (sample up to 2000 nodes for speed)
    rng = np.random.default_rng(42)
    sample_nodes = rng.choice(list(G.nodes()), min(2000, n), replace=False).tolist()
    bet_cent = nx.betweenness_centrality(G, k=min(100, n), seed=42)

    # K-core decomposition (remove self-loops first)
    ug = G.to_undirected()
    ug.remove_edges_from(list(nx.selfloop_edges(ug)))
    try:
        core_numbers = nx.core_number(ug)
    except Exception:
        core_numbers = {}

    # PageRank
    pr = nx.pagerank(G, alpha=0.85)

    # Summary
    top_deg = sorted(deg_cent.items(), key=lambda x: x[1], reverse=True)[:10]
    top_bet = sorted(bet_cent.items(), key=lambda x: x[1], reverse=True)[:10]

    print(f"  Top-5 by degree centrality:")
    for node, val in top_deg[:5]:
        print(f"    {node}: {val:.4f}")
    print(f"  Top-5 by betweenness:")
    for node, val in top_bet[:5]:
        print(f"    {node}: {val:.4f}")

    # Max core
    if core_numbers:
        max_k = max(core_numbers.values())
        print(f"  Max k-core: {max_k}")

    # Plot centrality distributions
    fig, axes = plt.subplots(1, 3, figsize=(14, 4))
    for ax, data, xlabel in [
        (axes[0], list(deg_cent.values()), "Degree centrality"),
        (axes[1], list(bet_cent.values()), "Betweenness centrality"),
        (axes[2], list(pr.values()), "PageRank"),
    ]:
        ax.hist(np.log10([v for v in data if v > 0]), bins=40, alpha=0.7, edgecolor="black")
        ax.set_xlabel(f"log10({xlabel})")
        ax.set_ylabel("Count")
        ax.set_title(f"{xlabel} distribution — {name}")

    plt.tight_layout()
    fig.savefig(OUT_DIR / f"centrality_{name}.png", dpi=150)
    plt.close(fig)

    return {"top_deg": top_deg[:5], "top_bet": top_bet[:5]}


def run_all(G: nx.DiGraph, name: str):
    print(f"\n{'='*60}")
    print(f"MESO + MICRO ANALYSIS: {name}")
    print(f"{'='*60}")

    print("\n[Community Detection]")
    community_analysis(G, name)

    print("\n[Motif Analysis]")
    motif_analysis(G, name, n_rand=10, sample_scale=0.3)

    print("\n[Centrality + K-Core]")
    centrality_analysis(G, name)


if __name__ == "__main__":
    G = load_graph("D:/project/complex-networks-paper/data/subgraph_BENIGN.edgelist")
    run_all(G, "BENIGN")
