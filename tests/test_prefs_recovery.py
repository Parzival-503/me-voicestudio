"""Settings recovery checks, also runnable with stdlib unittest offline."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from core import prefs


class PreferencesRecoveryTests(unittest.TestCase):
    def test_non_object_json_falls_back_and_can_be_replaced(self):
        for value in (["engine"], "engine", 42, True, [], None):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "prefs.json"
                path.write_text(json.dumps(value), encoding="utf-8")
                with patch.object(prefs, "_PREFS_PATH", str(path)):
                    self.assertEqual(prefs.get("tts_backend", "default"), "default")
                    prefs.set_("tts_backend", "chosen")
                    self.assertEqual(prefs.get("tts_backend"), "chosen")

    def test_valid_preferences_preserve_other_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "prefs.json"
            path.write_text('{"volume": 0, "enabled": false}', encoding="utf-8")
            with patch.object(prefs, "_PREFS_PATH", str(path)):
                prefs.set_("tts_backend", "chosen")
                self.assertEqual(prefs.get("volume"), 0)
                self.assertIs(prefs.get("enabled"), False)


if __name__ == "__main__":
    unittest.main()
