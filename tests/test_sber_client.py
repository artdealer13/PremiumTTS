"""Unit tests for Sber SaluteSpeech client helpers (no network)."""

import asyncio
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.sber_client import NoKeySberClient, SberNoKeyError, SberClient


class TestSberClient(unittest.TestCase):
    def test_format_mapping(self):
        self.assertEqual(SberClient._map_format("mp3"), "mp3")
        self.assertEqual(SberClient._map_format("oggopus"), "oggopus")
        self.assertEqual(SberClient._map_format("lpcm"), "pcm16")
        self.assertEqual(SberClient._map_format("unknown"), "mp3")

    def test_no_key_client_raises(self):
        client = NoKeySberClient()

        async def _run():
            with self.assertRaises(SberNoKeyError):
                await client.get_iam_token()
            with self.assertRaises(SberNoKeyError):
                await client.synthesize()
            with self.assertRaises(SberNoKeyError):
                await client.synthesize_with_retry()

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
