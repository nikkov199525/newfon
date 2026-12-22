"""Exercise the NVDA speech sequence through to the text sent to Newfon."""
import ast
from pathlib import Path
from queue import Queue
import re
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

DRIVER = Path(__file__).resolve().parents[1] / "src/synthDrivers/newfon/__init__.py"
tree = ast.parse(DRIVER.read_text(encoding="utf-8-sig"))


class SpeechCommand:
	pass


class IndexCommand(SpeechCommand):
	def __init__(self, index):
		self.index = index


class CharacterModeCommand(SpeechCommand):
	def __init__(self, state):
		self.state = state


class BreakCommand(SpeechCommand):
	pass


def driver_class():
	methods = {
		"speak", "_queueText", "_speakTask", "_isCancelled", "_processText", "_encodeChunk",
		"_replaceCharacters", "_wordsSearch", "_singleLatinSearch", "_abbreviationSearch",
		"_letterAfterNumberSearch", "_brailleDotsSearch",
	}
	constants = {
		"DEFAULT_LANGUAGE", "EXTRA_LETTERS", "RE_WORDS", "RE_ABBREVIATIONS",
		"RE_CAP_ABBREVIATIONS", "RE_CAMEL_CASE", "RE_LETTER_AFTER_NUMBER", "RE_SINGLE_LATIN",
		"RE_BRAILLE_PATTERNS", "SINGLE_CHARACTER_TRANSLATION_DICT",
		"MIN_FIRST_SOURCE_SEGMENT_CHARS", "FIRST_SOURCE_SEGMENT_CHARS",
		"MIN_SOURCE_SEGMENT_CHARS", "MAX_SOURCE_SEGMENT_CHARS",
	}
	selected = []
	for node in tree.body:
		if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in constants for t in node.targets):
			selected.append(node)
		elif isinstance(node, ast.FunctionDef) and node.name == "_sourceSegments":
			selected.append(node)
		elif isinstance(node, ast.ClassDef) and node.name == "SpeechTask":
			selected.append(node)
		elif isinstance(node, ast.ClassDef) and node.name == "SynthDriver":
			body = [method for method in node.body if isinstance(method, ast.FunctionDef) and method.name in methods]
			selected.append(ast.ClassDef(name="SynthDriver", bases=[], keywords=[], body=body, decorator_list=[]))
	env = dict(re=re, PROSODY_COMMANDS=(), SpeechCommand=SpeechCommand, IndexCommand=IndexCommand,
	           CharacterModeCommand=CharacterModeCommand, BreakCommand=BreakCommand, log=Mock(),
	           byref=lambda config: config)
	module = ast.fix_missing_locations(ast.Module(body=selected, type_ignores=[]))
	exec(compile(module, str(DRIVER), "exec"), env)
	return env["SynthDriver"]


class CharacterMode(unittest.TestCase):
	def setUp(self):
		self.driver = driver_class()()
		self.messages = []
		self.queue = Queue()
		state = {
			"generation": SimpleNamespace(value=0), "language": "ru", "useRulex": False,
			"singleCharacters": {"в": "вэ", "с": "эс"}, "characters": {},
			"unreadableCharacters": frozenset(), "task_queue": self.queue,
			"audio_callback": SimpleNamespace(), "tts": None, "config": None,
			"newfon_lib": SimpleNamespace(tts_speak=self.capture_text),
		}
		for name, value in state.items():
			setattr(self.driver, "_SynthDriver__" + name, value)
		self.driver._indexTask = lambda generation, index: self.messages.append(index)
		self.driver._doneSpeakingTask = Mock()

	def capture_text(self, tts, config, data):
		self.messages.append(data.decode("koi8-r"))

	def speak(self, sequence):
		self.driver.speak(sequence)
		while not self.queue.empty():
			self.queue.get_nowait()()
		return self.messages

	def test_preposition_before_say_all_line_callback(self):
		for preposition, rest in (("В", "лесу тихо."), ("С", "утра шёл дождь.")):
			with self.subTest(preposition=preposition):
				self.messages.clear()
				self.assertEqual(
					self.speak([preposition + "  ", IndexCommand(1), rest + "  ", IndexCommand(2)]),
					[preposition, 1, rest, 2],
				)

	def test_explicit_character_mode_between_text(self):
		self.assertEqual(
			self.speak(["до  ", CharacterModeCommand(True), "В", IndexCommand(1), "С", "В",
			            CharacterModeCommand(False), "после  "]),
			["до", "вэ", 1, "эс вэ", "после"],
		)

	def test_standalone_letter_without_character_mode(self):
		self.assertEqual(self.speak(["С  ", IndexCommand(1)]), ["эс", 1])

	def test_prepositions_in_a_single_text_chunk(self):
		text = "Зима. В лесу тихо. С утра шёл дождь."
		self.assertEqual(self.speak([text, IndexCommand(1)]), [text, 1])


if __name__ == "__main__":
	unittest.main()
