from __future__ import annotations

import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

from factorio_server_manager.achievement_flags import AchievementFlagError, clear_achievement_flags


class AchievementFlagTests(unittest.TestCase):
    def make_save(self, path: Path, data: bytes, raw: bool = False) -> None:
        if raw:
            compressor = zlib.compressobj(wbits=-zlib.MAX_WBITS)
            payload = compressor.compress(data) + compressor.flush()
        else:
            payload = zlib.compress(data)
        with zipfile.ZipFile(path, "w") as archive:
            archive.comment = b"archive comment"
            archive.writestr("world/level.dat0", payload)
            archive.writestr("world/level.datmetadata", len(data).to_bytes(8, "little"))
            archive.writestr("world/control.lua", b"-- unchanged scenario")

    def test_used_command_confirmation_tick_and_other_data_are_preserved(self) -> None:
        for raw in (False, True):
            for flags in (b"\x01\x00\x01", b"\x00\x01\x01", b"\x01\x01\x01"):
                with self.subTest(raw=raw, flags=flags), tempfile.TemporaryDirectory() as directory:
                    save = Path(directory) / "world.zip"
                    tick = (6877454).to_bytes(8, "little")
                    before = b"prefix" + flags + tick + b"\xff" * 16 + b"PF" + b"suffix"
                    self.make_save(save, before, raw)
                    original = save.read_bytes()
                    result = clear_achievement_flags(save)
                    self.assertTrue(result.changed)
                    self.assertEqual(result.command_was_set, flags[0] == 1)
                    self.assertEqual(result.editor_was_set, flags[1] == 1)
                    self.assertEqual(result.backup_path.read_bytes(), original)
                    with zipfile.ZipFile(save) as archive:
                        self.assertIsNone(archive.testzip())
                        payload = archive.read("world/level.dat0")
                        after = zlib.decompress(payload, -zlib.MAX_WBITS if raw else zlib.MAX_WBITS)
                        expected = b"prefix\x00\x00\x01" + tick + b"\xff" * 16 + b"PFsuffix"
                        self.assertEqual(after, expected)
                        self.assertEqual(archive.read("world/control.lua"), b"-- unchanged scenario")
                        self.assertEqual(archive.read("world/level.datmetadata"), len(before).to_bytes(8, "little"))
                        self.assertEqual(archive.comment, b"archive comment")
                    fixed = save.read_bytes()
                    second = clear_achievement_flags(save)
                    self.assertFalse(second.changed)
                    self.assertIsNone(second.backup_path)
                    self.assertEqual(save.read_bytes(), fixed)

    def test_ambiguous_or_invalid_signatures_leave_original_untouched(self) -> None:
        valid = b"\x01\x00\x01" + (10).to_bytes(8, "little") + b"\xff" * 16 + b"PF"
        invalid = b"\x01\x00\x02" + (10).to_bytes(8, "little") + b"\xff" * 16 + b"PF"
        for data in (b"no signature", valid + b"padding" + valid, invalid):
            with self.subTest(data=data), tempfile.TemporaryDirectory() as directory:
                save = Path(directory) / "world.zip"
                self.make_save(save, data)
                before = save.read_bytes()
                with self.assertRaises(AchievementFlagError):
                    clear_achievement_flags(save)
                self.assertEqual(save.read_bytes(), before)
                self.assertEqual(list(Path(directory).iterdir()), [save])


if __name__ == "__main__":
    unittest.main()
