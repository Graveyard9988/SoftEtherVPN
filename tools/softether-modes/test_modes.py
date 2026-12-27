import asyncio
import unittest
from modes import choose, check_config, relay


class Modes(unittest.IsolatedAsyncioTestCase):
    def test_select(self):
        for d, p, expected in [(5, 5, 'Performance'), (4, 3, 'Standard'),
                               (2, 4, 'Obfuscated'), (4, 5, 'Obfuscated')]:
            self.assertEqual(choose([.1]*d, [.1]*p), expected)
        with self.assertRaises(ConnectionError):
            choose([.1]*2, [])

    def test_guard(self):
        data = 'HeaderProtectionKey = abababababababababababababababababababababababababababababababab\nS1=12\nS2=14\nS3=15\nS4=12'
        check_config(data, '3.1')
        for bad in [data.replace('12', '11'), data.split('\n', 1)[1], '']:
            with self.assertRaises(ValueError):
                check_config(bad, '3.1')

    async def test_roundtrip(self):
        async def echo(r, w):
            w.write(await r.read())
            await w.drain()
            w.close()
        async with await asyncio.start_server(echo, '127.0.0.1', 0) as backend:
            port = backend.sockets[0].getsockname()[1]
            async with await asyncio.start_server(
                    lambda r, w: relay(r, w, port), '127.0.0.1', 0) as front:
                r, w = await asyncio.open_connection('127.0.0.1',
                                                     front.sockets[0].getsockname()[1])
                payload = bytes(range(256))*1024
                w.write(payload)
                await w.drain()
                w.write_eof()
                self.assertEqual(await asyncio.wait_for(r.read(), 3), payload)
                w.close()
                await w.wait_closed()
