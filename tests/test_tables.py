from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reelplan.files import atomic_write, load_json, local_file, parse_json
from reelplan.tabular import number, population, read_table, refs_in, Row


class TableInput(unittest.TestCase):
    def test_utf16_line_numbers(self):
        head = "Quantity\tDesignator\tFootprint\tSupplier Part"
        data = head + '\r\r\n2\t"R1, R2"\tR0603\t001B\r\r\n\r\n1\tR3\tR0603\t01A'
        rows, evidence = read_table(data.encode("utf-16"), "bom")
        self.assertEqual([2, 4], [r.line for r in rows])
        self.assertEqual("001B", rows[0].get("Supplier Part"))
        self.assertEqual(["R1", "R2"], refs_in(rows[0].get("Designator"), True))
        self.assertEqual(2, evidence["extended_eol"])

    def test_strict_on_corrupt_input(self):
        header = b"Quantity,Designator,Footprint,Supplier Part"
        for data in (b"", b"\xff\xef", b"\x00", header + b",Qty", header + b",",
                     header + b"\n\"R1", header + b"\nR1,1,test", b"Designator,Qty"):
            with self.subTest(data=data), self.assertRaises(ValueError):
                read_table(data, "bom")
        for text in ["", "R1-R4", "R1,,R2", "R?", "R1~4", "R 2"]:
            with self.assertRaises(ValueError):
                refs_in(text, True)
        with self.assertRaises(ValueError):
            refs_in("R1,R2", False)

    def test_quoted_and_multiline_csv(self):
        raw = b'Qty,RefDes,Footprint,LCSC Part #,Note\n2,"C1,C2",0603,ABC,"x\ny"\n1,C3,0603,DEF,z\n'
        rows, evidence = read_table(raw, "bom")
        self.assertEqual([2, 4], [r.line for r in rows])
        self.assertEqual("C1,C2", rows[0].get("Designator"))
        self.assertEqual(2, evidence["rows"])

    def test_units_and_mount(self):
        self.assertEqual(-0.05, number("-.05 mm", mm=True))
        self.assertEqual(90.5, number("90.5°"))
        for value in ("NaN", "", "1e1000", "5mil", "nanmm", "+∞", "2,5mm"):
            with self.assertRaises(ValueError):
                number(value, mm=True)
        self.assertIsNone(population([]))
        self.assertFalse(population([Row(4, {"DNP": "Yes"})]))
        for fields in ({"DNP": ""}, {"DNP": "Yes", "Populate": "Y"}):
            with self.assertRaises(ValueError):
                population([Row(2, fields)])

    def test_evidence_files(self):
        for data in ['{"A":1,"A":2}', '{"x":NaN}', '[1e999]', r'"\udfff"']:
            with self.assertRaises(ValueError):
                parse_json(data)
        with TemporaryDirectory() as temp:
            base = Path(temp)
            atomic_write(base / "src/j.json", '{"单": "01"}')
            self.assertEqual({"单": "01"}, load_json(local_file(base, "src/j.json")))
            for fragment in ("../private", "/private", "c:/private", r"..\j", "src", "no-file"):
                with self.assertRaises(ValueError):
                    local_file(base, fragment)
