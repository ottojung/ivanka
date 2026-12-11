"""Fail-closed external-acceptance vocabulary scanner for the public /bench/ site.

The benchmark website is a tool-neutral MiCall assembler comparison surface.
External Ivanka project acceptance is computed in private publisher modules and
never appears in a public file, schema, HTML attribute or rendered string.

The scanner intentionally matches word-bounded "gate" so the legitimate word
"aggregate" (used in mapping-diagnostic labels) is not a false positive.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from . import run_storage

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site/bench"

# Substring tokens catch inflections (qualify/qualified/qualification, ...).
# "gate" is word-bounded because "aggregate" is an ordinary statistical word.
TOKENS = (
    re.compile(r"qualif", re.IGNORECASE),
    re.compile(r"ineligib", re.IGNORECASE),
    re.compile(r"\bgates?\b", re.IGNORECASE),
    re.compile(r"px\s+candidate", re.IGNORECASE),
)
SECRET = re.compile(r"/workspace/|/home/|_R[12]_[0-9]{3}|"
                    r"\.fastq(?:\.gz)?|private[-_]sample|patient[-_](?:id|name)",
                    re.IGNORECASE)
TEXT_SUFFIXES = frozenset((".html", ".js", ".css", ".json", ".md"))


# Each ASCII token match necessarily contains these case-insensitive literals.
# The regular expressions remain authoritative for word boundaries, whitespace,
# and Unicode case folding.
ASCII_NEEDLES = (("qualif",), ("ineligib",), ("gate",), ("px", "candidate"))
SCAN_CHUNK = 1024 * 1024


def _possible_ascii_tokens(text):
    needles = {needle for group in ASCII_NEEDLES for needle in group}
    overlap = max(map(len, needles)) - 1
    # Lowercase a bounded overlapping window, not a second full snapshot.
    # Every required literal straddling a window boundary remains visible.
    missing = set(needles)
    for start in range(0, len(text), SCAN_CHUNK):
        chunk = text[start:start + SCAN_CHUNK + overlap].lower()
        missing = {needle for needle in missing if needle not in chunk}
        if not missing:
            break
    return [token for token, group in zip(TOKENS, ASCII_NEEDLES, strict=True)
            if not missing.intersection(group)]


def find_tokens(text):
    """Return every forbidden token found in a text blob, in stable order."""
    tokens = (_possible_ascii_tokens(text)
              if len(text) > SCAN_CHUNK and text.isascii() else TOKENS)
    return [token.pattern for token in tokens if token.search(text)]



def _json_fragments(value, depth, *, sort_keys=True):
    # Keep C-accelerated JSON encoding, but avoid encoding an entire report
    # at once. The split depth covers run/sample lists and their rows.
    if depth and isinstance(value, dict):
        # Sorting also preserves json.dumps(sort_keys=True)'s rejection of
        # incomparable keys; encoding these keys preserves JSON escaping.
        keys = sorted(value) if sort_keys else value
        yield json.dumps(dict.fromkeys(keys), sort_keys=sort_keys)
        for item in value.values():
            yield from _json_fragments(item, depth - 1, sort_keys=sort_keys)
    elif depth and isinstance(value, (list, tuple)):
        for item in value:
            yield from _json_fragments(item, depth - 1, sort_keys=sort_keys)
    else:
        yield json.dumps(value, sort_keys=sort_keys)


def contains_private_identifier(value):
    """Match the existing private-identifier regex on serialized JSON.

    Every alternative is confined to a string token: none can cross a
    quote, colon, comma, or bracket. Default JSON escaping is unchanged.
    Serialize bounded-depth fragments rather than a whole live report.
    A single unusually large subtree can still be a large fragment.
    """
    return any(SECRET.search(fragment)
               for fragment in _json_fragments(value, 4, sort_keys=False))


def find_object_tokens(value):
    """Scan the same JSON vocabulary without a whole-report serialization.

    Tokens cannot span JSON structural punctuation: each string is quoted,
    and none of the expressions crosses a quote, colon, comma or bracket.
    Keep the exact default JSON escaping and scan comma-separated fragments
    in batches. Only one fragment plus one bounded batch is needed at once.
    A large individual subtree can still exceed the batch target.
    """
    found = set()
    parts = []
    size = 0
    for fragment in _json_fragments(value, 4):
        if parts and size + len(fragment) + 1 > 4 * SCAN_CHUNK:
            found.update(find_tokens(",".join(parts)))
            parts.clear()
            size = 0
        parts.append(fragment)
        size += len(fragment) + 1
    if parts:
        found.update(find_tokens(",".join(parts)))
    return [token.pattern for token in TOKENS if token.pattern in found]

def scan_tree(site=SITE, *, include_browser=True):
    """Return {relative_path: [token, ...]} for every non-clean public file.

    ``include_browser=False`` restricts the scan to the JSON data published
    under ``data/``. The browser layer is owned by a separate worker; the
    full-tree form is the deployment gate once that layer lands.
    """
    source = Path(site)
    hits = {}
    paths = sorted(source.rglob("*")) if source.exists() else []
    for path in paths:
        compressed_runs = path == source / "data" / run_storage.COMPRESSED
        if not path.is_file() or (path.suffix.lower() not in TEXT_SUFFIXES and not compressed_runs):
            continue
        if not include_browser and "data" not in path.relative_to(source).parts:
            continue
        found = find_tokens(run_storage.read_bytes(source).decode("utf-8")
                            if compressed_runs else path.read_text(encoding="utf-8"))
        if found:
            hits[str(path.relative_to(source))] = found
    return hits


def scan_data_files(site=SITE):
    """Strict data-only entry point used by the publication regression test."""
    return scan_tree(site, include_browser=False)


def assert_clean(site=SITE, *, include_browser=False):
    """Raise if any public file still carries external acceptance vocabulary."""
    hits = scan_tree(site, include_browser=include_browser)
    if hits:
        detail = "; ".join(f"{name}: {','.join(tokens)}"
                           for name, tokens in hits.items())
        raise ValueError("external acceptance vocabulary in public site: " + detail)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=SITE)
    parser.add_argument("--data-only", action="store_true",
                        help="scan only published JSON data")
    args = parser.parse_args()
    hits = scan_tree(args.site, include_browser=not args.data_only)
    if hits:
        for name, tokens in hits.items():
            print("VOCABULARY", name, ",".join(tokens), file=sys.stderr)
        return 1
    print("PUBLIC_VOCABULARY_CLEAN", len(list(Path(args.site).rglob("*"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
