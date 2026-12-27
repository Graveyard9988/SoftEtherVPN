"""Experimental SoftEther profile controller and Linux AWG ingress. Python 3.11+."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import asyncio
import ipaddress
import pathlib
import socket
import statistics
import subprocess
import time

MODES = ('Standard', 'Performance', 'Obfuscated', 'Adaptive')


from awg import check_config, receipt, upload


def probe(host, port, source=None):
    times = []
    for _ in range(5):
        start = time.monotonic()
        try:
            with socket.create_connection((host, port), timeout=2,
                                          source_address=(source, 0) if source else None):
                times.append(time.monotonic() - start)
        except OSError:
            pass
    return times


def choose(direct, protected):
    if len(direct) == 5 and statistics.median(direct) < .150:
        return 'Performance'
    if len(protected) >= 3 and (len(direct) < 3 or
            len(protected) > len(direct) or
            (len(protected) == len(direct) and
             statistics.median(protected) < .8 * statistics.median(direct))):
        return 'Obfuscated'
    if len(direct) >= 3:
        return 'Standard'
    raise ConnectionError('No reliable path')


async def pump(reader, writer):
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()
    writer.write_eof()


async def relay(reader, writer, port):
    writers = [writer]
    try:
        upstream, out = await asyncio.wait_for(
            asyncio.open_connection('127.0.0.1', port), 5)
        writers.append(out)
        async with asyncio.TaskGroup() as group:
            group.create_task(pump(reader, out))
            group.create_task(pump(upstream, writer))
    finally:
        for stream in writers:
            stream.close()


async def serve(a):
    with socket.socket() as sock, socket.socket() as health:
        for fd, port in ((sock, a.port), (health, a.health)):
            fd.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, a.device.encode() + bytes(1))
            fd.bind((a.inner, port))
        async with await asyncio.start_server(receipt, sock=health) as check:
            async with await asyncio.start_server(
                    lambda r, w: relay(r, w, a.backend), sock=sock) as server:
                await server.serve_forever()


def protected_probe(inner, port, source, health):
    if not upload(inner, health, source):
        return []
    return probe(inner, port, source)


def adaptive(public, backend, inner, port, source, health=14444):
    # Collect samples in the same time window on both paths.
    with ThreadPoolExecutor(max_workers=2) as pool:
        direct = pool.submit(probe, public, backend)
        protected = pool.submit(protected_probe, inner, port, source, health)
        return choose(direct.result(), protected.result())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=(*MODES, 'serve'))
    parser.add_argument('--awg-version')
    parser.add_argument('--health', type=int, default=14444)
    parser.add_argument('--config', type=pathlib.Path)
    parser.add_argument('--inner', type=ipaddress.IPv4Address)
    parser.add_argument('--source', type=ipaddress.IPv4Address)
    parser.add_argument('--device')
    parser.add_argument('--direct', type=ipaddress.IPv4Address)
    parser.add_argument('--port', type=int, default=14443)
    parser.add_argument('--backend', type=int, default=443)
    parser.add_argument('--vpncmd', type=pathlib.Path)
    a = parser.parse_args()
    mode = a.mode
    if mode in ('serve', 'Adaptive', 'Obfuscated'):
        if not a.config or not a.inner or not a.inner.is_private or a.inner.is_loopback:
            parser.error('Supply --config and private tunnel --inner address')
        check_config(a.config.read_text(encoding='utf-8-sig'), a.awg_version)
        a.inner = str(a.inner)
        if mode == 'serve':
            if not a.device or '\0' in a.device or len(a.device.encode()) > 15:
                parser.error('Supply Linux AWG --device')
            return asyncio.run(serve(a))
        if not a.source or a.source.is_unspecified:
            parser.error('Supply AWG client --source address')
        if mode == 'Adaptive' and not a.direct:
            parser.error('Adaptive probes the public --direct IP')
        if mode == 'Adaptive':
            mode = adaptive(str(a.direct), a.backend, a.inner, a.port, str(a.source), a.health)
        elif len(protected_probe(a.inner, a.port, str(a.source), a.health)) < 3:
            raise ConnectionError('Protected upload receipt or relay unavailable')
    print('Selected', mode, flush=True)
    if a.vpncmd:
        if not a.vpncmd.is_absolute() or not a.vpncmd.is_file():
            parser.error('Supply absolute vpncmd executable path')
        if mode == 'Obfuscated':
            info = subprocess.run([str(a.vpncmd), 'localhost', '/CLIENT', '/CMD',
                                   'AccountGet', 'SE-Obfuscated'],
                                  capture_output=True, check=True, timeout=15)
            values = [line.partition(b'|')[2].strip() for line in info.stdout.splitlines()]
            if a.inner.encode() not in values or str(a.port).encode() not in values:
                raise ValueError('Cannot confirm protected account endpoint')
        subprocess.run([str(a.vpncmd), 'localhost', '/CLIENT', '/CMD',
                        'AccountConnect', 'SE-' + mode], check=True, timeout=20)


if __name__ == '__main__':
    main()
