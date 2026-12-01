import contextlib
import datetime
import io
import re
import tempfile
import unittest
from pathlib import Path

import main
from app import __version__, __version_date__


class VersionTests(unittest.TestCase):
    def test_version_and_date(self):
        self.assertRegex(__version__, r"^\d+\.\d+$")
        datetime.date.fromisoformat(__version_date__)                 # a real date

    def test_version_option(self):
        for option in ("--version", "-V"):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as ctx:
                main.main([option])
            self.assertEqual(ctx.exception.code, 0)
            self.assertTrue(re.fullmatch(r"LakeMark \S+ \(\d{1,2} \w+ \d{4}\)\n", out.getvalue()),
                            out.getvalue())


class UpgradeOptionTests(unittest.TestCase):
    """lakemark --upgrade, as make_stick.sh runs it on a stick from 1.x."""

    def run_upgrade(self, data: Path) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as ctx:
            main.main(["--data", str(data), "--upgrade"])
        return ctx.exception.code, out.getvalue()

    def test_moves_a_1_x_stick(self):
        with tempfile.TemporaryDirectory() as tmp:
            stick = Path(tmp) / "LakeMark"
            club = stick / "system" / "RMBC"
            club.mkdir(parents=True)
            (club / "RMBCClub.xml").write_text("<club><title>Rugeley</title></club>")
            code, out = self.run_upgrade(stick)
            self.assertEqual(code, 0)
            self.assertIn("Moved to LakeMark 2.0's layout", out)
            self.assertIn("RMBC", out)
            self.assertTrue((stick / "RMBC" / "club" / "RMBCClub.xml").is_file())
            code, out = self.run_upgrade(stick)                   # again: nothing to do
            self.assertEqual(code, 0)
            self.assertIn("nothing to move", out)


if __name__ == "__main__":
    unittest.main()
