"""Emergency details must come from checked sources, not memory: --check warns otherwise.

Run: python3 -m unittest discover -s hike-kit/tests
"""
import datetime, os, sys, unittest

TOOLS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
sys.path.insert(0, TOOLS)
import build_docs as B  # noqa: E402

TODAY = datetime.date(2026, 12, 10)
SRC = ["https://www.nhs.uk/x"]


class EmergencyCheck(unittest.TestCase):
    def w(self, em):
        return B.emergency_check({"emergency": em}, TODAY)

    def test_checked_with_sources_is_fine(self):
        self.assertEqual(self.w({"hospital": "X", "checked": datetime.date(2026, 12, 1), "sources": SRC}), [])
        self.assertEqual(self.w({"hospital": "X", "checked": "2026-12-01", "sources": SRC}), [])

    def test_unchecked_or_unsourced_warns(self):
        self.assertIn("not verified", self.w({"hospital": "X"})[0])
        self.assertIn("not verified", self.w({"hospital": "X", "checked": "2026-12-01"})[0])

    def test_old_check_warns(self):
        self.assertIn("over 12 months", self.w({"hospital": "X", "checked": "2025-11-01", "sources": SRC})[0])

    def test_missing_hospital_warns(self):
        self.assertIn("empty", B.emergency_check({}, TODAY)[0])


if __name__ == "__main__":
    unittest.main()
