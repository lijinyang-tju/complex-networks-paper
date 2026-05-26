"""Inspect Rocketgraph LANL parquet schema using pyarrow metadata only.

No data rows are loaded — safe for large files.
"""

import argparse
import os
import sys
from pathlib import Path

import pyarrow.parquet as pq


def format_size(n_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n_bytes < 1024:
            return f"{n_bytes:.1f} {unit}"
        n_bytes /= 1024
    return f"{n_bytes:.1f} TB"


def inspect_file(filepath: Path) -> dict:
    fsize = os.path.getsize(filepath)
    pf = pq.ParquetFile(filepath)
    meta = pf.metadata
    schema = pf.schema_arrow
    return {
        "filename": filepath.name,
        "size_bytes": fsize,
        "size_human": format_size(fsize),
        "num_rows": meta.num_rows,
        "num_row_groups": meta.num_row_groups,
        "columns": [f.name for f in schema],
        "schema": {f.name: str(f.type) for f in schema},
    }


def generate_report(results: list[dict], output_dir: Path) -> str:
    lines = [
        "# Rocketgraph LANL Parquet Schema Report",
        "",
        f"Data directory contains {len(results)} parquet files.",
        "",
        "## File Overview",
        "",
    ]

    for r in results:
        lines.append(f"### {r['filename']}")
        lines.append("")
        lines.append(f"- **Size**: {r['size_human']} ({r['size_bytes']:,} bytes)")
        lines.append(f"- **Rows**: {r['num_rows']:,}")
        lines.append(f"- **Row groups**: {r['num_row_groups']}")
        lines.append(f"- **Columns** ({len(r['columns'])}): {', '.join(r['columns'])}")
        lines.append("")
        lines.append("| # | Column | Type |")
        lines.append("|---|--------|------|")
        for i, (col, dtype) in enumerate(r["schema"].items()):
            lines.append(f"| {i} | `{col}` | `{dtype}` |")
        lines.append("")

    lines.append("---")
    lines.append(f"*Generated from {len(results)} files*")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Inspect Rocketgraph parquet schemas")
    parser.add_argument("--data-dir", default="lanl_rocketgraph")
    parser.add_argument("--output-dir", default="outputs")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    parquet_files = sorted(data_dir.glob("*.parquet"))
    if not parquet_files:
        print(f"ERROR: No .parquet files found in {data_dir}", file=sys.stderr)
        sys.exit(1)

    results = []
    for fp in parquet_files:
        print(f"Inspecting {fp.name} ... ", end="", flush=True)
        info = inspect_file(fp)
        print(
            f"{info['size_human']}, {info['num_rows']:,} rows, "
            f"{info['num_row_groups']} RGs"
        )
        results.append(info)

    report = generate_report(results, output_dir)
    report_path = output_dir / "rocketgraph_schema_report.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"\nReport written to {report_path}")


if __name__ == "__main__":
    main()
