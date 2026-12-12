#!/usr/bin/env python3
"""Validate machine facts and the framebuffer base used by Rev B HDL."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FACTS_PATH = ROOT / "ref/juku-machine-facts.json"


def main() -> int:
    failures: list[str] = []
    checked: list[str] = []
    skipped: list[str] = []

    if not FACTS_PATH.exists():
        print("Shared-commons check failed:")
        print(f"- missing facts file: {FACTS_PATH.relative_to(ROOT)}")
        return 1
    try:
        facts = json.loads(FACTS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print("Shared-commons check failed:")
        print(f"- facts file is invalid JSON: {exc}")
        return 1

    # ---- (a) internal consistency of the facts file itself ----
    fb = facts.get("framebuffer", {})
    if fb.get("bytes") != fb.get("cols", 0) * fb.get("rows", 0):
        failures.append(
            f"framebuffer bytes ({fb.get('bytes')}) != cols*rows "
            f"({fb.get('cols')}*{fb.get('rows')})"
        )
    if int(str(fb.get("base_addr_hex", "0x0")), 16) != fb.get("base_addr"):
        failures.append("framebuffer base_addr and base_addr_hex disagree")
    for section in ("framebuffer", "io_ports", "pic_wiring", "timing", "memory_overlay_modes"):
        if section not in facts:
            failures.append(f"facts file missing required section: {section}")
        elif "provenance" not in facts[section]:
            failures.append(f"facts section {section!r} has no provenance")

    # ---- (b) consumers: rev B HDL must define the framebuffer base as the canonical
    # value. Check the FB_BASE localparam specifically (not every 0xD8xx address, which
    # legitimately appears as framebuffer-window addresses in card logic and TBs).
    revb_dir = ROOT / "spinoffs/minimal-vga/hdl/revb"
    if revb_dir.is_dir():
        base_hex = fb.get("base_addr_hex", "0xD800")[2:].upper()  # "D800"
        fb_base_re = re.compile(r"FB_BASE\s*=\s*16'h([0-9A-Fa-f]{4})")
        for vfile in sorted(revb_dir.glob("*.v")):
            vtext = vfile.read_text(encoding="utf-8", errors="replace")
            rel = str(vfile.relative_to(ROOT))
            checked.append(rel)
            for lit in fb_base_re.findall(vtext):
                if lit.upper() != base_hex:
                    failures.append(
                        f"{rel} defines FB_BASE=16'h{lit} != canonical 16'h{base_hex}"
                    )
    else:
        skipped.append(str(revb_dir.relative_to(ROOT)) + "/ (not created yet)")

    if failures:
        print("Shared-commons check failed:")
        for failure in failures:
            print(f"- {failure}")
        return 1

    print(
        f"Shared-commons consistent; facts OK; "
        f"checked {len(checked)} consumer(s); skipped {len(skipped)} not-yet-present."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
