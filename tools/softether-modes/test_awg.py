import asyncio
import unittest
from unittest.mock import patch
import awg
import modes

CONFIG = 'HeaderProtectionKey=' + 'ab'*32 + '\nS1=12\nS2=12\nS3=12\nS4=12\n'


class Guard(unittest.IsolatedAsyncioTestCase):
    def test_minimum(self):
        for v in ['3.0', '3.0.9', '2.0', None, '3.1-beta', '']:
            with self.assertRaises(ValueError):
                awg.check_config(CONFIG, v)
        for v in ['3.1', '3.1.1', '3.10', '4.0']:
            awg.check_config(CONFIG+'ContentPaddingAddition=0-100\nRandomTrailers=on', v)

    def test_bad_settings(self):
        for item in ['Jmin=4\nJmax=2','H1=2-5','RekeyTimeout=65536','DisableCookies=yes',
                     'MaxHandshakeAttempts=5-1','S1=20','RandomTrailers=invalid']:
            with self.assertRaises(ValueError):
                awg.check_config(CONFIG+item, '3.1')

    async def test_real_receipt(self):
        async with await asyncio.start_server(awg.receipt, '127.0.0.1', 0) as server:
            self.assertTrue(await asyncio.to_thread(awg.upload, *server.sockets[0].getsockname(), '127.0.0.1'))

    async def test_bogus_receipt(self):
        async def wrong(r,w):
            await r.readexactly(awg.SIZE)
            w.write(bytes(32))
            w.close()
        async with await asyncio.start_server(wrong, '127.0.0.1', 0) as server:
            self.assertFalse(await asyncio.to_thread(awg.upload, *server.sockets[0].getsockname(), '127.0.0.1'))

    @patch('modes.upload', return_value=False)
    @patch('modes.probe')
    def test_no_upload(self, probe, upload):
        self.assertEqual(modes.protected_probe('x', 1, 'y', 2), [])
        probe.assert_not_called()
