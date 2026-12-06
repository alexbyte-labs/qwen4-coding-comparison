import unittest

from tinysheet import Sheet


class ExistingBehavior(unittest.TestCase):
    def setUp(self):
        self.s = Sheet()

    def test_number(self):
        self.s.set("A1", " 5 ")
        self.assertEqual(self.s.get("A1"), 5.0)

    def test_text(self):
        self.s.set("A1", "hello")
        self.assertEqual(self.s.get("A1"), "hello")

    def test_empty(self):
        self.assertIsNone(self.s.get("C7"))

    def test_precedence(self):
        self.s.set("A1", "=1+2*3-(4-6)/2")
        self.assertEqual(self.s.get("A1"), 8.0)

    def test_references(self):
        self.s.set("A1", "10")
        self.s.set("B1", "=a1*2+C9")
        self.assertEqual(self.s.get("b1"), 20.0)

    def test_update(self):
        self.s.set("A1", "1")
        self.s.set("A2", "=A1+1")
        self.s.set("A1", "41")
        self.assertEqual(self.s.get("A2"), 42.0)

    def test_raw_and_clear(self):
        self.s.set("A1", "=1+1")
        self.assertEqual(self.s.raw("A1"), "=1+1")
        self.s.set("A1", "")
        self.assertIsNone(self.s.raw("A1"))


if __name__ == "__main__":
    unittest.main()
