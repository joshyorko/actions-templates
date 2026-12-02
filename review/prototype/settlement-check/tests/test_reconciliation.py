import unittest

from reconciliation import MAX_INPUT_CHARS, MAX_ROWS, SAMPLE_LEDGER, SAMPLE_SETTLEMENT, compare


class SettlementTests(unittest.TestCase):
    def test_synthetic_closing_report(self):
        report = compare(SAMPLE_LEDGER, SAMPLE_SETTLEMENT)
        self.assertEqual(report.status, "needs_review")
        self.assertEqual(report.matched_count, 2)
        self.assertEqual((report.ledger_total_cents, report.settlement_total_cents, report.difference_cents),
                         (22750, 20600, -2150))
        self.assertEqual([(row.reference, row.kind, row.difference_cents) for row in report.exceptions],
                         [("INV-402", "amount_mismatch", -450), ("INV-403", "missing_from_settlement", -3500),
                          ("INV-405", "unexpected_in_settlement", 1800)])
        self.assertEqual(sum(row.difference_cents for row in report.exceptions), report.difference_cents)

    def test_api_requires_both_exports_or_neither(self):
        from actions import ActionError
        from settlement_actions import reconcile_settlement

        self.assertEqual(reconcile_settlement().difference_cents, -2150)
        with self.assertRaisesRegex(ActionError, "Supply both"):
            reconcile_settlement(ledger_csv=SAMPLE_LEDGER)
        with self.assertRaisesRegex(ActionError, "Supply both"):
            reconcile_settlement(settlement_csv=SAMPLE_SETTLEMENT)

    def test_balance_after_correction(self):
        report = compare(SAMPLE_LEDGER, SAMPLE_LEDGER)
        self.assertEqual((report.status, report.matched_count, report.exceptions), ("balanced", 4, []))

    def test_zero_net_can_still_have_exceptions(self):
        report = compare("reference,amount\nA,1.20", "reference,amount\nB,1.20")
        self.assertEqual((report.status, report.difference_cents), ("needs_review", 0))
        self.assertIsNone(report.exceptions[0].settlement_cents)
        self.assertIsNone(report.exceptions[1].ledger_cents)

    def test_duplicates_and_precision_errors_name_source_and_line(self):
        with self.assertRaisesRegex(ValueError, "Settlement line 3: duplicate reference"):
            compare(SAMPLE_LEDGER, "reference,amount\nA,1.23\nA,1.23")
        for value in ["1.009", "1e8", "nan", "$1.99"]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "Ledger line 2"):
                compare(f"reference,amount\nA,{value}", SAMPLE_SETTLEMENT)

    def test_export_limits_and_bad_csv(self):
        with self.assertRaisesRegex(ValueError, "characters"):
            compare("x" * (MAX_INPUT_CHARS + 1), SAMPLE_SETTLEMENT)
        with self.assertRaisesRegex(ValueError, "references"):
            compare("reference,amount\n" + "\n".join(f"k{i},0" for i in range(MAX_ROWS + 1)), SAMPLE_SETTLEMENT)
        with self.assertRaisesRegex(ValueError, "Ledger line 2: malformed CSV"):
            compare('reference,amount\n"unfinished', SAMPLE_SETTLEMENT)
        with self.assertRaisesRegex(ValueError, "Ledger line 1"):
            compare("id,amount\nA,1.23", SAMPLE_SETTLEMENT)

    def test_header_only_differs_from_missing_input(self):
        self.assertEqual(compare("reference,amount", "reference,amount").matched_count, 0)
        with self.assertRaisesRegex(ValueError, "Ledger line 1"):
            compare("", SAMPLE_SETTLEMENT)


if __name__ == "__main__":
    unittest.main()
