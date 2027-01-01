"""Splits the maker data for the home page. Run from quote-studio/: python3 tools/split/split_makers.py

web/manufacturers/makers-all.json stays the whole record (the server and the filter page read it). This writes:
  makers-list.json     every maker, with only the detail fields the list and its cards show (about, certs, staff, capacity)
  makers-details.json  each maker's full details, keyed by id, fetched only when a profile opens
"""
import json
from pathlib import Path

WEB = Path(__file__).resolve().parents[2] / "web" / "manufacturers"
LIST_DETAILS = ("about", "certs", "staff", "capacity")     # what a card and the list read (shared/maker-card.js)


def main():
    data = json.loads((WEB / "makers-all.json").read_text(encoding="utf-8"))
    makers = data["makers"]
    light, full = [], {}
    for m in makers:
        d = m.get("details") or {}
        full[str(m["id"])] = d
        row = {k: v for k, v in m.items() if k != "details"}
        row["details"] = {k: d[k] for k in LIST_DETAILS if k in d}
        light.append(row)
    base = {k: v for k, v in data.items() if k != "makers"}
    (WEB / "makers-list.json").write_text(json.dumps({**base, "makers": light}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (WEB / "makers-details.json").write_text(json.dumps(full, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"makers {len(makers)}: list {(WEB / 'makers-list.json').stat().st_size} bytes, details {(WEB / 'makers-details.json').stat().st_size} bytes")


if __name__ == "__main__":
    main()
