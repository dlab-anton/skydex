"""Offline catalog contract tests. Run with python3 scripts/test_generate_catalog.py."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from generate_catalog import snapshot


class CatalogTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.csv = self.root / "findings/code/example/catalog.csv"
        self.csv.parent.mkdir(parents=True)
        self.path = self.root / "findings/example.md"
        self.meta = {"id": "example", "batch_count": 2, "reproduce": {
            "files": [{"path": "findings/code/example/catalog.csv"}],
        }}

    def export(self):
        self.path.write_text("---\n" + yaml.safe_dump(self.meta) + "---\n| Ignore | prose |\n")
        data = snapshot(self.root, "abc")
        header, body = data.split(b"\n", 1)
        manifest = json.loads(header)
        self.assertEqual(manifest["body_sha256"], hashlib.sha256(body).hexdigest())
        self.assertEqual(manifest["source_commit"], "abc")
        return manifest, *map(json.loads, body.splitlines())

    def test_shared_host_does_not_collapse_planets(self):
        self.csv.write_text(
            "label,tic,gaia_dr3_id,ra_deg,dec_deg\n"
            "TOI-4643 c,270355392,2518186196623435776,32.218051,4.306415\n"
            "TOI-4643 b,270355392,2518186196623435776,32.218051,4.306415\n"
        )
        manifest, finding, c, b = self.export()
        self.assertEqual(manifest["members"], 2)
        self.assertEqual(finding["member_coverage"], "indexed")
        self.assertEqual((c["name"], b["name"], b["row"]), ("TOI-4643 c", "TOI-4643 b", 2))
        self.assertEqual(b["related_identifiers"], ["TIC 270355392", "Gaia DR3 2518186196623435776"])
        self.assertEqual(b["related_identifiers"], c["related_identifiers"])
        self.assertEqual(b["identifiers"], [])
        self.assertEqual(b["ra_deg"], 32.218051)

    def test_aliases_optional_coordinates_and_withdrawal(self):
        self.csv.write_text('object_name,identifiers\n"Object, A",X; Y\nB,\n')
        self.meta.update(moving=True, status="withdrawn")
        _, _, a, b = self.export()
        self.assertEqual(a["identifiers"], ["X", "Y"])
        self.assertIsNone(b["ra_deg"])
        self.assertTrue(a["moving"] and a["withdrawn"])

    def test_no_partial_batches(self):
        for text, reason in [
            ("object_name\nA\n", "count_mismatch"),
            ("name,period\nA,1\nB,2\n", "unsupported_schema"),
            ("object_name,ra_deg,dec_deg\nA,0,0\nB,nan,5\n", "invalid_catalog"),
            ("object_name,object_name\nA,X\nB,Y\n", "invalid_catalog"),
            ("object_name\nA\nB,extra\n", "invalid_catalog"),
        ]:
            with self.subTest(text=text):
                self.csv.write_text(text)
                manifest, finding = self.export()
                self.assertEqual(finding["member_coverage"], reason)
                self.assertEqual(manifest["members"], 0)

    def test_unlisted_files_and_symlinks(self):
        self.csv.symlink_to(self.path)
        self.assertEqual(self.export()[1]["member_coverage"], "invalid_catalog")
        self.meta.pop("reproduce")
        self.meta.update(batch_count=344092, claim_type="null-result")
        self.assertEqual(self.export()[1]["member_coverage"], "no_catalog")

    def test_repeatable_untruncated_finding(self):
        ids = [f"TIC {i}" for i in range(30)]
        self.meta = {"id": "example", "identifiers": ids + [{"TIC": 123456}]}
        manifest, finding = self.export()
        self.assertEqual(finding["identifiers"], ids + ["TIC 123456"])
        self.assertIsNone(finding["member_coverage"])
        self.assertEqual((manifest, finding), self.export())

    def test_optional_metadata_does_not_break_other_findings(self):
        self.meta.update(reproduce="see article", coords={"ra_deg": 12})
        self.path.with_name("second.md").write_text("---\nid: second\n---\n")
        manifest, first, second = self.export()
        self.assertEqual(manifest["findings"], 2)
        self.assertTrue(first["invalid_position"])
        self.assertEqual(first["member_coverage"], "no_catalog")
        self.assertEqual(second["slug"], "second")


if __name__ == "__main__":
    unittest.main()
