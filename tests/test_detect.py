"""Licence detection from files, and comparison with the manifest."""

import contextlib
import io
import json
import os
import pathlib
import tempfile
import unittest

from dataset_ancestry.__main__ import main
from dataset_ancestry.licdetect import compare, detect, identify

EX = pathlib.Path(__file__).resolve().parent.parent / "examples"


class IdentifyTests(unittest.TestCase):
    def test_texts(self):
        cases = {
            "Permission is hereby granted, free of charge, to any person obtaining a copy\nof this software": "MIT",
            "Apache License\n Version 2.0, January 2004\n http://www.apache.org/licenses/": "Apache-2.0",
            'Licensed under the Apache License, Version 2.0 (the "License");': "Apache-2.0",
            "Redistribution and use in source and binary forms ... 3. Neither the name of the copyright": "BSD-3-Clause",
            "Redistribution and use in source and binary forms, with or without modification": "BSD-2-Clause",
            "GNU GENERAL PUBLIC LICENSE\n Version 3, 29 June 2007": "GPL-3.0-only",
            "GNU GENERAL PUBLIC LICENSE\n Version 2, June 1991": "GPL-2.0-only",
            "GNU AFFERO GENERAL PUBLIC LICENSE Version 3, 19 November 2007": "AGPL-3.0-only",
            "GNU LESSER GENERAL PUBLIC LICENSE Version 2.1, February 1999": "LGPL-2.1-only",
            "Mozilla Public License Version 2.0": "MPL-2.0",
            "This is free and unencumbered software released into the public domain.": "Unlicense",
            "Creative Commons Legal Code\nCC0 1.0 Universal": "CC0-1.0",
            "Creative Commons Attribution-ShareAlike 4.0 International Public License": "CC-BY-SA-4.0",
            "Creative Commons Attribution-NonCommercial-NoDerivs 3.0 Unported": "CC-BY-NC-ND-3.0",
            "LLAMA 2 COMMUNITY LICENSE AGREEMENT\nLlama 2 Version Release Date: July 18, 2023": "Llama-2",
            "META LLAMA 3 COMMUNITY LICENSE AGREEMENT": "Llama-3",
            "LLAMA 3.1 COMMUNITY LICENSE AGREEMENT": "Llama-3.1",
            "Gemma Terms of Use\nLast modified: February 21, 2024": "Gemma",
            "Open Data Commons Open Database License (ODbL)": "ODbL-1.0",
            "Community Data License Agreement – Permissive – Version 2.0": "CDLA-Permissive-2.0",
            "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2": "PSF-2.0",
            "Permission to use, copy, modify, and distribute this software for any purpose with or without fee is "
            "hereby granted": "ISC",
            "/* SPDX-License-Identifier: BSD-3-Clause */": "BSD-3-Clause",
        }
        for text, want in cases.items():
            got = identify(text, "LICENSE")
            self.assertIsNotNone(got, text[:40])
            self.assertEqual(got[0], want, text[:40])
        self.assertIsNone(identify("All rights reserved. Do not copy.", "LICENSE"))

    def test_card_front_matter(self):
        self.assertEqual(identify("---\nlicense: apache-2.0\n---\n# Model", "README.md")[0], "Apache-2.0")
        self.assertIsNone(identify("# A readme without a card", "README.md"))


class FolderTests(unittest.TestCase):
    def test_example_folder_and_manifest(self):
        found = detect(str(EX / "academic-qa"))
        self.assertEqual({f["license"] for f in found}, {"CC-BY-NC-4.0"})
        self.assertEqual(compare("CC BY-NC 4.0", found), (True, "files confirm CC-BY-NC-4.0"))
        ok, why = compare("CC-BY-4.0", found)
        self.assertFalse(ok)
        self.assertIn("CC-BY-NC-4.0", why)
        self.assertEqual(compare("MIT", [])[0], False)

    def test_cli_flags_a_mislabelled_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = os.path.join(tmp, "m.json")
            doc = json.loads((EX / "ancestry.json").read_text(encoding="utf-8"))
            doc["datasets"]["academic-qa"]["license"] = "CC-BY-4.0"  # someone dropped the NC
            pathlib.Path(manifest).write_text(json.dumps(doc), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main(["detect", str(EX / "academic-qa"), "--manifest", manifest, "--dataset", "academic-qa"])
            self.assertEqual(code, 1)
            self.assertIn("MISMATCH", out.getvalue())
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["detect", str(EX / "academic-qa"), "--manifest", manifest]), 2)


if __name__ == "__main__":
    unittest.main()
