#!/usr/bin/env python3
"""Generate and freeze S-Syn, S-CaSiNo, S-H3 (twins + robustness), and scenarios/MANIFEST.sha256."""

from __future__ import annotations

from pathlib import Path

from a2a_dispute_bench.generators import (
    generate_s_casino,
    generate_s_h3_matched_twins,
    generate_s_h3_unpaired_robustness,
    generate_s_syn,
    write_jsonl,
    write_scenarios_manifest,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    scn_dir = REPO_ROOT / "scenarios"
    s_syn = generate_s_syn()
    write_jsonl(scn_dir / "s_syn.jsonl", s_syn)
    print(f"Wrote {len(s_syn)} S-Syn scenarios")

    s_casino = generate_s_casino(REPO_ROOT / "data" / "casino.json")
    write_jsonl(scn_dir / "s_casino.jsonl", s_casino)
    print(f"Wrote {len(s_casino)} S-CaSiNo profile scenarios")

    s_h3_twins = generate_s_h3_matched_twins()
    write_jsonl(scn_dir / "s_h3_twins.jsonl", s_h3_twins)
    print(f"Wrote {len(s_h3_twins)} S-H3 matched-twin records ({len(s_h3_twins) // 2} twin pairs)")

    s_h3_rob = generate_s_h3_unpaired_robustness()
    write_jsonl(scn_dir / "s_h3_robustness.jsonl", s_h3_rob)
    print(f"Wrote {len(s_h3_rob)} S-H3 unpaired robustness records")

    rel_files = [
        "data/casino.json",
        "scenarios/s_syn.jsonl",
        "scenarios/s_anl.jsonl",
        "scenarios/s_casino.jsonl",
        "scenarios/s_h3_twins.jsonl",
        "scenarios/s_h3_robustness.jsonl",
    ]
    manifest = write_scenarios_manifest(REPO_ROOT, rel_files)
    print(f"Wrote {manifest}:")
    print(manifest.read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    main()
