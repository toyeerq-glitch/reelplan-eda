"""Offline acceptance checks against the four actual Pro read-backs and damaged copies."""

import shutil
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "hardware"))
import docio
import verify as v


def saved(order="GV", layout=False):
    folder = BASE / ("draft-evidence" if layout else "evidence") / order
    return v.load(folder / "readback.json")


class Hardware(unittest.TestCase):
    def test_fresh_offline_evidence(self):
        for order in ("GV", "VG"):
            for layout in (True, False):
                with self.subTest(order=order, layout=layout):
                    root = BASE / ("layouts" if layout else "templates") / order
                    folder = BASE / ("draft-evidence" if layout else "evidence") / order
                    data = saved(order, layout)
                    report = v.load(folder / "report.json")
                    self.assertEqual(v.fingerprints(root), report["sourceSHA256"])
                    self.assertEqual(v.check_connectivity(data, order, layout), 30)
                    self.assertEqual(v.check_pads(data["padInfo"], order), 58)
                    self.assertEqual(report["ratlines"], 24 if layout else 0)
                    dims = v.shape_checks(root, order, layout)
                    self.assertEqual(
                        dims["traces"], 0 if layout else 53 if order == "GV" else 54
                    )
                    self.assertEqual(
                        v.check_tables(
                            (folder / "bom.tsv").read_bytes(),
                            (folder / "pnp.tsv").read_bytes(),
                            order,
                        ),
                        7,
                    )
                    self.assertFalse(
                        report["releaseAuthorized"] or report["hardwareTested"]
                    )

    def test_inverted_supply_is_not_a_drc_error(self):
        data = saved()
        self.assertEqual(data["pcbDrc"], [])
        with self.assertRaisesRegex(ValueError, "J1"):
            v.check_connectivity(data, "VG", False)
        with self.assertRaisesRegex(ValueError, "J1.1"):
            v.check_pads(data["padInfo"], "VG")

    def test_two_agreeing_netlists_still_have_to_match_spec(self):
        for field, new in (("value", "47k"), ("sku", "OTHER")):
            data = saved()
            for key in ("pcbNet", "schNet"):
                data[key]["R1"][field] = new
            with self.assertRaisesRegex(ValueError, "R1"):
                v.check_connectivity(data, "GV", False)
        data = saved()
        for k in ("pcbNet", "schNet"):
            data[k]["U1"]["pins"]["40"] = "3V3"
        with self.assertRaisesRegex(ValueError, "U1.40"):
            v.check_connectivity(data, "GV", False)

    def test_swapped_pad_hole_geometry_and_signal(self):
        for field, new in (
            (0, "2"),
            (1, 1990),
            (2, 0),
            (3, "3V3"),
            (4, ["ELLIPSE", 68, 68]),
            (5, ["ROUND", 33]),
            (6, 1),
            (7, 180),
        ):
            data = saved()["padInfo"]
            data["J1"][0][field] = new
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "J1"):
                v.check_pads(data, "GV")

    def test_missing_fill_and_rule_failures(self):
        for key, value in (
            ("pours", []),
            ("copper", []),
            ("rat", {"total": 1}),
            ("schDrc", ["unresolved"]),
            ("pcbDrc", [1]),
        ):
            x = saved()
            x[key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                v.check_connectivity(x, "GV", False)
        with self.assertRaises(ValueError):
            v.check_connectivity(saved(layout=True), "GV", False)
        with self.assertRaises(ValueError):
            v.check_connectivity(saved(), "GV", True)

    def test_no_connect_loss_and_ambiguous_project(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "copy"
            shutil.copytree(BASE / "templates" / "GV", root)
            sch = next(root.rglob("*.esch2"))
            docs = docio.parse(sch)
            tag = next(
                b
                for h, b in docs[-1]
                if h["type"] == "ATTR"
                and b
                and b.get("key") == "NO_CONNECT"
                and b.get("value") == "yes"
            )
            tag["value"] = "no"
            docio.write(sch, docs)
            with self.assertRaisesRegex(ValueError, "28"):
                v.shape_checks(root, "GV", False)
            shutil.copyfile(sch, sch.with_name("extra.esch2"))
            with self.assertRaisesRegex(ValueError, ".esch2"):
                v.sources(root)

    def test_marker_is_decoded_top_left_first(self):
        rows = [[1904, 595, "L", 1928, 595], [2234, 265, "L", 2236, 265]]
        mask = v.decode_marks(rows)
        self.assertEqual(mask, (3 << 254) + 1)
        for bad in (
            [],
            rows + [rows[0]],
            [[1904, 595, "L", 1906, 594]],
            [[1905, 595, "L", 1906, 595]],
        ):
            with self.assertRaises(ValueError):
                v.decode_marks(bad)

    def test_every_display_page_checked_even_if_pixel_checksum_valid(self):
        def packed(image):
            return image + zlib.adler32(image).to_bytes(4, "little")

        page = bytearray(1024)
        page[2] = 1
        frame = packed(bytes(page))
        ident = "abcdef123456"
        good = b"EDK1abcdef12" + frame * 12
        mask = 1 << 255
        v.check_skin(good, ident, mask)
        for bad in (
            good[:-1],
            good + b"\0",
            b"XXXX" + good[4:],
            good[:-1028] + packed(bytes(1024)),
            good[:-1] + bytes([good[-1] ^ 1]),
        ):
            with self.assertRaises(ValueError):
                v.check_skin(bad, ident, mask)
        with self.assertRaises(ValueError):
            v.check_skin(good, "888888881212", mask)
