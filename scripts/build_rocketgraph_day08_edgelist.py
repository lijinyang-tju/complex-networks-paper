"""Build weighted edgelist CSV from Day 08 parquet using row-group chunking.

Within each row group, groupby (src, dst) and count, then accumulate globally.
Output: source,target,weight CSV.
No networkx graph built.
"""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq


def build_edgelist(
    filepath: Path,
    src_col: str,
    dst_col: str,
    output_path: Path,
    label: str,
) -> dict:
    pf = pq.ParquetFile(filepath)
    n_rgs = pf.metadata.num_row_groups

    global_counter: Counter = Counter()
    total_rows = 0
    skipped_nulls = 0
    self_loop_count = 0

    for rg_idx in range(n_rgs):
        table = pf.read_row_group(rg_idx, columns=[src_col, dst_col])
        src_list = table.column(src_col).to_pylist()
        dst_list = table.column(dst_col).to_pylist()

        # groupby within row group
        rg_counter: Counter = Counter()
        for s, d in zip(src_list, dst_list):
            if s is None or d is None:
                skipped_nulls += 1
                continue
            rg_counter[(s, d)] += 1
            if s == d:
                self_loop_count += 1
            total_rows += 1

        # accumulate to global
        global_counter.update(rg_counter)

        if (rg_idx + 1) % 2000 == 0:
            print(
                f"  [{label}] RG {rg_idx + 1}/{n_rgs} | "
                f"rows={total_rows:,} edges={len(global_counter):,}"
            )

    # Write edgelist CSV
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["source", "target", "weight"])
        for (s, d), w in global_counter.most_common():
            writer.writerow([s, d, w])

    print(
        f"  [{label}] Written {len(global_counter):,} edges to {output_path}"
    )

    return {
        "total_rows": total_rows,
        "skipped_nulls": skipped_nulls,
        "self_loops_included": self_loop_count,
        "unique_edges": len(global_counter),
        "total_weight": sum(global_counter.values()),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="lanl_rocketgraph")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--day", default="08")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    graph_dir = Path(args.output_dir) / "graphs"

    nf_path = data_dir / f"nf_day-{args.day}.parquet"
    wls_path = data_dir / f"wls_day-{args.day}_2v.parquet"

    for p in [nf_path, wls_path]:
        if not p.exists():
            print(f"ERROR: {p} not found", file=sys.stderr)
            sys.exit(1)

    print(f"=== Building nf edgelist (day {args.day}) ===")
    nf_info = build_edgelist(
        nf_path,
        src_col="src_device",
        dst_col="dst_device",
        output_path=graph_dir / f"rocketgraph_nf_day{args.day}_edgelist.csv",
        label="nf",
    )
    print(f"  nf: {nf_info}")

    print(f"\n=== Building wls edgelist (day {args.day}) ===")
    wls_info = build_edgelist(
        wls_path,
        src_col="src",
        dst_col="destination",
        output_path=graph_dir / f"rocketgraph_wls_day{args.day}_edgelist.csv",
        label="wls",
    )
    print(f"  wls: {wls_info}")

    print("\nDone.")


if __name__ == "__main__":
    main()
