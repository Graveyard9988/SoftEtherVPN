"""Loopback-only TCP bridge for a private IPv4 prefix behind SoftEther."""
import asyncio
import ipaddress
import socket
import struct
from modes import pump


def outbound(source, index):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        # Windows IP_UNICAST_IF expects the index in network byte order.
        sock.setsockopt(socket.IPPROTO_IP, 31, struct.pack('!I', index))
        sock.bind((source, 0))
        sock.setblocking(False)
        return sock
    except BaseException:
        sock.close()
        raise


async def handle(reader, writer, subnet, dial):
    remote = None
    try:
        async with asyncio.timeout(12):
            version, count = await reader.readexactly(2)
            if version != 5 or not count:
                return
            if 0 not in await reader.readexactly(count):
                writer.write(bytes([5,255]))
                return
            writer.write(bytes([5,0]))
            await writer.drain()
            head = await reader.readexactly(4)
            if head != bytes([5,1,0,1]):
                writer.write(bytes([5,7,0,1])+bytes(6))
                return
            dst = ipaddress.IPv4Address(await reader.readexactly(4))
            port = int.from_bytes(await reader.readexactly(2),'big')
            if dst not in subnet or port == 0:
                writer.write(bytes([5,2,0,1])+bytes(6))
                return
            upstream, remote = await dial(str(dst),port)
            writer.write(bytes([5,0,0,1])+bytes(6))
            await writer.drain()
        async with asyncio.TaskGroup() as group:
            group.create_task(pump(reader, remote))
            group.create_task(pump(upstream, writer))
    except* (OSError, EOFError):
        pass
    finally:
        if remote:
            remote.close()
        writer.close()


async def run_local(source, index, subnet, launch, stop):
    if not 1 <= index < 2**32:
        raise ValueError('Enter the Windows SoftEther interface index')
    with outbound(source, index):
        pass

    async def dial(host, port):
        sock = outbound(source,index)
        try:
            await asyncio.get_running_loop().sock_connect(sock, (host,port))
            return await asyncio.open_connection(sock=sock)
        except BaseException:
            sock.close()
            raise

    async with await asyncio.start_server(
            lambda r,w: handle(r,w,subnet,dial), '127.0.0.1', 0) as listener:
        local_port = listener.sockets[0].getsockname()[1]
        try:
            await asyncio.to_thread(launch, local_port, lambda: outbound(source,index).close())
        finally:
            stop.set()
