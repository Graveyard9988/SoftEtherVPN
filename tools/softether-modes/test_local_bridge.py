import asyncio
import ipaddress
import unittest
from local_bridge import handle


class Bridge(unittest.IsolatedAsyncioTestCase):
    async def test_forward_and_refuse(self):
        async def echo(r,w):
            w.write(await r.readexactly(4))
            await w.drain()
            w.close()

        async with await asyncio.start_server(echo,'127.0.0.1',0) as backend:
            async def dial(host, port):
                self.assertEqual((host,port), ('10.20.1.1',443))
                return await asyncio.open_connection(*backend.sockets[0].getsockname())

            net = ipaddress.ip_network('10.20.0.0/16')
            async with await asyncio.start_server(
                    lambda r,w: handle(r,w,net,dial),'127.0.0.1',0) as proxy:
                for addr, expected in [('10.20.1.1',0),('10.21.1.1',2)]:
                    async with asyncio.timeout(4):
                        r,w = await asyncio.open_connection(*proxy.sockets[0].getsockname())
                        w.write(bytes([5,1,0,5,1,0,1])+ipaddress.ip_address(addr).packed+bytes([1,187]))
                        self.assertEqual(await r.readexactly(2),bytes([5,0]))
                        self.assertEqual((await r.readexactly(10))[1],expected)
                        if not expected:
                            w.write(b'ping')
                            self.assertEqual(await r.readexactly(4),b'ping')
                        w.close()
                        await w.wait_closed()
