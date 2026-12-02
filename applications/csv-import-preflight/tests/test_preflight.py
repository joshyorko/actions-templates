import unittest
from preflight import SAMPLE, inspect_csv


class TestPreflight(unittest.TestCase):
    def test_explains_all_conflicts(self):
        report = inspect_csv(SAMPLE, "order_id", ["customer"])
        self.assertEqual(report["rejected"], 4)
        self.assertEqual([x["line"] for x in report["exceptions"]], [2, 3, 4, 5])
        self.assertEqual(report["exceptions"][0]["issues"], ["Repeated order_id"])

    def test_corrected_multiline_export(self):
        report = inspect_csv('id,name\n1,"A\nB"\n2,C\n', "id", ["name"])
        self.assertEqual((report["ready"], report["exceptions"]), (2, []))

    def test_wrong_key(self):
        with self.assertRaisesRegex(ValueError, "missing from the header"):
            inspect_csv(SAMPLE, "invoice_id", [])
