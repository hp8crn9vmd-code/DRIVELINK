"""Validate provisional protocol catalog and pinned evidence identity; no protocol I/O."""
import argparse
import json
import re
from pathlib import Path
from audit_tree_fetch import fetch_public_tree

ROOT = Path(__file__).resolve().parents[1]
SHA = re.compile(r"[0-9a-f]{40}")
EXPECTED = {
    "0x00018001": ("hu_protocol_version", ("majorVersion", "minorVersion"), {"E01","E06","E09","E16"}),
    "0x00010002": ("protocol_version_match", ("matchStatus",), {"E01","E07","E09","E16"}),
    "0x00018007": ("video_encoder_init", ("width","height","frameRate"), {"E01","E08","E16","E17","E19"}),
    "0x00010008": ("video_encoder_init_done", None, {"E01","E16","E17","E19"}),
    "0x00018009": ("video_encoder_start", None, {"E01","E16","E19"}),
    "0x0001800A": ("video_encoder_pause", None, {"E01","E16","E19"}),
    "0x0001800B": ("video_encoder_reset", None, {"E01","E16","E19"}),
    "0x0001800C": ("video_encoder_frame_rate_change", None, {"E01","E16","E19"}),
    "0x0001000D": ("video_encoder_frame_rate_change_done", None, {"E01","E16","E19"}),
}
IDS = set(EXPECTED)


def validate(sources, catalog):
    if (catalog.get("schema_version") != 1 or catalog.get("scope") != "reference-only"
            or catalog.get("device_verified") is not False or catalog.get("physical_gate") != "NOT_RUN"):
        raise ValueError("invalid catalog scope or physical claim")
    pins = {(r["repository"], r["sha"]): r for r in sources["references"]
            if r.get("visibility") == "public"}
    if (catalog["repository"], catalog["commit"]) != ("hp8crn9vmd-code/carlife", "f9522db31a5244b89a2f3f555b2e0ad882b48674") or (catalog["repository"], catalog["commit"]) not in pins:
        raise ValueError("unapproved primary reference")
    channels = catalog["channels"]
    if any(type(r["id"]) is not int for r in channels) or [(r["id"], r["name"]) for r in channels] != list(enumerate(
            ["command", "video", "media_audio", "tts", "vr", "touch_control"], 1)):
        raise ValueError("invalid channel inventory")
    evidence = {}
    seen = set()
    for e in catalog["evidence"]:
        key = (e["repository"], e["commit"], e["path"])
        if (not re.fullmatch(r"E[0-9]{2}", e["id"]) or e["id"] in evidence or key in seen
                or key[:2] not in pins or not SHA.fullmatch(e["blob"])
                or not e["path"] or e["path"].startswith("/") or ".." in e["path"].split("/")
                or not e["lines"] or not e["observation"]):
            raise ValueError("invalid evidence identity")
        evidence[e["id"]] = e
        seen.add(key)
    if set(evidence) != {f"E{i:02d}" for i in range(1,20)}:
        raise ValueError("incomplete reviewed evidence inventory")
    def references(row):
        ids = row["evidence"]
        if not ids or len(ids) != len(set(ids)) or any(i not in evidence for i in ids):
            raise ValueError("invalid evidence links")
    def fields(rows):
        if not rows or len({f["number"] for f in rows}) != len(rows) or len({f["name"] for f in rows}) != len(rows):
            raise ValueError("invalid field list")
        for f in rows:
            if (type(f["number"]) is not int or not 1 <= f["number"] <= 536870911
                    or 19000 <= f["number"] <= 19999 or f["type"] != "int32"
                    or f["required"] is not True or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", f["name"])):
                raise ValueError("invalid field")
    messages = catalog["messages"]
    if {m["id"] for m in messages} != IDS or len(messages) != len(IDS):
        raise ValueError("invalid message coverage")
    if len({m["name"] for m in messages}) != len(messages):
        raise ValueError("duplicate message name")
    for m in messages:
        references(m)
        name, expected_fields, required_evidence = EXPECTED[m["id"]]
        if m["name"] != name or not required_evidence.issubset(m["evidence"]):
            raise ValueError("message identity or evidence mismatch")
        if expected_fields is not None:
            if m["status"] != "SOURCE":
                raise ValueError("unexpected certainty")
            fields(m["fields"])
            if [(f["number"],f["name"]) for f in m["fields"]] != list(enumerate(expected_fields,1)):
                raise ValueError("field contract mismatch")
        elif m["status"] != "PARTIAL" or m["fields"] is not None:
            raise ValueError("invalid certainty or partial fields")
    schema = catalog["video_encoder_schema"]
    references(schema)
    if schema["name"] != "CarlifeVideoEncoderInfo" or not {"E08","E17","E19"}.issubset(schema["evidence"]):
        raise ValueError("video schema identity mismatch")
    fields(schema["fields"])
    if next(m for m in messages if m["id"] == "0x00018007")["fields"] != schema["fields"]:
        raise ValueError("inconsistent video request schema")
    return pins


def verify_tree(tree, records):
    if tree.get("truncated") is not False:
        raise ValueError("truncated tree")
    blobs = {e["path"]: e["sha"] for e in tree["tree"] if e["type"] == "blob"}
    for e in records:
        if blobs.get(e["path"]) != e["blob"]:
            raise ValueError("protocol evidence mismatch: " + e["path"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote", action="store_true")
    args = parser.parse_args()
    sources = json.loads((ROOT / "references/sources.json").read_text())
    catalog = json.loads((ROOT / "references/protocol-05-01.json").read_text())
    pins = validate(sources, catalog)
    if args.remote:
        for key in sorted({(e["repository"],e["commit"]) for e in catalog["evidence"]}):
            rows = [e for e in catalog["evidence"] if (e["repository"],e["commit"]) == key]
            verify_tree(fetch_public_tree(pins[key]), rows)
            print("Protocol evidence verified:", key[0], len(rows))
    print("Protocol reference catalog:", len(catalog["channels"]), "channels,", len(catalog["messages"]), "messages,", len(catalog["evidence"]), "evidence records; device NOT RUN")


if __name__ == "__main__":
    main()
