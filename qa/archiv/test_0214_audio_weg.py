"""0.21.14: Welcher Weg nimmt ein Audio-Befehl? Ohne Netzwerk, Miniserver und Audioserver
sind Attrappen. Transport muss wie bei Zentral-Audio ueber den Miniserver gehen - auch
wenn der Audioserver als "nicht gekoppelt" gilt.
Aufruf im Repo:
  uv run --no-project --with aiohttp --with cryptography --with loxone-api \
    --with icalendar --with python-dateutil python qa/archiv/test_0214_audio_weg.py"""
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'config/app/bin'))
import app as app_mod  # noqa: E402

ZONE = '11111111-2222-3333-4444555566667777'


class AudioWegTests(unittest.IsolatedAsyncioTestCase):
    def make(self, paired, authed=False, typ='AudioZoneV2'):
        a = app_mod.App.__new__(app_mod.App)
        a.client = object()
        a._sperre_text = lambda u: None
        a.playerid_by_action = {ZONE: 3}
        a.audiohost_by_action = {ZONE: 'as.invalid'}
        acl = MagicMock(paired=paired, authed=authed)
        acl.can_send.return_value = paired is False or authed
        acl.player_cmd = AsyncMock(return_value=True)
        acl.play_roomfav = AsyncMock(return_value=True)
        a.audio_clients = {'as.invalid': acl}
        a._typ = typ
        return a, acl

    async def run_cmd(self, a, cmd):
        backend = MagicMock(command=AsyncMock(return_value=True))
        ms = AsyncMock(return_value=('200', None))
        with patch.object(app_mod.miniserver, '_ms_jdev', ms), \
             patch.object(app_mod.miniserver, '_spot_command_ok', return_value=True), \
             patch.object(app_mod.seiten.ansicht, '_resolve_control_by_action', return_value={'type': a._typ}), \
             patch.object(app_mod.seiten.zentral, '_central_cmd', side_effect=lambda s, u, c: c), \
             patch.object(app_mod.dienste.audio, '_audio_backend_for', return_value=backend):
            code = await a.command(ZONE, cmd)
        return code, ms, backend

    async def test_transport_immer_ueber_miniserver(self):
        for paired in (False, None, True):
            for cmd in ('play', 'pause', 'prev', 'next', 'volume/35', 'queueplus'):
                with self.subTest(paired=paired, cmd=cmd):
                    a, acl = self.make(paired)
                    with patch.object(app_mod.dienste.audio, '_audio_playing', return_value=True):
                        code, ms, backend = await self.run_cmd(a, cmd)
                    self.assertEqual(code, '200')
                    ms.assert_awaited_once_with(a, f'sps/io/{ZONE}/{cmd}')
                    backend.command.assert_not_called()
                    acl.player_cmd.assert_not_called()

    async def test_lautstaerke_startet_keine_musik(self):   # 0.21.26
        for spielt, senden, direkt in ((False, True, True), (True, True, False), (False, False, False)):
            for annahme in (True, False):
                with self.subTest(spielt=spielt, senden=senden, annahme=annahme):
                    a, acl = self.make(True, authed=senden)
                    acl.player_cmd = AsyncMock(return_value=annahme)
                    with patch.object(app_mod.dienste.audio, '_audio_playing', return_value=spielt):
                        code, ms, _ = await self.run_cmd(a, 'volume/35')
                    if direkt:
                        acl.player_cmd.assert_awaited_once_with(3, 'volume/35')
                        ms.assert_not_called()   # auch bei Ablehnung nicht: das startete die Musik
                        self.assertEqual(code, '200' if annahme else None)
                    else:
                        ms.assert_awaited_once_with(a, f'sps/io/{ZONE}/volume/35')
                        acl.player_cmd.assert_not_called()

    async def test_v2_extras_ueber_audioserver(self):
        a, acl = self.make(False)
        code, ms, _ = await self.run_cmd(a, 'shuffle/1')
        self.assertEqual(code, '200')
        acl.player_cmd.assert_awaited_once_with(3, 'shuffle/1')
        ms.assert_not_called()

    async def test_raumfavorit_nachbau_direkt(self):
        a, _ = self.make(False)
        code, ms, backend = await self.run_cmd(a, 'roomfav/play/2')
        self.assertEqual(code, '200')
        backend.command.assert_awaited_once_with(3, 'roomfav/play/2')
        ms.assert_not_called()

    async def test_raumfavorit_gekoppelt_angemeldet(self):
        a, acl = self.make(True, authed=True)
        await self.run_cmd(a, 'roomfav/play/2')
        acl.play_roomfav.assert_awaited_once_with(3, '2')

    async def test_raumfavorit_gekoppelt_ohne_anmeldung_miniserver(self):
        a, _ = self.make(True)
        _, ms, backend = await self.run_cmd(a, 'roomfav/play/2')
        ms.assert_awaited_once_with(a, f'sps/io/{ZONE}/roomfav/play/2')
        backend.command.assert_not_called()


if __name__ == '__main__':
    unittest.main()
