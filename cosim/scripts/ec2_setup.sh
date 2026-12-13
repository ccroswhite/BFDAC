#!/usr/bin/env bash
# ec2_setup.sh — Debian/Ubuntu EC2 provisioning for the cosim fleet.
# Run once after clone:  bash cosim/scripts/ec2_setup.sh
#
# Then scp the LTspice install dir (LTspice.exe + lib/) into /opt/ltspice or ~,
# and set LTSPICE accordingly.

set -eux
sudo apt-get update
sudo apt-get install -y wine64 python3 python3-numpy git

wine --version
python3 -c "import numpy; print('numpy', numpy.__version__)"

# Wine prefix (win64) — created on first run; do a trivial probe:
WINEARCH=win64 wine wineboot --init || true
echo "setup ok — install LTspice.exe, then run the .ac smoke test:"
echo "  cd cosim/run && wine /path/to/LTspice.exe -b ../decks/bfdac_revb_ac.cir"
