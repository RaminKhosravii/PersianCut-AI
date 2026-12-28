import unittest
from unittest.mock import patch
from app.engine.ffmpeg.probe import _fraction, _integer

class FFmpegParsingTests(unittest.TestCase):
    def test_fraction_parsing(self):
        self.assertEqual(_fraction("30000/1001").numerator, 30000)
        self.assertIsNone(_fraction("N/A"))
    def test_integer_parsing(self):
        self.assertEqual(_integer("1920"), 1920)
        self.assertIsNone(_integer("N/A"))

if __name__ == "__main__": unittest.main()
