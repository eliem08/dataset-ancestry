"""Find out what licence a dataset or model folder actually carries, from its files rather than a label.

Reads LICENSE / COPYING / NOTICE files, `SPDX-License-Identifier:` lines, and the `license:` field of a
Hugging Face card's front matter (README.md). Licence texts are recognised by wording each one contains
(the MIT grant sentence, "Version 2.0, January 2004", a Creative Commons deed title, a Llama agreement
heading...). Every result quotes the evidence it rests on, so a person can check it.

It identifies the licence a text claims to be; it does not judge whether a modified licence still means the
same thing. Unrecognised texts are reported as unknown, never guessed.
"""

from __future__ import annotations

import os
import re

from .licenses import lookup

NAMES = re.compile(r"^(licen[cs]e|copying|notice|unlicense)([.-][\w.-]*)?$|^readme\.md$", re.I)
MAX_FILE = 512 * 1024

# (canonical id, phrase that must appear, optional phrase that must also appear); first match wins, so the
# more specific texts come first
TEXTS = [
    ("AGPL-3.0-only", "GNU AFFERO GENERAL PUBLIC LICENSE", "Version 3"),
    ("LGPL-3.0-only", "GNU LESSER GENERAL PUBLIC LICENSE", "Version 3"),
    ("LGPL-2.1-only", "GNU LESSER GENERAL PUBLIC LICENSE", "Version 2.1"),
    ("GPL-3.0-only", "GNU GENERAL PUBLIC LICENSE", "Version 3, 29 June 2007"),
    ("GPL-2.0-only", "GNU GENERAL PUBLIC LICENSE", "Version 2, June 1991"),
    ("MPL-2.0", "Mozilla Public License", "2.0"),
    ("EPL-2.0", "Eclipse Public License - v 2.0", None),
    ("Apache-2.0", "Apache License", "Version 2.0, January 2004"),
    ("Apache-2.0", "Licensed under the Apache License, Version 2.0", None),
    ("MIT", "Permission is hereby granted, free of charge, to any person obtaining a copy", None),
    ("BSD-3-Clause", "Redistribution and use in source and binary forms", "Neither the name of"),
    ("BSD-2-Clause", "Redistribution and use in source and binary forms", None),
    ("ISC", "distribute this software for any purpose with or without fee is hereby granted", None),
    ("PSF-2.0", "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2", None),
    ("Unlicense", "This is free and unencumbered software released into the public domain", None),
    ("CC0-1.0", "CC0 1.0 Universal", None),
    ("ODbL-1.0", "Open Database License", "ODbL"),
    ("PDDL-1.0", "Open Data Commons Public Domain Dedication and License", None),
    ("ODC-By-1.0", "Open Data Commons Attribution License", None),
    ("CDLA-Sharing-1.0", "Community Data License Agreement", "Sharing"),
    ("CDLA-Permissive-2.0", "Community Data License Agreement", "Permissive - Version 2.0"),
    ("CDLA-Permissive-1.0", "Community Data License Agreement", "Permissive"),
    ("Llama-4", "Llama 4 Community License", None),
    ("Llama-3.3", "Llama 3.3", "Community License"),
    ("Llama-3.2", "Llama 3.2", "Community License"),
    ("Llama-3.1", "Llama 3.1", "Community License"),
    ("Llama-3", "META LLAMA 3 COMMUNITY LICENSE", None),
    ("Llama-2", "LLAMA 2 COMMUNITY LICENSE", None),
    ("Gemma", "Gemma Terms of Use", None),
    ("CreativeML-OpenRAIL-M", "CreativeML Open RAIL-M", None),
    ("BigScience-OpenRAIL-M", "BigScience OpenRAIL-M", None),
    ("BigCode-OpenRAIL-M", "BigCode OpenRAIL-M", None),
]
CC_DEED = re.compile(
    r"Attribution(-NonCommercial)?(-ShareAlike|-NoDerivatives|-NoDerivs)?\s+(\d\.\d)\s+(International|Unported|Generic)",
    re.I,
)
SPDX = re.compile(r"SPDX-License-Identifier:\s*([A-Za-z0-9.+-]+)")
FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---", re.S)
CARD_LICENSE = re.compile(r"^license:\s*['\"]?([^'\"\n#]+)", re.M)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("–", "-").replace("—", "-"))


def identify(text: str, filename: str = "") -> tuple[str, str] | None:
    """(licence id, evidence) for one file's text, or None."""
    t = _norm(text)
    if filename.lower() == "readme.md":
        fm = FRONT_MATTER.match(text.lstrip("﻿"))
        m = CARD_LICENSE.search(fm.group(1)) if fm else None
        if m:
            found = lookup(m.group(1).strip())
            return (found[0] if found else m.group(1).strip()), f"card front matter: license: {m.group(1).strip()}"
        return None
    m = SPDX.search(t)
    if m:
        return m.group(1), f"SPDX-License-Identifier: {m.group(1)}"
    deed = CC_DEED.search(t)
    if deed and "Creative Commons" in t:
        parts = ["BY"] + (["NC"] if deed.group(1) else [])
        if deed.group(2):
            parts.append("SA" if "share" in deed.group(2).lower() else "ND")
        return f"CC-{'-'.join(parts)}-{deed.group(3)}", deed.group(0)
    low = t.lower()
    for lic, phrase, also in TEXTS:
        if phrase.lower() in low and (also is None or also.lower() in low):
            return lic, phrase + (f" ... {also}" if also else "")
    return None


def detect(path: str) -> list[dict]:
    """Every licence-bearing file under path (or path itself) with what it says."""
    files = []
    if os.path.isfile(path):
        files = [path]
    else:
        for root, dirs, names in os.walk(path):
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__"))
            files += [os.path.join(root, n) for n in sorted(names) if NAMES.match(n)]
    out = []
    for f in files:
        try:
            if os.path.getsize(f) > MAX_FILE:
                continue
            with open(f, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError:
            continue
        found = identify(text, os.path.basename(f))
        rel = os.path.relpath(f, path) if os.path.isdir(path) else os.path.basename(f)
        if found:
            out.append({"file": rel.replace("\\", "/"), "license": found[0], "evidence": found[1][:160]})
        elif not os.path.basename(f).lower().startswith("readme"):
            out.append({"file": rel.replace("\\", "/"), "license": None, "evidence": "text not recognised"})
    return out


def compare(declared: str, found: list[dict]) -> tuple[bool, str]:
    """Does the declared licence agree with what the files say?"""
    want = lookup(declared or "")
    seen = {f["license"] for f in found if f["license"]}
    if not seen:
        return False, "no licence text found to confirm it"
    norm = {(lookup(s) or (s,))[0] for s in seen}
    if want and want[0] in norm:
        return True, f"files confirm {want[0]}"
    return False, f"manifest says {declared!r} but the files say {', '.join(sorted(norm))}"
