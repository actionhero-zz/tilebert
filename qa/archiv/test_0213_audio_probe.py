"""Kopplungspruefung des Audioservers ohne Netzwerk (0.21.13).
Aufruf: python3 qa/archiv/test_0213_audio_probe.py (braucht aiohttp)"""
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'config/app/bin'))
from audioserver_events import AudioEventClient


class ProbeTests(unittest.IsolatedAsyncioTestCase):
    async def probe(self, status, body='', previous=None):
        client = AudioEventClient('fixture.invalid')
        client.paired = previous
        client._ws = MagicMock(closed=False)   # seit 0.21.24: Befehle nur bei stehender Verbindung
        response = MagicMock(status=status)
        response.text = AsyncMock(return_value=body)
        client._session = MagicMock()
        client._session.get.return_value.__aenter__ = AsyncMock(return_value=response)
        await client._check_paired()
        self.assertFalse(client._session.get.call_args.kwargs['allow_redirects'])
        return client

    async def test_non_200_never_allows_direct_commands(self):
        # 404/204 galten bis 0.21.12 als "nicht gekoppelt" -> Befehle ungeprueft an 7091
        for status in (204, 301, 302, 401, 403, 404):
            for previous in (None, False):
                with self.subTest(status=status, previous=previous):
                    client = await self.probe(status, previous=previous)
                    self.assertIsNone(client.paired)
                    self.assertFalse(client.can_send())
                    client._send = AsyncMock()
                    self.assertFalse(await client.player_cmd(1, 'play'))
                    self.assertFalse(await client.play_roomfav(1, 2))
                    client._send.assert_not_called()

    async def test_transient_keeps_previous(self):
        for status in (408, 429, 500, 503):
            for previous in (None, False):
                with self.subTest(status=status, previous=previous):
                    client = await self.probe(status, previous=previous)
                    self.assertIs(client.paired, previous)

    async def test_success_allows_unpaired_server(self):
        client = await self.probe(200, '{"players":[]}')
        self.assertIs(client.paired, False)
        client._send = AsyncMock(return_value=True)
        self.assertTrue(await client.player_cmd(1, 'play'))
        client._send.assert_awaited_once_with('audio/1/play')

    async def test_pairing_text_overrides_status(self):
        for status in (200, 403, 404, 500):
            client = await self.probe(status, 'command not allowed when paired')
            self.assertIs(client.paired, True)
            self.assertFalse(client.can_send())
            client.authed = True
            self.assertTrue(client.can_send())


if __name__ == '__main__':
    unittest.main()
