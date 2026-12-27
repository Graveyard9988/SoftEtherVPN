"""AmneziaWG 3.1+ preflight. This module never logs key material."""
import asyncio
import base64
import hashlib
import os
import re
import socket


def interval(value, bits=16):
    if not re.fullmatch(r'[0-9]{1,10}(-[0-9]{1,10})?', value):
        raise ValueError('Malformed AWG numeric interval')
    parts = value.split('-')
    lo, hi = int(parts[0]), int(parts[-1])
    if not lo <= hi < 2**bits:
        raise ValueError('Invalid AWG interval bounds')
    return lo, hi


def check_config(data, version):
    if not re.fullmatch(r'[0-9]{1,4}\.[0-9]{1,4}(?:\.[0-9]{1,4})?', version or '') or tuple(
            map(int, version.split('.')[:2])) < (3, 1):
        raise ValueError('Supply confirmed AWG protocol version 3.1 or later')
    f = {}
    for line in data.splitlines():
        line = line.partition('#')[0].strip()
        if line.lower() == '[peer]':
            break
        k, sep, v = line.partition('=')
        if sep:
            k = k.strip()
            if k in f and k not in ('Address', 'DNS', 'PostUp', 'PostDown', 'PreUp', 'PreDown'):
                raise ValueError('Duplicate AWG setting')
            f[k] = v.strip()
    key = f.get('HeaderProtectionKey', '')
    raw = bytes.fromhex(key) if re.fullmatch('[a-fA-F0-9]{64}', key) else base64.b64decode(key, validate=True)
    if len(raw) != 32 or not any(raw):
        raise ValueError('A nonzero 32-byte HeaderProtectionKey is required')
    sizes = {}
    for name in ('S1','S2','S3','S4','Jc','Jmin','Jmax'):
        value = f.get(name, '0')
        if '-' in value:
            raise ValueError('Expected fixed AWG packet size or count')
        sizes[name] = interval(value)[0]
    if min(sizes['S'+str(i)] for i in range(1,5)) < 12 or sizes['Jmin'] > sizes['Jmax']:
        raise ValueError('Check S1-S4 >= 12 and Jmin <= Jmax')
    headers = sorted(interval(f.get('H'+str(i), str(i)), 32) for i in range(1,5))
    if any(a[1] >= b[0] for a,b in zip(headers, headers[1:])):
        raise ValueError('Overlapping header intervals')
    for name in ('ContentPaddingAddition','RekeyAfterTime','RekeyTimeout','RejectAfterTime',
                 'KeepaliveTimeout','MaxHandshakeAttempts'):
        interval(f.get(name, '0'))
    for name in ('RandomTrailers','DisableCookies'):
        if f.get(name, 'off').lower() not in ('on','off','0'):
            raise ValueError('Invalid AWG switch')


SIZE = 32768


async def receipt(reader, writer):
    try:
        async with asyncio.timeout(6):
            data = await reader.readexactly(SIZE)
            writer.write(hashlib.sha256(data).digest())
            await writer.drain()
    except (TimeoutError, asyncio.IncompleteReadError, OSError):
        pass
    finally:
        writer.close()


def upload(host, port, source):
    data = os.urandom(SIZE)
    try:
        with socket.create_connection((host, port), timeout=5, source_address=(source,0)) as conn:
            conn.sendall(data)
            with conn.makefile('rb') as reply:
                return reply.read(32) == hashlib.sha256(data).digest()
    except OSError:
        return False
