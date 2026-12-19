"""Exercise offline validation and download failure without vendor files."""
import hashlib
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/fetch-b922-graphics.py"


class GraphicsTest(unittest.TestCase):
    def test_cache_and_offline(self):
        prepare = runpy.run_path(str(SCRIPT))["prepare"]
        files = prepare.__globals__["FILES"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in files:
                files[name] = hashlib.sha256(name.encode()).hexdigest()

            def fetch(args, check):
                self.assertTrue(check)
                name = args[-1].split("/proprietary/")[1]
                Path(args[args.index("-o") + 1]).write_bytes(name.encode())

            with patch("subprocess.run", side_effect=fetch) as run:
                with self.assertRaises(ValueError):
                    prepare(root, True)
                run.assert_not_called()
                prepare(root, False)
                prepare(root, False)
                prepare(root, True)
                self.assertEqual(run.call_count, 2)
                bad = root / next(iter(files))
                bad.write_bytes(b"truncated")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    prepare(root, True)
                self.assertEqual(bad.read_bytes(), b"truncated")
                bad.unlink()
                run.side_effect = lambda args, check: Path(args[-2]).write_bytes(b"wrong")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    prepare(root, False)
                self.assertFalse(bad.exists())
