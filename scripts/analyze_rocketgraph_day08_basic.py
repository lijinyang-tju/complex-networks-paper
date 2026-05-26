"""Compute basic complex-network metrics on Day 08 edgelist CSVs.

Uses python-igraph (C core, low memory) for all graph operations.
Clustering and transitivity are skipped for large graphs.
"""

import argparse
import csv
import sys
import time
from pathlib import Path

import igraph as ig
import numpy as np


def load_edgelist_igraph(path: Path) -> ig.Graph:
    """Load weighted directed edgelist into igraph. Node names preserved as 'name' attr."""
    t0 = time.time()
    edges = []
    weights = []
    node_set: set = set()

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        next(reader)  # header
        for row in reader:
            node_set.add(row[0])
            node_set.add(row[1])
            edges.append((row[0], row[1]))
            weights.append(float(row[2]))

    n_nodes = len(node_set)
    n_edges = len(edges)
    print(f"  Parsed {n_nodes:,} nodes, {n_edges:,} edges in {time.time() - t0:.1f}s")

    # Build graph with string vertex names
    g = ig.Graph(directed=True)
    g.add_vertices(sorted(node_set))
    name_to_idx = {v: i for i, v in enumerate(g.vs["name"])}

    edge_list = [(name_to_idx[s], name_to_idx[d]) for s, d in edges]
    g.add_edges(edge_list)
    g.es["weight"] = weights

    del edges, weights, node_set, name_to_idx, edge_list
    print(f"  igraph built: {g.vcount():,} v, {g.ecount():,} e in {time.time() - t0:.1f}s")
    return g


def compute_all_metrics(g: ig.Graph, label: str) -> dict:
    """Compute all basic metrics on an igraph directed graph."""
    t0 = time.time()
    n = g.vcount()
    m = g.ecount()
    total_weight = int(sum(g.es["weight"]))

    sloop_count = sum(1 for e in g.es if e.source == e.target)
    self_loop_count = int(sloop_count)

    metrics = {
        "graph": label,
        "number_of_nodes": n,
        "number_of_edges": m,
        "total_weight": total_weight,
        "self_loop_count": self_loop_count,
    }

    # Density
    metrics["density"] = m / (n * (n - 1)) if n > 1 else 0.0

    # Binary degrees (unique neighbors)
    # For igraph, use mode-specific degrees
    out_deg = np.array(g.degree(mode="out"))
    in_deg = np.array(g.degree(mode="in"))
    total_deg = out_deg + in_deg

    nonzero_out = out_deg > 0
    nonzero_in = in_deg > 0
    source_only = int(np.sum(nonzero_out & ~nonzero_in))
    target_only = int(np.sum(~nonzero_out & nonzero_in))
    both = int(np.sum(nonzero_out & nonzero_in))

    metrics["source_only_node_ratio"] = source_only / n if n > 0 else 0.0
    metrics["target_only_node_ratio"] = target_only / n if n > 0 else 0.0
    metrics["source_target_overlap_ratio"] = both / n if n > 0 else 0.0

    if n > 0:
        metrics["mean_degree"] = float(np.mean(total_deg))
        metrics["median_degree"] = float(np.median(total_deg))
        metrics["max_degree"] = int(np.max(total_deg))
        metrics["p95_degree"] = float(np.percentile(total_deg, 95))
        metrics["p99_degree"] = float(np.percentile(total_deg, 99))
    else:
        for k in ["mean_degree", "median_degree", "max_degree", "p95_degree", "p99_degree"]:
            metrics[k] = 0.0

    leaf_count = int(np.sum(total_deg == 1))
    metrics["leaf_ratio"] = leaf_count / n if n > 0 else 0.0
    metrics["hub_dominance"] = metrics["max_degree"] / (n - 1) if n > 1 else 0.0

    sorted_deg = np.sort(total_deg)[::-1]
    top1_n = max(1, int(n * 0.01))
    top5_n = max(1, int(n * 0.05))
    total_deg_sum = np.sum(total_deg)
    metrics["top_1pct_nodes_edge_coverage"] = float(np.sum(sorted_deg[:top1_n]) / total_deg_sum) if total_deg_sum > 0 else 0.0
    metrics["top_5pct_nodes_edge_coverage"] = float(np.sum(sorted_deg[:top5_n]) / total_deg_sum) if total_deg_sum > 0 else 0.0

    # Reciprocity
    print(f"  [{label}] Computing reciprocity...")
    if m > 0:
        recip = g.reciprocity()
        metrics["reciprocity"] = float(recip)
    else:
        metrics["reciprocity"] = 0.0

    # WCC on undirected copy
    print(f"  [{label}] Computing WCC...")
    t_wcc = time.time()
    g_und = g.as_undirected()
    wcc = g_und.connected_components(mode="weak")
    metrics["weakly_connected_components_count"] = len(wcc)
    if wcc:
        metrics["largest_wcc_node_ratio"] = max(wcc.sizes()) / n if n > 0 else 0.0
    else:
        metrics["largest_wcc_node_ratio"] = 0.0
    print(f"    WCC done in {time.time() - t_wcc:.1f}s")

    # SCC
    print(f"  [{label}] Computing SCC...")
    t_scc = time.time()
    scc = g.connected_components(mode="strong")
    metrics["strongly_connected_components_count"] = len(scc)
    if scc:
        metrics["largest_scc_node_ratio"] = max(scc.sizes()) / n if n > 0 else 0.0
    else:
        metrics["largest_scc_node_ratio"] = 0.0
    print(f"    SCC done in {time.time() - t_scc:.1f}s: {len(scc):,} components")

    # k-core on undirected graph (igraph's k-core is correct C implementation)
    print(f"  [{label}] Computing k-core...")
    t_kc = time.time()
    coreness = g_und.coreness()
    max_k = max(coreness) if coreness else 0
    core_size = sum(1 for c in coreness if c == max_k)
    metrics["max_k_core"] = int(max_k)
    metrics["core_size_ratio"] = core_size / n if n > 0 else 0.0
    print(f"    k-core done in {time.time() - t_kc:.1f}s: max_k={max_k}")

    # Clustering — skip
    metrics["average_clustering"] = None
    metrics["transitivity"] = None
    metrics["clustering_note"] = "skipped (memory-constrained)"

    elapsed = time.time() - t0
    print(f"  [{label}] All metrics computed in {elapsed:.1f}s")
    return metrics


def generate_csv(all_metrics: list[dict], output_path: Path):
    keys = list(all_metrics[0].keys())
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(all_metrics)
    print(f"CSV written to {output_path}")


def generate_markdown(all_metrics: list[dict], output_path: Path, day: str):
    rows = [f"# Rocketgraph Day {day} Basic Network Metrics", ""]
    for m in all_metrics:
        rows.append(f"## {m['graph']}")
        rows.append("")
        rows.append("| Metric | Value |")
        rows.append("|--------|-------|")
        for k, v in m.items():
            if k == "graph":
                continue
            if v is None:
                rows.append(f"| {k} | N/A |")
            elif isinstance(v, float):
                if v != 0 and abs(v) < 0.0001:
                    rows.append(f"| {k} | {v:.2e} |")
                else:
                    rows.append(f"| {k} | {v:.6f} |")
            elif isinstance(v, int):
                rows.append(f"| {k} | {v:,} |")
            else:
                rows.append(f"| {k} | {v} |")
        rows.append("")
    rows.append("---")
    rows.append(f"*Metrics for Day {day}. Clustering skipped.*")
    output_path.write_text("\n".join(rows), encoding="utf-8")
    print(f"Markdown written to {output_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--graph-dir", default="outputs/graphs")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--day", default="08")
    args = parser.parse_args()

    graph_dir = Path(args.graph_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    nf_el = graph_dir / f"rocketgraph_nf_day{args.day}_edgelist.csv"
    wls_el = graph_dir / f"rocketgraph_wls_day{args.day}_edgelist.csv"

    all_metrics = []

    for el_path, label in [(nf_el, "nf"), (wls_el, "wls")]:
        if not el_path.exists():
            print(f"ERROR: {el_path} not found", file=sys.stderr)
            continue
        try:
            print(f"\n=== [{label}] Loading edgelist ===")
            g = load_edgelist_igraph(el_path)
            metrics = compute_all_metrics(g, label)
            all_metrics.append(metrics)
        except MemoryError:
            print(f"  [{label}] OOM", file=sys.stderr)
        except Exception as e:
            print(f"  [{label}] Error: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()

    if not all_metrics:
        print("ERROR: No metrics computed", file=sys.stderr)
        sys.exit(1)

    csv_path = output_dir / f"rocketgraph_day{args.day}_basic_metrics.csv"
    generate_csv(all_metrics, csv_path)

    md_path = output_dir / f"rocketgraph_day{args.day}_basic_metrics.md"
    generate_markdown(all_metrics, md_path, args.day)


if __name__ == "__main__":
    main()
