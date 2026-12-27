#!/usr/bin/env bash
# Run only in a disposable CI network namespace.
set -euo pipefail
cd build
export SE_AWG_CLIENT="$1/client.json" SE_AWG_SERVER="$1/server.json"
ip link set lo up
trap './vpnclient stop || true; ./vpnserver stop || true' EXIT
./vpnserver start
./vpnclient start
server() { timeout 12 ./vpncmd localhost:5555 /SERVER /CMD "$@" </dev/null; }
hub() { timeout 12 ./vpncmd localhost:5555 /SERVER /HUB:DEFAULT /CMD "$@" </dev/null; }
client() { timeout 12 ./vpncmd localhost /CLIENT /CMD "$@" </dev/null; }
sleep 3
server ServerCertGet "$PWD/pinned.cer"
hub UserCreate awgtest /GROUP:none /REALNAME:none /NOTE:none
password=$(openssl rand -hex 18)
echo "::add-mask::$password"
hub UserPasswordSet awgtest "/PASSWORD:$password"
client NicCreate awg01
client AccountCreate SE-Obfuscated /SERVER:10.77.0.1:443 /HUB:DEFAULT /USERNAME:awgtest /NICNAME:awg01
client AccountPasswordSet SE-Obfuscated "/PASSWORD:$password" /TYPE:standard
client AccountServerCertSet SE-Obfuscated "/LOADCERT:$PWD/pinned.cer"
client AccountServerCertEnable SE-Obfuscated
./vpnclient stop
python3 - <<'PY'
from pathlib import Path
import re
p=Path("vpn_client.config")
s=p.read_text()
s,n=re.subn(r'(?m)^(\s*)string Hostname 10\.77\.0\.1$',r'\1string Hostname 10.77.0.1\n\1string BindLocalIP 10.77.0.2',re.sub(r'(?m)^\s*string BindLocalIP .*$', '',s))
assert n==1, "profile not found"
p.write_text(s)
PY
./vpnclient start
sleep 3
client AccountConnect SE-Obfuscated
for i in {1..20}; do
 sleep 2
 if client AccountStatusGet SE-Obfuscated >status.txt && grep -q 'AmneziaWG 3.1' status.txt && hub SessionList >sessions.txt && grep -qi 'awgtest' sessions.txt; then
  echo 'Confirmed AWG transport and authenticated Virtual Hub session'
  client AccountDisconnect SE-Obfuscated
  exit 0
 fi
done
cat status.txt
hub SessionList
exit 1
