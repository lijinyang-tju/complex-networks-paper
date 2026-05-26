"""Build IP-IP directed graphs from NF-CICIDS2018 CSV.

Handles chunked reading for large files. Builds per-label graphs.
Usage: python src/graph_builder.py [--dataset CICIDS2018|CICIDS2017] [--labels Benign,DDoS,...]
"""
import argparse
import networkx as nx
import pandas as pd
from pathlib import Path
from collections import defaultdict

OUT_DIR = Path("D:/project/complex-networks-paper/data")

# --- Dataset configs ---
DATASETS = {
    "CICIDS2017": {
        "path": "D:/project/nids_mixed_cnn_xgb/data/CICIDS_Flow.parquet",
        "fmt": "parquet",
        "src_col": "source_ip",
        "dst_col": "destination_ip",
        "label_col": "attack_label",
        "label_map": {
            "DoS Hulk": "DoS", "DoS GoldenEye": "DoS",
            "DoS slowloris": "DoS", "DoS Slowhttptest": "DoS",
            "Web Attack �C Brute Force": "Web_Attack",
            "Web Attack �C XSS": "Web_Attack",
            "Web Attack �C Sql Injection": "Web_Attack",
        },
        "chunksize": None,  # parquet loads whole; 2.8M rows fits memory
    },
    "CICIDS2018": {
        "path": "D:/project/complex-networks-paper/data/raw/NF-CICIDS2018-v3.csv",
        "fmt": "csv",
        "src_col": "IPV4_SRC_ADDR",
        "dst_col": "IPV4_DST_ADDR",
        "label_col": "Attack",
        "chunksize": 2_000_000,
    },
}

MIN_FLOWS = 200


def build_graphs(df: pd.DataFrame, label_col: str, src_col: str, dst_col: str,
                 labels: list[str] | None = None) -> dict[str, nx.DiGraph]:
    """Build one DiGraph per label from a DataFrame chunk."""
    graphs: dict[str, nx.DiGraph] = {}
    targets = labels if labels else sorted(df[label_col].unique())
    for lbl in targets:
        graphs[lbl] = nx.DiGraph()
    grouped = df.groupby([src_col, dst_col, label_col])
    for (src, dst, lbl), grp in grouped:
        if lbl not in graphs:
            continue
        graphs[lbl].add_edge(src, dst, flow_count=len(grp))
    return graphs


def merge_graphs(acc: dict[str, nx.DiGraph], graphs: dict[str, nx.DiGraph]):
    """Merge chunk graphs into accumulator."""
    for lbl, g in graphs.items():
        for u, v, d in g.edges(data=True):
            if acc[lbl].has_edge(u, v):
                acc[lbl][u][v]["flow_count"] += d["flow_count"]
            else:
                acc[lbl].add_edge(u, v, flow_count=d["flow_count"])


def finalize_graphs(graphs: dict[str, nx.DiGraph]) -> dict[str, nx.DiGraph]:
    """Remove isolates from all graphs; drop empty graphs."""
    out = {}
    for lbl, g in graphs.items():
        g.remove_nodes_from(list(nx.isolates(g)))
        if g.number_of_edges() >= MIN_FLOWS:
            out[lbl] = g
    return out


def stats_table(graphs: dict[str, nx.DiGraph]):
    print(f"\n{'Label':<35} {'Flows':>12} {'Nodes':>10} {'Edges':>10}")
    print("-" * 70)
    for lbl, g in sorted(graphs.items(), key=lambda x: x[1].number_of_nodes(), reverse=True):
        flows = sum(d.get("flow_count", 1) for _, _, d in g.edges(data=True))
        print(f"{lbl:<35} {flows:>12,} {g.number_of_nodes():>10,} {g.number_of_edges():>10,}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="CICIDS2018", choices=["CICIDS2017", "CICIDS2018"])
    parser.add_argument("--labels", default=None, help="Comma-separated subset, or 'all'")
    args = parser.parse_args()

    cfg = DATASETS[args.dataset]
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    target_labels = None
    if args.labels and args.labels != "all":
        target_labels = [l.strip() for l in args.labels.split(",")]

    acc = defaultdict(nx.DiGraph)
    path = cfg["path"]

    if cfg["fmt"] == "csv":
        print(f"Reading {path} in chunks of {cfg['chunksize']:,}...")
        for ch in pd.read_csv(path, dtype={cfg["src_col"]: str, cfg["dst_col"]: str},
                              chunksize=cfg["chunksize"]):
            if "label_map" in cfg:
                ch[cfg["label_col"]] = ch[cfg["label_col"]].replace(cfg["label_map"])
            lbl_set = target_labels or sorted(ch[cfg["label_col"]].unique())
            graphs = build_graphs(ch, cfg["label_col"], cfg["src_col"], cfg["dst_col"], lbl_set)
            merge_graphs(acc, graphs)
    else:
        df = pd.read_parquet(path)
        df[cfg["src_col"]] = df[cfg["src_col"]].astype(str)
        df[cfg["dst_col"]] = df[cfg["dst_col"]].astype(str)
        if "label_map" in cfg:
            df[cfg["label_col"]] = df[cfg["label_col"]].replace(cfg["label_map"])
        lbl_set = target_labels or sorted(df[cfg["label_col"]].unique())
        graphs = build_graphs(df, cfg["label_col"], cfg["src_col"], cfg["dst_col"], lbl_set)
        merge_graphs(acc, graphs)

    acc = finalize_graphs(acc)
    stats_table(acc)

    for lbl, g in acc.items():
        safe = lbl.replace(" ", "_").replace("-", "_").replace("/", "_")
        out = OUT_DIR / f"subgraph_{safe}_{args.dataset}.edgelist"
        nx.write_edgelist(g, out, data=True)
        print(f"  Saved: {out.name}")

    print(f"\nDone. {len(acc)} graphs saved.")


if __name__ == "__main__":
    main()
