"""Phase 1A: Quick probe of auth.txt.gz — field format, result values, processing speed.

Does NOT build the full bipartite graph. Scans first --max-rows (default 1M) to:
1. Confirm column count and format
2. Discover all result/status field values
3. Estimate unique user, computer, edge growth rate
4. Check redteam user/computer coverage in auth
5. Measure processing speed

Then optionally: --full-scan to count unique users and computers from entire file.
"""

import argparse
import gzip
import sys
import time
from collections import Counter
from pathlib import Path


def parse_line(line: str) -> dict | None:
    """Parse one auth line. Returns dict or None if malformed."""
    parts = line.strip().split(",")
    if len(parts) < 9:
        return None
    return {
        "time": parts[0],
        "src_user": parts[1],
        "dst_user": parts[2],
        "src_comp": parts[3],
        "dst_comp": parts[4],
        "auth_type": parts[5],
        "logon_type": parts[6],
        "orientation": parts[7],
        "result": parts[8],
    }


def load_redteam_pairs(redteam_path: str) -> tuple[set, set, set]:
    """Load redteam: (user, dst_comp) pairs + user set + comp set."""
    pairs = set()
    users = set()
    comps = set()
    with gzip.open(redteam_path, "rt") as f:
        for line in f:
            parts = line.strip().split(",")
            if len(parts) >= 4:
                user = parts[1]  # user@domain
                dst = parts[3]   # dst_computer
                pairs.add((user, dst))
                users.add(user)
                comps.add(dst)
    return pairs, users, comps


def main():
    parser = argparse.ArgumentParser(description="Phase 1A: probe auth.txt.gz")
    parser.add_argument("--auth", default="D:/download_browser/auth.txt.gz")
    parser.add_argument("--redteam", default="D:/download_browser/redteam.txt.gz")
    parser.add_argument("--max-rows", type=int, default=1_000_000,
                        help="Max rows to scan in probe mode (default 1M)")
    parser.add_argument("--full-scan", action="store_true",
                        help="Full scan for unique user/computer counts")
    args = parser.parse_args()

    auth_path = Path(args.auth)
    if not auth_path.exists():
        print(f"ERROR: {auth_path} not found", file=sys.stderr)
        sys.exit(1)

    print(f"=== Phase 1A: Probe {auth_path.name} ===\n")

    # Load redteam first
    print("Loading redteam events...")
    rt_pairs, rt_users, rt_comps = load_redteam_pairs(args.redteam)
    print(f"  Redteam events: {len(rt_pairs)}")
    print(f"  Unique redteam users: {len(rt_users)}")
    print(f"  Unique redteam dst computers: {len(rt_comps)}")
    print()

    # Scan auth
    print(f"Scanning auth.txt.gz (max {args.max_rows:,} rows)...")
    t0 = time.time()

    result_counts: Counter = Counter()
    orientation_counts: Counter = Counter()
    auth_type_counts: Counter = Counter()
    logon_type_counts: Counter = Counter()
    result_orientation: Counter = Counter()  # cross-tab
    col_counts: Counter = Counter()
    total_rows = 0
    parse_failures = 0

    # Semantic checks
    same_user_count = 0
    diff_user_count = 0
    diff_user_pairs: Counter = Counter()
    prev_time = -1
    non_monotonic_count = 0
    non_monotonic_examples: list = []

    # Growing sets for estimates
    user_set: set = set()
    comp_set: set = set()
    edge_set: set = set()  # only if memory allows

    # Redteam tracking
    rt_users_seen: set = set()
    rt_comps_seen: set = set()
    rt_pairs_first_seen: dict = {}  # (user, dst) -> first_seen_time

    # Samples
    samples: list[dict] = []

    checkpoint_interval = max(100_000, args.max_rows // 10)

    with gzip.open(auth_path, "rt") as f:
        for line in f:
            total_rows += 1

            parsed = parse_line(line)
            if parsed is None:
                parse_failures += 1
                continue

            col_counts[len(line.strip().split(","))] += 1
            result_counts[parsed["result"]] += 1
            orientation_counts[parsed["orientation"]] += 1
            auth_type_counts[parsed["auth_type"]] += 1
            logon_type_counts[parsed["logon_type"]] += 1
            result_orientation[(parsed["result"], parsed["orientation"])] += 1

            # Semantic check 1: src_user vs dst_user
            src_user = parsed["src_user"]
            dst_user = parsed["dst_user"]
            if src_user == dst_user:
                same_user_count += 1
            else:
                diff_user_count += 1
                if diff_user_count <= 20:  # track only first 20 for sample
                    diff_user_pairs[(src_user, dst_user)] += 1

            # Semantic check 2: time ordering
            try:
                cur_time = int(parsed["time"])
            except ValueError:
                cur_time = prev_time
            if cur_time < prev_time:
                non_monotonic_count += 1
                if len(non_monotonic_examples) < 10:
                    non_monotonic_examples.append((total_rows, prev_time, cur_time))
            prev_time = cur_time

            if total_rows <= args.max_rows:
                user_set.add(parsed["src_user"])
                comp_set.add(parsed["dst_comp"])
                edge_set.add((parsed["src_user"], parsed["dst_comp"]))

                if parsed["src_user"] in rt_users:
                    rt_users_seen.add(parsed["src_user"])
                if parsed["dst_comp"] in rt_comps:
                    rt_comps_seen.add(parsed["dst_comp"])

                key = (parsed["src_user"], parsed["dst_comp"])
                if key in rt_pairs and key not in rt_pairs_first_seen:
                    rt_pairs_first_seen[key] = parsed["time"]

                if len(samples) < 10:
                    samples.append(parsed)

            if total_rows % checkpoint_interval == 0:
                elapsed = time.time() - t0
                rate = total_rows / elapsed if elapsed > 0 else 0
                print(f"  {total_rows:>12,} rows  |  {rate:,.0f} row/s  |  "
                      f"users={len(user_set):,}  comps={len(comp_set):,}  "
                      f"edges={len(edge_set):,}")

            if total_rows >= args.max_rows and not args.full_scan:
                break

    elapsed = time.time() - t0
    rate = total_rows / elapsed if elapsed > 0 else 0

    # Report
    print(f"\n=== Probe Results ({min(total_rows, args.max_rows):,} rows scanned) ===\n")
    print(f"Parse failures: {parse_failures}")
    print(f"Processing speed: {rate:,.0f} rows/s")
    if args.max_rows and total_rows >= args.max_rows and not args.full_scan:
        est_full_time = 1_050_000_000 / rate / 3600  # hours
        print(f"Estimated full scan (1.05B rows): {est_full_time:.1f} hours")
    print()

    print("Column counts found:")
    for ncols, count in sorted(col_counts.items()):
        print(f"  {ncols} columns: {count:,} rows")
    print()

    print("Result field values (top 20):")
    for val, count in result_counts.most_common(20):
        pct = count / total_rows * 100
        print(f"  [{val}]  {count:>12,}  ({pct:.2f}%)")
    print()

    print("Sample rows:")
    for i, s in enumerate(samples[:5]):
        print(f"  [{i}] time={s['time']}, src_user={s['src_user']}, "
              f"dst_user={s['dst_user']}, dst_comp={s['dst_comp']}, "
              f"result={s['result']}, orientation={s['orientation']}")
    print()

    # Semantic check 1: src_user == dst_user
    total_checked = same_user_count + diff_user_count
    print("=== Semantic Check 1: src_user vs dst_user ===")
    print(f"  src_user == dst_user: {same_user_count:,} ({same_user_count/max(1,total_checked)*100:.2f}%)")
    print(f"  src_user != dst_user: {diff_user_count:,} ({diff_user_count/max(1,total_checked)*100:.2f}%)")
    if diff_user_pairs:
        print(f"  Top mismatched (src_user, dst_user) pairs:")
        for (su, du), cnt in diff_user_pairs.most_common(10):
            print(f"    {su} -> {du}: {cnt}")
    print()

    # Semantic check 2: time ordering
    print("=== Semantic Check 2: Time Ordering ===")
    print(f"  Non-monotonic rows: {non_monotonic_count:,} ({non_monotonic_count/max(1,total_rows)*100:.4f}%)")
    if non_monotonic_count == 0:
        print("  File is strictly time-ordered. Stream seen-before is safe.")
    else:
        print(f"  File has {non_monotonic_count} out-of-order rows.")
        print(f"  First {len(non_monotonic_examples)} examples (row, prev_time, cur_time):")
        for ex in non_monotonic_examples[:5]:
            print(f"    row {ex[0]}: prev={ex[1]}, cur={ex[2]}")
    print()

    # Semantic check 3: orientation / logon_type / auth_type
    print("=== Semantic Check 3: Orientation / LogonType / AuthType ===")
    print(f"  Orientation distribution:")
    for val, cnt in orientation_counts.most_common(15):
        print(f"    [{val}] {cnt:>12,} ({cnt/max(1,total_rows)*100:.2f}%)")
    print(f"  LogonType distribution:")
    for val, cnt in logon_type_counts.most_common(15):
        print(f"    [{val}] {cnt:>12,} ({cnt/max(1,total_rows)*100:.2f}%)")
    print(f"  AuthType distribution:")
    for val, cnt in auth_type_counts.most_common(15):
        print(f"    [{val}] {cnt:>12,} ({cnt/max(1,total_rows)*100:.2f}%)")
    print(f"  Result x Orientation cross-tab (top 15):")
    for (res, ori), cnt in result_orientation.most_common(15):
        print(f"    [{res}] x [{ori}]: {cnt:>12,} ({cnt/max(1,total_rows)*100:.2f}%)")
    print()

    # Candidate graph filter counts
    success_rows = result_counts.get("Success", 0)
    logon_rows = sum(c for (r, o), c in result_orientation.items() if r == "Success" and o == "LogOn")
    print("=== Candidate Graph Filters ===")
    print(f"  All rows:              {total_rows:>12,}")
    print(f"  result=Success:        {success_rows:>12,} ({success_rows/max(1,total_rows)*100:.1f}%)")
    print(f"  Success + LogOn:       {logon_rows:>12,} ({logon_rows/max(1,total_rows)*100:.1f}%)")
    print()

    # Redteam coverage
    n_scanned = min(total_rows, args.max_rows)
    print("Redteam coverage (in scanned rows):")
    print(f"  Users seen:  {len(rt_users_seen)} / {len(rt_users)}  "
          f"({len(rt_users_seen)/max(1,len(rt_users))*100:.1f}%)")
    print(f"  Comps seen:  {len(rt_comps_seen)} / {len(rt_comps)}  "
          f"({len(rt_comps_seen)/max(1,len(rt_comps))*100:.1f}%)")
    print(f"  Pairs seen:  {len(rt_pairs_first_seen)} / {len(rt_pairs)}  "
          f"({len(rt_pairs_first_seen)/max(1,len(rt_pairs))*100:.1f}%)")
    print()

    # Edge growth estimate
    if edge_set:
        edge_unique_ratio = len(edge_set) / n_scanned if n_scanned > 0 else 0
        print(f"Unique edge ratio in sample: {edge_unique_ratio:.4f}")
        print(f"  Scanned: {n_scanned:,} rows -> {len(edge_set):,} unique edges")
        if edge_unique_ratio > 0:
            est_edges = 1_050_000_000 * edge_unique_ratio
            print(f"  Naive projection to 1.05B rows: ~{est_edges:,.0f} unique edges")

    print(f"\nUnique users in sample:  {len(user_set):,}")
    print(f"Unique dst_comps in sample: {len(comp_set):,}")

    # Full scan option
    if args.full_scan:
        print(f"\n=== Full Scan Summary ===")
        print(f"Total rows scanned: {total_rows:,}")
        print(f"Elapsed: {elapsed:.0f}s")

    print("\nDone.")


if __name__ == "__main__":
    main()
