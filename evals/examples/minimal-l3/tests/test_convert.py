import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import convert  # noqa: E402


class ConvertTest(unittest.TestCase):
    def test_celsius_to_fahrenheit(self):
        # req: 3d4db5
        self.assertEqual(convert.celsius_to_fahrenheit(100), 212)

    def test_fahrenheit_to_celsius(self):
        # req: 9680ee
        self.assertEqual(convert.fahrenheit_to_celsius(212), 100)

    def test_fahrenheit_to_kelvin(self):
        # req: ba46cb
        self.assertAlmostEqual(convert.fahrenheit_to_kelvin(32), 273.15)
