#!/usr/bin/env python3
# XANA: 12-07-2026 Test migration output publication and retry (ChatGPT)
"""Exercise migration output failures with real files in temporary directories."""

from contextlib import contextmanager
import io
# XANA: 12-08-2026 Exercise out-directory aliases of the input leader XML (ChatGPT)
import os
# XANA: 12-08-2026 Exercise out-directory aliases of the input leader XML (ChatGPT)
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from check_migration_comments import LEADERS
from SplitLeaderPersonalities import convert, write_outputs


SCRIPT = Path(__file__).resolve().parents[2] / "Tools" / "SplitLeaderPersonalities.py"
LEADER_FILE = "CIV4LeaderHeadInfos.xml"
PERSONALITY_FILE = "CIV4LeaderPersonalityInfos.xml"


class MigrationOutput(unittest.TestCase):
    # XANA: 12-08-2026 Preserve the encoding declaration in the personality export (ChatGPT)
    def test_cli_preserves_encoding_declaration_across_line_layouts(self):
        text = LEADERS.replace("            <iBasePeaceWeight>",
                               "            <!-- Pr\u00e9f\u00e9rence de paix -->\n"
                               "            <iBasePeaceWeight>")
        for layout, declaration, separator, newline in (
            ("single line", '<?xml version="1.0" encoding="ISO-8859-1"?>', "\n", "\n"),
            ("multiline CRLF", '<?xml version="1.0"\n    encoding="ISO-8859-1"?>', "\n", "\r\n"),
            ("same line as root", '<?xml version="1.0" encoding="ISO-8859-1"?>', "", "\n"),
        ):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as directory:
                source = Path(directory, "source.xml")
                out = Path(directory, "export")
                out.mkdir()
                original = (declaration + separator + text).replace("\n", newline).encode("latin-1")
                source.write_bytes(original)
                ET.parse(source)

                command = [sys.executable, "-X", "faulthandler", str(SCRIPT),
                           str(source), "--out-dir", str(out)]
                converted = subprocess.run(command, capture_output=True, text=True)
                self.assertEqual(converted.returncode, 0, (command, converted.stderr))
                self.assertEqual(source.read_bytes(), original)
                self.assertEqual(ET.parse(out / LEADER_FILE).findtext(".//PersonalityType"),
                                 "LEADERPERSONALITY_REAL")
                personality = out / PERSONALITY_FILE
                expected_prefix = (declaration.replace("\n", newline) + newline).encode("latin-1")
                self.assertEqual(ET.parse(personality).findtext(".//iBasePeaceWeight"), "8")
                self.assertTrue(personality.read_bytes().startswith(expected_prefix))
                self.assertIn("Pr\u00e9f\u00e9rence de paix".encode("latin-1"), personality.read_bytes())
    # XANA: 12-08-2026 Preserve the encoding declaration in the personality export (ChatGPT)

    # XANA: 12-08-2026 Test in-place migration with a noncanonical input name (ChatGPT)
    def test_cli_migrates_selected_input_and_preserves_canonical_sibling(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory, "leaders-backup.xml")
            sibling = Path(directory, LEADER_FILE)
            source.write_text(LEADERS, encoding="latin-1")
            sibling.write_bytes(b"unrelated leader file")

            converted = subprocess.run([sys.executable, str(SCRIPT), source.name],
                                       cwd=directory, capture_output=True, text=True)
            self.assertEqual(converted.returncode, 0, converted.stderr)
            self.assertEqual(sibling.read_bytes(), b"unrelated leader file")
            self.assertEqual(ET.parse(source).findtext(".//PersonalityType"), "LEADERPERSONALITY_REAL")
            self.assertEqual(ET.parse(Path(directory, PERSONALITY_FILE)).findtext(".//Type"),
                             "LEADERPERSONALITY_REAL")
    # XANA: 12-08-2026 Test in-place migration with a noncanonical input name (ChatGPT)

    # XANA: 12-08-2026 Exercise out-directory aliases of the input leader XML (ChatGPT)
    def test_cli_rejects_export_paths_that_alias_the_input(self):
        for layout in ("same directory", "directory link", "file link", "hard link"):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory)
                source = folder / LEADER_FILE
                original = LEADERS.encode("latin-1")
                source.write_bytes(original)
                output = folder
                if layout == "directory link":
                    target = folder / "alias"
                    target.symlink_to(folder, target_is_directory=True)
                    output = target
                elif layout in ("file link", "hard link"):
                    output = folder / "export"
                    output.mkdir()
                    other = output / LEADER_FILE
                    if layout == "file link":
                        other.symlink_to(source)
                    else:
                        os.link(source, other)

                command = [sys.executable, str(SCRIPT), str(source), "--out-dir", str(output)]
                refused = subprocess.run(command, capture_output=True, text=True)
                self.assertNotEqual(refused.returncode, 0)
                self.assertIn("--out-dir would overwrite the input leader XML", refused.stderr)
                self.assertEqual(source.read_bytes(), original)
                self.assertTrue((output / LEADER_FILE).samefile(source))
                self.assertFalse((output / PERSONALITY_FILE).exists())
    # XANA: 12-08-2026 Exercise out-directory aliases of the input leader XML (ChatGPT)

    def test_cli_can_retry_after_obstructed_leader_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory, "source.xml")
            source.write_text(LEADERS, encoding="latin-1")
            output = Path(directory, "output")
            output.mkdir()
            leader = output / LEADER_FILE
            leader.mkdir()
            command = [sys.executable, str(SCRIPT), str(source), "--out-dir", str(output)]
            blocked = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(blocked.returncode, 0)
            self.assertIn(LEADER_FILE, blocked.stderr)
            self.assertEqual(list(output.iterdir()), [leader])
            self.assertEqual(source.read_text(encoding="latin-1"), LEADERS)

            leader.rmdir()
            retried = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(retried.returncode, 0, retried.stderr)
            self.assertEqual({p.name for p in output.iterdir()}, {LEADER_FILE, PERSONALITY_FILE})
            self.assertEqual(ET.parse(leader).findtext(".//PersonalityType"), "LEADERPERSONALITY_REAL")
            self.assertEqual(ET.parse(output / PERSONALITY_FILE).findtext(".//Type"),
                             "LEADERPERSONALITY_REAL")

    def test_failed_replace_removes_published_personality(self):
        leader_xml, pers_xml, _, _ = convert(LEADERS)
        with tempfile.TemporaryDirectory() as directory:
            leader = Path(directory, LEADER_FILE)
            pers = Path(directory, PERSONALITY_FILE)
            leader.write_text(LEADERS, encoding="latin-1")
            with patch("SplitLeaderPersonalities.os.replace", side_effect=PermissionError("replace denied")):
                with self.assertRaisesRegex(PermissionError, "replace denied"):
                    write_outputs(str(leader), leader_xml, str(pers), pers_xml)
            self.assertEqual(list(Path(directory).iterdir()), [leader])
            self.assertEqual(leader.read_text(encoding="latin-1"), LEADERS)

    def test_failed_personality_close_allows_retry(self):
        leader_xml, pers_xml, _, _ = convert(LEADERS)
        with tempfile.TemporaryDirectory() as directory:
            leader = Path(directory, LEADER_FILE)
            pers = Path(directory, PERSONALITY_FILE)
            leader.write_text(LEADERS, encoding="latin-1")
            open_file = io.open

            @contextmanager
            def fail_on_close(file):
                with file:
                    yield file
                raise OSError("personality close failed")

            def open_with_failed_close(path, mode, **kwargs):
                file = open_file(path, mode, **kwargs)
                if path == str(pers) and mode == "x":
                    return fail_on_close(file)
                return file

            with patch("SplitLeaderPersonalities.io.open", side_effect=open_with_failed_close):
                with self.assertRaisesRegex(OSError, "personality close failed"):
                    write_outputs(str(leader), leader_xml, str(pers), pers_xml)
            self.assertEqual(list(Path(directory).iterdir()), [leader])
            self.assertEqual(leader.read_text(encoding="latin-1"), LEADERS)
            write_outputs(str(leader), leader_xml, str(pers), pers_xml)
            self.assertEqual(ET.parse(pers).findtext(".//Type"), "LEADERPERSONALITY_REAL")

    def test_existing_and_concurrent_personalities_are_preserved(self):
        leader_xml, pers_xml, _, _ = convert(LEADERS)
        with tempfile.TemporaryDirectory() as directory:
            leader = Path(directory, LEADER_FILE)
            pers = Path(directory, PERSONALITY_FILE)
            leader.write_text(LEADERS, encoding="latin-1")
            pers.symlink_to("missing-personality.xml")
            with self.assertRaisesRegex(SystemExit, "already exists"):
                write_outputs(str(leader), leader_xml, str(pers), pers_xml)
            self.assertTrue(pers.is_symlink())
            self.assertFalse(pers.exists())
            pers.unlink()

            open_file = io.open

            def concurrent_publish(path, mode, **kwargs):
                if path == str(pers):
                    with open_file(path, "x", encoding="latin-1") as other:
                        other.write("other writer")
                return open_file(path, mode, **kwargs)

            with patch("SplitLeaderPersonalities.io.open", side_effect=concurrent_publish):
                with self.assertRaisesRegex(SystemExit, "already exists"):
                    write_outputs(str(leader), leader_xml, str(pers), pers_xml)
            self.assertEqual(leader.read_text(encoding="latin-1"), LEADERS)
            self.assertEqual(pers.read_text(encoding="latin-1"), "other writer")
            self.assertEqual({p.name for p in Path(directory).iterdir()}, {LEADER_FILE, PERSONALITY_FILE})

    def test_in_place_migration_keeps_leader_symlink_and_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            leader = Path(directory, LEADER_FILE)
            target = Path(directory, "leaders.xml")
            target.write_text(LEADERS, encoding="latin-1")
            target.chmod(0o640)
            leader.symlink_to(target.name)

            converted = subprocess.run([sys.executable, str(SCRIPT), str(leader)],
                                       capture_output=True, text=True)
            self.assertEqual(converted.returncode, 0, converted.stderr)
            self.assertTrue(leader.is_symlink())
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o640)
            self.assertEqual(ET.parse(target).findtext(".//PersonalityType"), "LEADERPERSONALITY_REAL")
            self.assertEqual({p.name for p in Path(directory).iterdir()},
                             {LEADER_FILE, PERSONALITY_FILE, "leaders.xml"})


if __name__ == "__main__":
    unittest.main()
# XANA: 12-07-2026 Test migration output publication and retry (ChatGPT)
