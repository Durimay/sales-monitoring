#!/usr/bin/env python3
"""
Select the most likely 'Zadávací dokumentace' (ZD) file from a SharePoint
attachments JSON list.

Usage:
    python select_zd.py [input.json]
    cat attachments.json | python select_zd.py

Output: valid JSON array with exactly one selected object.
"""

import json
import re
import sys
import unicodedata
from urllib.parse import unquote_plus


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

def normalize(text: str) -> str:
    """
    Iteratively URL-decode (handles double-encoding such as %252f),
    strip Unicode diacritics, then lowercase.
    Treats '+' as space (URL form-data convention used in SharePoint Ids).
    """
    decoded = text
    for _ in range(4):
        step = unquote_plus(decoded)
        if step == decoded:
            break
        decoded = step
    nfd = unicodedata.normalize('NFD', decoded)
    stripped = ''.join(c for c in nfd if unicodedata.category(c) != 'Mn')
    return stripped.lower()


def get_display(obj: dict) -> str:
    """Return the primary label to score (DisplayName → AbsoluteUri → Id)."""
    for key in ('DisplayName', 'AbsoluteUri', 'Id'):
        val = obj.get(key)
        if val:
            return str(val)
    return ''


def ext_of(name: str) -> str:
    """Return lowercased extension with dot, e.g. '.pdf', or '' if none."""
    n = normalize(name)
    if '.' in n:
        return '.' + n.rsplit('.', 1)[-1]
    return ''


def has_zd_token(norm: str) -> bool:
    """
    True when 'zd' appears as an isolated token (not part of a longer word).
    Matches: _ZD, -ZD, " ZD ", ZD., ZD_, (ZD), ZD at string start/end, etc.
    """
    return bool(re.search(r'(?<![a-z])zd(?![a-z])', norm))


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def score_file(obj: dict) -> int:
    name = get_display(obj)
    n = normalize(name)
    ext = ext_of(name)
    s = 0

    # ── A) Direct indicators ────────────────────────────────────────────────
    # +120  full phrase "zadavaci dokumentace"
    if re.search(r'zadavaci\s+dokumentace|zadaci\s+dokumentace', n):
        s += 120

    # +110  "zadavaci podminky" (also with underscore separator)
    if re.search(r'zadavaci[\s_]+podminky|zadaci[\s_]+podminky', n):
        s += 110

    # +100  standalone token ZD
    if has_zd_token(n):
        s += 100

    # +70   word "zadavaci" / "zadaci" (also as stem in inflected forms)
    if re.search(r'zadavaci|zadaci', n):
        s += 70

    # +50   word "dokumentace" / "tender" / "rfp"
    if re.search(r'dokumentace|tender|rfp', n):
        s += 50

    # ── B) Format preference ────────────────────────────────────────────────
    if ext == '.pdf':
        s += 20
    elif ext == '.docx':
        s += 10
    elif ext == '.doc':
        s += 5

    # ── C) Negative indicators ──────────────────────────────────────────────
    # -100  krycí list (any inflection: "krycího listu" etc.)
    if re.search(r'kryci\w*\s+list\w*', n):
        s -= 100

    # -80   pricing / budget documents
    if re.search(r'cenov\w*\s+tabulk\w*|kalkulace|rozpocet', n):
        s -= 80

    # -60   draft contract / contract
    if re.search(r'navrh\w*\s+smlouv\w*|smlouv\w+', n):
        s -= 60

    # -40   generic attachment (disadvantage, not elimination)
    if re.search(r'priloha', n):
        s -= 40

    return s


# ---------------------------------------------------------------------------
# Tie-breaking sort key
# ---------------------------------------------------------------------------

def _sort_key(item):
    obj, s = item
    n = normalize(get_display(obj))
    ext = ext_of(get_display(obj))
    fmt = 0 if ext == '.pdf' else (1 if ext == '.docx' else 2)
    lacks_zd = 0 if (has_zd_token(n) or re.search(r'zadavaci|zadaci', n)) else 1
    return (-s, fmt, lacks_zd)


# ---------------------------------------------------------------------------
# Main selection logic
# ---------------------------------------------------------------------------

def select_zd(files: list) -> list:
    if not files:
        return []

    scored = [(f, score_file(f)) for f in files]
    best_score = max(s for _, s in scored)

    # Fallback: no file scored positively
    if best_score <= 0:
        for f in files:
            if ext_of(get_display(f)) == '.pdf':
                return [f]
        for f in files:
            if ext_of(get_display(f)) == '.docx':
                return [f]
        return [files[0]]

    scored.sort(key=_sort_key)
    return [scored[0][0]]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding='utf-8') as fh:
            data = json.load(fh)
    else:
        data = json.load(sys.stdin)

    if not isinstance(data, list):
        raise ValueError('Input must be a JSON array.')

    result = select_zd(data)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
