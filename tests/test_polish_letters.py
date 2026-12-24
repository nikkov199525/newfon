"""Check the Polish module's output without importing NVDA modules."""
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/synthDrivers/newfon"))
from languages import pl


def speak(text):
    return pl.process(text, "pl")


class PolishLetters(unittest.TestCase):
    def test_no_latin_reaches_the_core(self):
        sentence = "Jej mama mówi, że w domu Wojtek pojechał do Wrocławia, a chrząszcz brzmi w trzcinie. Quiz, video, xero."
        self.assertEqual(re.findall("[a-z]", speak(sentence), re.I), [])

    def test_letters_the_core_reads_differently(self):
        self.assertEqual(speak("jej"), "йэй")
        self.assertEqual(speak("woda"), "вода")
        self.assertEqual(speak("video"), "видэо")

    def test_final_nasal_e(self):
        self.assertEqual(speak("się"), "сьэ")
        self.assertEqual(speak("idę do domu"), "идэ до дому")
        self.assertEqual(speak("ręka"), "рэнка")
        self.assertEqual(speak("dębu"), "дэмбу")


if __name__ == "__main__":
    unittest.main()
