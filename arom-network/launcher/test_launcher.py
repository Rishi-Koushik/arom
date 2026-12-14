"""python -m unittest discover -s launcher -p "test_*.py"   (from ROOT)"""
from __future__ import annotations

import contextlib
import io
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from launcher import main as L  # noqa: E402


def dry(*argv) -> str:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        L.main(["--dry-run", *argv])
    return buf.getvalue()


class TestLauncher(unittest.TestCase):
    def test_dry_run_local(self):
        out = dry()
        lines = [x for x in out.splitlines() if x.strip()]
        self.assertIn("-m coordinator --port 8000", lines[0])
        self.assertEqual(sum("-m provider" in x for x in lines), 6)
        for name, preset in (("Lab-PC-A", "morning"), ("Hostel-Laptop-B", "evening"),
                             ("Library-Desktop-C", "night"), ("Old-Phone-F", "night")):
            self.assertTrue(any(name in x and f"--schedule {preset}" in x for x in lines), name)
        self.assertNotIn("always", out)  # no always-on host by default
        self.assertEqual(sum("-m provider" in x for x in dry("--providers", "3").splitlines()), 3)

    def test_dry_run_lan_and_https(self):
        out = dry("--lan")
        self.assertNotIn("-m provider --coordinator http://127.0.0.1", out)
        self.assertIn("Teammates run:", out)
        self.assertIn("python -m provider --coordinator http://", out)
        out = dry("--lan", "--https")
        self.assertIn("--ssl-certfile", out)
        self.assertIn("--insecure-tls", out)

    def test_speed_sets_bz_config(self):
        self.assertIn("clock.speed=3600", dry("--speed", "3600"))

    def test_real_mode_sets_bz_config(self):
        out = dry("--lan", "--real")
        self.assertIn("demo_mode=false", out)
        self.assertNotIn("demo_mode=false", dry("--lan"))

    def test_reset_refuses_other_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            (root / "data" / "x").mkdir(parents=True)
            (root / "data" / "x" / "f.txt").write_text("hi")
            (root / "keep.txt").write_text("keep")
            for bad in (root, root / "keep.txt", root / "data" / "..", root / "data" / "x", ROOT / "data"):
                with self.assertRaises(ValueError, msg=str(bad)):
                    L.safe_reset(bad, root=root)
            L.safe_reset(root / "data", root=root)
            self.assertEqual(list((root / "data").iterdir()), [])
            self.assertTrue((root / "keep.txt").exists())

    def test_cert(self):
        from cryptography import x509
        with tempfile.TemporaryDirectory() as d:
            cert_p, key_p = L.make_cert(pathlib.Path(d), "192.168.1.23")
            cert = x509.load_pem_x509_certificate(cert_p.read_bytes())
            sans = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
            self.assertIn("localhost", sans.get_values_for_type(x509.DNSName))
            self.assertEqual({str(i) for i in sans.get_values_for_type(x509.IPAddress)}, {"127.0.0.1", "192.168.1.23"})
            self.assertTrue(key_p.exists())


if __name__ == "__main__":
    unittest.main()
