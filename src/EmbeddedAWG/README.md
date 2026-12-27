# Embedded AmneziaWG 3.1 transport for Cedar

Experimental Linux server and Windows x64 client. The internal adapter links the [pinned AmneziaWG engine](https://github.com/amnezia-vpn/amneziawg-go/tree/1015ffbe5c7c17b1911521bdd9c8f63b8bfc5c11) into the SoftEther process. The library owns its UDP sockets, keys, timers and userspace network stack. No separate AWG application, kernel interface, external SOCKS endpoint or Python forwarding service is used for this transport.

Cedar uses NewTcpPair for local socket compatibility with its TLS code. Its stream runs through TCP in the in-memory AWG stack. The server accepts authenticated streams inside Cedar and dispatches them to TCPAccepted. TLS, client authentication and hub policies remain SoftEther operations. A 32 KiB upload and digest receipt precede TLS on each stream. Both peers need this branch. Standard AWG peers do not implement this preface. A receipt tests delivery to the peer only.

## Build

Use the [native workflow](../../.github/workflows/embedded-awg.yml) for the exact checkout, compiler flags and tests. Build the Go files as a package inside the pinned upstream module. Use Go 1.25, cgo and a C compiler. Windows uses an x64 MSVC import library generated from transport.def. Configure SoftEther with SE_EMBEDDED_AWG=ON and SE_AWG_DIR pointing to the compiled library directory. Install libseawg.so on the service library path or place seawg.dll next to the Windows executable. Protect those locations from unprivileged writes. If the build flag is off the reserved protected profile fails closed. Review the upstream licenses before distributing linked binaries.

## Profile

Configure absolute paths in the service environments: SE_AWG_SERVER for vpnserver, SE_AWG_CLIENT for vpnclient. On Linux use mode 0600. On Windows restrict the file ACL to the service identity and administrators. Restart services after changes. One peer per process role is supported. Never publish live profiles. These placeholders are intentionally invalid.

Server:

```json
{
 "Local":"10.77.0.1", "Peer":"10.77.0.2", "Port":443, "ListenPort":51820,
 "PrivateKey":"SERVER_PRIVATE_HEX", "PeerKey":"CLIENT_PUBLIC_HEX",
 "HeaderProtectionKey":"SHARED_HEADER_KEY_HEX",
 "Settings":{"s1":"16","s2":"16","s3":"16","s4":"16","random_trailers":"true"}
}
```

Client:

```json
{
 "Local":"10.77.0.2", "Peer":"10.77.0.1", "Port":443, "Endpoint":"192.0.2.1:51820",
 "PrivateKey":"CLIENT_PRIVATE_HEX", "PeerKey":"SERVER_PUBLIC_HEX",
 "HeaderProtectionKey":"SHARED_HEADER_KEY_HEX",
 "Settings":{"s1":"16","s2":"16","s3":"16","s4":"16","random_trailers":"true"}
}
```

Supply existing AWG key material encoded as 64 hex characters per key. Use separate private keys, the opposite public key and a distinct shared header key. Replace the documentation endpoint with the actual public UDP endpoint. Keep a physical route for that endpoint when the VPN modifies the default gateway. Allow only the intended traffic on the server firewall. Keep the 3.1 cookie protections enabled. Settings are strings accepted by the pinned UAPI. See engine.go for the whitelist. Peer prefix sizes, headers and random trailers must agree.

In the rebuilt VPN Client service create SE-Obfuscated with host 10.77.0.1, port 443, BindLocalIP 10.77.0.2, direct connection, no hints and a saved verified certificate. These addresses belong to the in-memory stack. Do not assign them to another adapter. Use one TCP connection initially to limit overhead. Check AccountStatusGet for the AmneziaWG 3.1 underlay. No silent downgrade occurs inside Cedar. Other ordinary SoftEther listeners remain independent. Missing or invalid server profiles leave the embedded listener unavailable.

## Scope of verification

The Go tests create two in-process endpoints on loopback with ephemeral test keys. They exercise the upload check and stream data. Check CI results before deployment. This is not a full Cedar authentication or a regional network test. Android integration remains pending. The existing Android client uses a separate JNI entry point.
