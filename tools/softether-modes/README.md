# SoftEther modes — experimental companion

Python 3.11+, no packages. Rebuild the forked VPN Client service for native profile checks. Stock binaries lack these checks. This is a lab prototype, not a kill switch. Use isolated hosts. The upstream Android VpnService does not yet include these fork features.

1. Provision **AmneziaWG 3.1** on Linux and Windows using https://docs.amnezia.org/documentation/amnezia-wg/ . Use matching HeaderProtectionKey and S1 through S4 >= 12. Configure noise (Jc/Jmin/Jmax and I1–I5) in the external AWG client. Keep keys private. The script checks required fields only. It cannot verify the running version, keys or active configuration. Never commit configs.
2. Example split tunnel with server 10.77.0.1 and Windows 10.77.0.2. Route only the inner server /32 via AWG on Windows. Pin the outer endpoint route to the physical gateway. Block the inner destination on all other adapters with a firewall. Prevent overlapping subnets. Keep AWG and the relay in the same Linux network namespace. Restrict ingress to authorized tunnel peers. The relay presents clients as localhost, so disable any trust based on loopback and require authentication and certificate verification.
3. Start SoftEther vpnserver listening on local TCP 443. Run on Linux with permission to bind to the AWG interface (replace awg0 as needed).

    python3 modes.py serve --device awg0 --inner 10.77.0.1 --awg-version 3.1 --config /etc/awg/server.conf

4. In SoftEther Client Manager create three saved accounts with startup disabled and a pinned server certificate. SE-Standard uses your usual public server. SE-Performance uses the same server with compression off and UDP acceleration enabled where supported. Benchmark on your network. SE-Obfuscated must point directly to 10.77.0.1 port 14443 with no proxy, UDP acceleration disabled and no automatic alternate endpoints. Set BindLocalIP in the saved protected client account to the private AWG client IP (10.77.0.2 here). The --source argument only controls probes. Configure a saved server certificate and enable verification. The rebuilt service reserves SE-Obfuscated and SE-Performance case-insensitively. It rejects protected accounts with missing certificate settings, proxies, connection hints, non-RFC1918 endpoints or missing private source addresses. It forces encryption, disables UDP acceleration and refuses cluster redirects for protected sessions. SE-Performance disables compression for that session. A private IP alone cannot establish that the interface runs AWG. Firewall rules are still required. Adaptive remains external. Disconnect existing sessions before selection. AccountGet output must have separate pipe-delimited address and port fields.
5. Windows PowerShell examples from this directory. Replace the documentation IP and paths. Omit --vpncmd to probe/select only.

    $cmd = 'C:\Program Files\SoftEther VPN Client\vpncmd.exe'
    py -3.11 modes.py Standard --vpncmd $cmd
    py -3.11 modes.py Performance --vpncmd $cmd
    py -3.11 modes.py Obfuscated --awg-version 3.1 --config client.conf --inner 10.77.0.1 --source 10.77.0.2 --vpncmd $cmd
    py -3.11 modes.py Adaptive --awg-version 3.1 --config client.conf --inner 10.77.0.1 --source 10.77.0.2 --direct 192.0.2.1 --vpncmd $cmd

Adaptive explicitly probes the public address. It selects once per launch using TCP connect success and latency. It does not measure throughput or confirm VPN authentication. Check AccountStatusGet and confirm actual traffic through the virtual hub. Verify tunnel loss blocks protected traffic before use. The relay only forwards TCP and requires a separate active AWG runtime. No Xray dependencies.

Run python3 -m unittest -v here. Tests include the standalone C policy harness on Linux, parallel probes, local SOCKS5 negotiation, command construction and simulated path loss. They do not execute Wintun.

## SSTP endpoint links

In panel.py select SSTP • Import / Export. Paste a link and click Import link to preview, or enter a Windows per-user profile name and click Read Windows profile. Export link generates text and Copy link writes it to the clipboard. Review the server before choosing Create Windows profile. This creates a split-tunnel Windows SSTP connection using MSCHAPv2 and required encryption on TCP 443. Configure destination routes and enter credentials in Windows. An existing name is not overwritten.

Example: `sstp://alex%40HUB@vpn.example.org:443#Office`. The user hint is optional. This fork-specific format supports UTF-8 percent encoding, DNS, IPv4 and bracketed IPv6. Custom ports round-trip in text only. Credentials, keys, certificate pins, routes and AWG profiles are excluded. Never put secrets in these links. Windows SSTP is a separate protocol and does not apply the protected SoftEther policy.

## Protected path requirements

Supply the confirmed **protocol** version on both ends (AWG protocol version in the panel). The companion rejects missing versions and versions below 3.1. This is an operator declaration, not detection of the loaded driver. Native account connections made outside the panel skip this check. HeaderProtectionKey must decode to 32 nonzero-length bytes (all-zero keys rejected). The validator checks S1–S4, H1–H4, Jc/Jmin/Jmax, ContentPaddingAddition, RekeyAfterTime, RekeyTimeout, RejectAfterTime, KeepaliveTimeout, MaxHandshakeAttempts, RandomTrailers and DisableCookies when supplied. CPS and active transport remain the responsibility of the external runtime. There is no automatic conversion from earlier versions.

Upgrade both companions together. Restrict TCP 14444 to authorized tunnel peers on the AWG interface. The server returns a SHA-256 receipt for a 32 KiB random sample. An invalid or missing receipt excludes the protected candidate even if TCP 14443 connects. This checks delivery to the relay, not VPN authentication, internet speed or geographic availability. Adaptive may still use the public path. Select Obfuscated to require the protected candidate.

## Local TCP option for Zeptun

Leave Hub SOCKS5 IP blank, enter the SoftEther IPv4 address and its Windows interface index from Get-NetIPAddress, then specify a separate private destination CIDR. Keep the port field at its default. The bridge opens a temporary loopback listener for IPv4 TCP CONNECT, restricts targets to that prefix, and binds outgoing sockets to the selected source and interface. Local processes can access the listener while it runs. The monitor checks bind availability, not end-to-end forwarding. UDP, DNS names and IPv6 are unsupported on this path. Verify routes and firewall rules before use.

## Stage 3 — experimental Windows panel and split TUN

From this directory launch `py -3.11 panel.py` with Tk installed. Start the AWG 3.1 runtime separately when required. Connect VPN requests a saved account. Adaptive probes both paths concurrently at launch. Check authentication and assigned IP in Client Manager before starting Zeptun. Stop Zeptun first, then disconnect in Client Manager. Closing this panel does not disconnect SoftEther.

[Zeptun](https://github.com/Noisemux/zeptun) is optional. It uses Wintun on Windows. The SoftEther layer-2 adapter remains necessary. Choose the built-in loopback TCP bridge or a separate SOCKS5 server inside the VPN hub.

1. Use a trusted matching Windows [Zeptun release](https://github.com/Noisemux/zeptun/releases) and its bundled wintun.dll in a protected folder. Use a console with adapter and route privileges. Test on an isolated machine.
2. For the external option provide an internal no-auth SOCKS5 listener restricted by firewall to authorized VPN clients. For UDP it must support UDP ASSOCIATE. Example: SoftEther client 10.44.0.2, SOCKS5 10.44.0.1 port 1080, destination 172.20.0.0/16. Keep the AWG, physical server, proxy and local subnets outside this prefix.
3. Enter those values and the full executable path. Start Zeptun asks for automatic routing of the specified private subnet with MTU 1400. Check Get-NetRoute before and after starting and stopping. Confirm a connection to a controlled destination in the proxy logs. Verify DNS and IPv6 separately. No system-wide leak protection is provided.
4. In external mode the monitor checks the selected source IP and SOCKS5 greeting every three seconds, then requests process shutdown on failure. This does not bind every engine socket or verify end-to-end forwarding. Enforce egress rules independently. Forced termination can leave routes behind.

## Why evaluate Zeptun

[Upstream benchmark snapshot, 2026-12-27](https://github.com/Noisemux/zeptun/blob/ec93fcce9b5554bfc420f04fb22b5ed57cc1a41c/docs/bench/README.md). GitHub-hosted Ubuntu runner, four CPU cores, local namespaces, same SOCKS5 server, MTU 8500, four queues, two rounds of eight seconds per scenario. Ten TCP streams. CPU may exceed 100% across cores.

| Engine | Upload Gbit/s | Upload CPU % | Peak upload RSS MB | Download Gbit/s | Download CPU % | Peak download RSS MB |
|---|---:|---:|---:|---:|---:|---:|
| zeptun-userspace | 33.756 | 137 | 9.1 | 33.705 | 189 | 6.3 |
| hev | 30.159 | 168 | 10.8 | 36.653 | 209 | 9.5 |
| tun2socks | 12.496 | 261 | 37.2 | 10.193 | 258 | 143.8 |

Zeptun used less CPU and peak memory than both peers here. HEV led download throughput. These measurements exclude SoftEther, AWG, Windows and Android. They cannot predict internet speed. Compare the same destination with and without Zeptun at the actual MTU, recording throughput, latency, CPU, RSS and route cleanup.

## Build preparation

Follow [Linux dependencies](../../src/BUILD_UNIX.md) or [Windows prerequisites](../../src/BUILD_WINDOWS.md) first. Use a full Git checkout. On Windows set VCPKG_ROOT and use Visual Studio 2022 x64. Run `python build.py --plan` to preview or `python build.py` to initialize submodules and compile under build/modes-release. No installation or driver signing is performed. This build helper has only been dry-run.
