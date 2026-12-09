import tempfile
import unittest
from pathlib import Path

from rpclat import cli
from rpclat.probe import Endpoint, ProbeError, decode_block_number, parse_endpoints, probe_all
from rpclat.store import connect, save_samples, summarize


def fake_transport(url: str, method: str, timeout: float) -> str:
    if "unreachable" in url:
        raise ProbeError("request failed: timed out")
    return "0x10"


class ParseEndpointsTest(unittest.TestCase):
    def test_comments_and_blanks_are_skipped(self):
        text = "# local nodes\nlocal http://127.0.0.1:8545\n\nremote  https://rpc.internal  # backup\n"
        endpoints = parse_endpoints(text)
        self.assertEqual([item.label for item in endpoints], ["local", "remote"])
        self.assertEqual(endpoints[1].url, "https://rpc.internal")

    def test_bare_url_is_its_own_label(self):
        (endpoint,) = parse_endpoints("http://127.0.0.1:8545")
        self.assertEqual(endpoint.label, endpoint.url)


class ProbeTest(unittest.TestCase):
    def test_block_number_is_decoded(self):
        self.assertEqual(decode_block_number("0x1f"), 31)
        self.assertIsNone(decode_block_number("0xzz"))
        self.assertIsNone(decode_block_number(None))

    def test_rounds_cover_every_endpoint(self):
        endpoints = [
            Endpoint("local", "http://127.0.0.1:8545"),
            Endpoint("backup", "https://rpc.internal"),
        ]
        samples = probe_all(endpoints, 3, transport=fake_transport)
        self.assertEqual(len(samples), 6)
        self.assertTrue(all(item.ok for item in samples))
        self.assertTrue(all(item.block_number == 16 for item in samples))

    def test_failures_are_recorded(self):
        (sample,) = probe_all([Endpoint("down", "https://unreachable")], 1, transport=fake_transport)
        self.assertFalse(sample.ok)
        self.assertIsNone(sample.block_number)
        self.assertIn("timed out", sample.error)


class StoreTest(unittest.TestCase):
    def test_summary_groups_by_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            connection = connect(Path(tmp) / "probe.sqlite3")
            endpoints = [
                Endpoint("local", "http://127.0.0.1:8545"),
                Endpoint("down", "https://unreachable"),
            ]
            saved = save_samples(connection, probe_all(endpoints, 2, transport=fake_transport))
            summaries = {item.label: item for item in summarize(connection)}
            connection.close()
        self.assertEqual(saved, 4)
        self.assertEqual(summaries["local"].successes, 2)
        self.assertEqual(summaries["local"].best_block, 16)
        self.assertEqual(summaries["down"].successes, 0)
        self.assertIn("timed out", summaries["down"].last_error)


class CliTest(unittest.TestCase):
    def test_missing_endpoints_file_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            code = cli.main([str(Path(tmp) / "missing.txt")])
        self.assertEqual(code, 2)

    def test_zero_samples_exits_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            endpoints = Path(tmp) / "endpoints.txt"
            endpoints.write_text("local http://127.0.0.1:8545\n", encoding="utf-8")
            code = cli.main([str(endpoints), "--samples", "0"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
