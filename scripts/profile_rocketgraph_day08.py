"""Lightweight row-group-level profiling of Day 08 nf and wls parquet files.

Accumulates unique-value sets and Counters incrementally across row groups.
Does NOT build a networkx graph.
"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq


def profile_nf(filepath: Path) -> dict:
    """Profile netflow parquet: device-level and edge-level statistics."""
    pf = pq.ParquetFile(filepath)
    n_rgs = pf.metadata.num_row_groups

    src_set: set = set()
    dst_set: set = set()
    edge_counter: Counter = Counter()
    self_loop_count = 0
    total_rows = 0

    for rg_idx in range(n_rgs):
        table = pf.read_row_group(rg_idx, columns=["src_device", "dst_device"])
        src_col = table.column("src_device").to_pylist()
        dst_col = table.column("dst_device").to_pylist()

        rg_src = set()
        rg_dst = set()
        for s, d in zip(src_col, dst_col):
            if s is None or d is None:
                continue
            rg_src.add(s)
            rg_dst.add(d)
            edge_counter[(s, d)] += 1
            if s == d:
                self_loop_count += 1
            total_rows += 1

        src_set.update(rg_src)
        dst_set.update(rg_dst)

        if (rg_idx + 1) % 2000 == 0:
            print(
                f"  nf RG {rg_idx + 1}/{n_rgs} | "
                f"rows={total_rows:,} src={len(src_set):,} dst={len(dst_set):,} "
                f"edges={len(edge_counter):,}"
            )

    overlap = src_set & dst_set
    overlap_ratio = len(overlap) / len(src_set | dst_set) if src_set or dst_set else 0

    top_src = edge_counter_sum_by_key(edge_counter, key_idx=0, top_n=20)
    top_dst = edge_counter_sum_by_key(edge_counter, key_idx=1, top_n=20)
    top_edges = edge_counter.most_common(20)

    return {
        "total_rows": total_rows,
        "unique_src_device": len(src_set),
        "unique_dst_device": len(dst_set),
        "unique_edges": len(edge_counter),
        "source_target_overlap": len(overlap),
        "source_target_overlap_ratio": round(overlap_ratio, 6),
        "self_loops": self_loop_count,
        "top_20_src_device": [
            {"device": k, "count": v} for k, v in top_src
        ],
        "top_20_dst_device": [
            {"device": k, "count": v} for k, v in top_dst
        ],
        "top_20_edges": [
            {"src": s, "dst": d, "count": c} for (s, d), c in top_edges
        ],
    }


def edge_counter_sum_by_key(counter: Counter, key_idx: int, top_n: int):
    """Aggregate edge counter by source (key_idx=0) or destination (key_idx=1)."""
    agg: Counter = Counter()
    for (s, d), cnt in counter.items():
        k = s if key_idx == 0 else d
        agg[k] += cnt
    return agg.most_common(top_n)


def profile_wls(filepath: Path) -> dict:
    """Profile Windows logon session parquet."""
    pf = pq.ParquetFile(filepath)
    n_rgs = pf.metadata.num_row_groups

    src_set: set = set()
    dst_set: set = set()
    edge_counter: Counter = Counter()
    self_loop_count = 0
    total_rows = 0

    # field distributions
    status_counter: Counter = Counter()
    failure_counter: Counter = Counter()
    logon_type_counter: Counter = Counter()

    # Check available columns
    schema_cols = [f.name for f in pf.schema_arrow]
    has_status = "status" in schema_cols
    has_failure_reason = "failure_reason" in schema_cols
    has_logon_type = "logon_type_description" in schema_cols

    for rg_idx in range(n_rgs):
        read_cols = ["src", "destination"]
        extra_cols = []
        if has_status:
            extra_cols.append("status")
        if has_failure_reason:
            extra_cols.append("failure_reason")
        if has_logon_type:
            extra_cols.append("logon_type_description")

        table = pf.read_row_group(rg_idx, columns=read_cols + extra_cols)

        src_col = table.column("src").to_pylist()
        dst_col = table.column("destination").to_pylist()

        status_col = (
            table.column("status").to_pylist() if has_status else [None] * len(src_col)
        )
        failure_col = (
            table.column("failure_reason").to_pylist()
            if has_failure_reason
            else [None] * len(src_col)
        )
        logon_col = (
            table.column("logon_type_description").to_pylist()
            if has_logon_type
            else [None] * len(src_col)
        )

        for i in range(len(src_col)):
            s, d = src_col[i], dst_col[i]
            if s is None or d is None:
                continue
            src_set.add(s)
            dst_set.add(d)
            edge_counter[(s, d)] += 1
            if s == d:
                self_loop_count += 1
            total_rows += 1

            if has_status and status_col[i]:
                status_counter[status_col[i]] += 1
            if has_failure_reason and failure_col[i]:
                failure_counter[failure_col[i]] += 1
            if has_logon_type and logon_col[i]:
                logon_type_counter[logon_col[i]] += 1

        if (rg_idx + 1) % 500 == 0:
            print(
                f"  wls RG {rg_idx + 1}/{n_rgs} | "
                f"rows={total_rows:,} src={len(src_set):,} dst={len(dst_set):,} "
                f"edges={len(edge_counter):,}"
            )

    overlap = src_set & dst_set
    overlap_ratio = len(overlap) / len(src_set | dst_set) if src_set or dst_set else 0

    top_src = edge_counter_sum_by_key(edge_counter, key_idx=0, top_n=20)
    top_dst = edge_counter_sum_by_key(edge_counter, key_idx=1, top_n=20)
    top_edges = edge_counter.most_common(20)

    result = {
        "total_rows": total_rows,
        "unique_src": len(src_set),
        "unique_dst": len(dst_set),
        "unique_edges": len(edge_counter),
        "source_target_overlap": len(overlap),
        "source_target_overlap_ratio": round(overlap_ratio, 6),
        "self_loops": self_loop_count,
        "top_20_src": [
            {"device": k, "count": v} for k, v in top_src
        ],
        "top_20_dst": [
            {"device": k, "count": v} for k, v in top_dst
        ],
        "top_20_edges": [
            {"src": s, "dst": d, "count": c} for (s, d), c in top_edges
        ],
    }

    if has_status:
        result["status_distribution"] = dict(status_counter.most_common(30))
    if has_failure_reason:
        result["failure_reason_distribution"] = dict(failure_counter.most_common(30))
    if has_logon_type:
        result["logon_type_distribution"] = dict(logon_type_counter.most_common(30))

    return result


def generate_markdown(nf: dict, wls: dict, day: str) -> str:
    def _kv_table(data: dict, prefix: str) -> list[str]:
        lines = []
        for k, v in data.items():
            if k.startswith("top_") or k.endswith("_distribution"):
                continue
            if isinstance(v, float):
                lines.append(f"| {prefix}.{k} | {v:.6f} |")
            elif isinstance(v, int):
                lines.append(f"| {prefix}.{k} | {v:,} |")
            else:
                lines.append(f"| {prefix}.{k} | {v} |")
        return lines

    lines = [
        f"# Rocketgraph Day {day} Profile",
        "",
        "## NetFlow (nf)",
        "",
        "| Metric | Value |",
        "|--------|-------|",
    ]
    lines += _kv_table(nf, "nf")
    lines.append("")
    lines.append("### Top 20 Source Devices (nf)")
    lines.append("")
    lines.append("| Rank | Device | Flows |")
    lines.append("|------|--------|-------|")
    for i, item in enumerate(nf.get("top_20_src_device", []), 1):
        lines.append(f"| {i} | `{item['device']}` | {item['count']:,} |")
    lines.append("")
    lines.append("### Top 20 Destination Devices (nf)")
    lines.append("")
    lines.append("| Rank | Device | Flows |")
    lines.append("|------|--------|-------|")
    for i, item in enumerate(nf.get("top_20_dst_device", []), 1):
        lines.append(f"| {i} | `{item['device']}` | {item['count']:,} |")
    lines.append("")
    lines.append("### Top 20 Edges (nf)")
    lines.append("")
    lines.append("| Rank | Source | Destination | Flows |")
    lines.append("|------|--------|-------------|-------|")
    for i, item in enumerate(nf.get("top_20_edges", []), 1):
        lines.append(f"| {i} | `{item['src']}` | `{item['dst']}` | {item['count']:,} |")
    lines.append("")
    lines.append("## Windows Logon Sessions (wls)")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|--------|-------|")
    lines += _kv_table(wls, "wls")
    lines.append("")

    for dist_name in ["status_distribution", "failure_reason_distribution", "logon_type_distribution"]:
        if dist_name in wls:
            lines.append(f"### {dist_name.replace('_', ' ').title()}")
            lines.append("")
            lines.append("| Value | Count |")
            lines.append("|-------|-------|")
            for val, cnt in wls[dist_name].items():
                lines.append(f"| `{val}` | {cnt:,} |")
            lines.append("")

    lines.append("---")
    lines.append(f"*Profile for Day {day}*")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="lanl_rocketgraph")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--day", default="08")
    parser.add_argument("--source", choices=["nf", "wls", "both"], default="both",
                        help="Which data source to profile (saves memory by running separately)")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    result = {}

    # Load existing partial result if available
    json_path = output_dir / f"rocketgraph_day{args.day}_profile.json"
    if json_path.exists() and args.source != "both":
        existing = json.loads(json_path.read_text(encoding="utf-8"))
        result.update(existing)

    if args.source in ("nf", "both"):
        nf_path = data_dir / f"nf_day-{args.day}.parquet"
        if not nf_path.exists():
            print(f"ERROR: {nf_path} not found", file=sys.stderr)
            sys.exit(1)
        print(f"=== Profiling nf_day-{args.day} ===")
        nf = profile_nf(nf_path)
        print(f"  Done: {nf['total_rows']:,} rows, {nf['unique_edges']:,} unique edges")
        result["nf"] = nf
        # save immediately to free memory
        json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  Partial JSON saved to {json_path}")
        del nf
        import gc; gc.collect()

    if args.source in ("wls", "both"):
        wls_path = data_dir / f"wls_day-{args.day}_2v.parquet"
        if not wls_path.exists():
            print(f"ERROR: {wls_path} not found", file=sys.stderr)
            sys.exit(1)
        print(f"\n=== Profiling wls_day-{args.day} ===")
        import gc; gc.collect()  # clean before wls
        wls = profile_wls(wls_path)
        print(f"  Done: {wls['total_rows']:,} rows, {wls['unique_edges']:,} unique edges")
        result["wls"] = wls
        del wls
        gc.collect()

    # Write final JSON
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nJSON written to {json_path}")

    # Write Markdown
    md = generate_markdown(result.get("nf", {}), result.get("wls", {}), args.day)
    md_path = output_dir / f"rocketgraph_day{args.day}_profile.md"
    md_path.write_text(md, encoding="utf-8")
    print(f"Markdown written to {md_path}")


if __name__ == "__main__":
    main()
