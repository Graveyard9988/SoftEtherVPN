# SoftEther modes — experimental companion

Python 3.11+, no packages. Rebuild the forked VPN Client service for native profile checks. Stock binaries lack these checks. This is a lab prototype, not a kill switch. Use isolated hosts. No Android implementation yet.

1. Provision **AmneziaWG 3.1** on Linux and Windows using https://docs.amnezia.org/documentation/amnezia-wg/ . Use matching HeaderProtectionKey and S1 through S4 >= 12. Configure noise (Jc/Jmin/Jmax and I1–I5) in the external AWG client. Keep keys private. The script checks required fields only. It cannot verify the running version, keys or active configuration. Never commit configs.
2. Example split tunnel with server 10.77.0.1 and Windows 10.77.0.2. Route only the inner server /32 via AWG on Windows. Pin the outer endpoint route to the physical gateway. Block the inner destination on all other adapters with a firewall. Prevent overlapping subnets. Keep AWG and the relay in the same Linux network namespace. Restrict ingress to authorized tunnel peers. The relay presents clients as localhost, so disable any trust based on loopback and require authentication and certificate verification.
3. Start SoftEther vpnserver listening on local TCP 443. Run on Linux with permission to bind to the AWG interface (replace awg0 as needed).

    python3 modes.py serve --device awg0 --inner 10.77.0.1 --config /etc/awg/server.conf

4. In SoftEther Client Manager create three saved accounts with startup disabled and a pinned server certificate. SE-Standard uses your usual public server. SE-Performance uses the same server with compression off and UDP acceleration enabled where supported. Benchmark on your network. SE-Obfuscated must point directly to 10.77.0.1 port 14443 with no proxy, UDP acceleration disabled and no automatic alternate endpoints. Set BindLocalIP in the saved protected client account to the private AWG client IP (10.77.0.2 here). The --source argument only controls probes. Configure a saved server certificate and enable verification. The rebuilt service reserves SE-Obfuscated and SE-Performance case-insensitively. It rejects protected accounts with missing certificate settings, proxies, connection hints, non-RFC1918 endpoints or missing private source addresses. It forces encryption, disables UDP acceleration and refuses cluster redirects for protected sessions. SE-Performance disables compression for that session. A private IP alone cannot establish that the interface runs AWG. Firewall rules are still required. Adaptive remains external. Disconnect existing sessions before selection. AccountGet output must have separate pipe-delimited address and port fields.
5. Windows PowerShell examples from this directory. Replace the documentation IP and paths. Omit --vpncmd to probe/select only.

    $cmd = 'C:\Program Files\SoftEther VPN Client\vpncmd.exe'
    py -3.11 modes.py Standard --vpncmd $cmd
    py -3.11 modes.py Performance --vpncmd $cmd
    py -3.11 modes.py Obfuscated --config client.conf --inner 10.77.0.1 --source 10.77.0.2 --vpncmd $cmd
    py -3.11 modes.py Adaptive --config client.conf --inner 10.77.0.1 --source 10.77.0.2 --direct 192.0.2.1 --vpncmd $cmd

Adaptive explicitly probes the public address. It selects once per launch using TCP connect success and latency. It does not measure throughput or confirm VPN authentication. Check AccountStatusGet and confirm actual traffic through the virtual hub. Verify tunnel loss blocks protected traffic before use. The relay only forwards TCP and requires a separate active AWG runtime. No Xray dependencies.

Run python3 -m unittest -v here. Tests cover loopback forwarding, profile selection and config guards only.
