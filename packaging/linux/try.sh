#!/bin/sh
# SPDX-FileCopyrightText: 2018 Giovanni Cerretani
# SPDX-License-Identifier: GPL-3.0-or-later
# Install the .deb on a bare system, run the tests with the libraries found there, open the window and remove it.
# As root in a container: docker run --rm -v "$PWD:/src:ro" -v "$PWD/shots:/shots" ubuntu:24.04 sh /src/packaging/linux/try.sh VERSION PICTURE
set -eu
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
# Without what is only recommended: a library that Depends forgets is missing, as for the users.
apt-get install -y -qq --no-install-recommends /src/dist/*.deb > /dev/null
test "$(antenati --version)" = "$1"
antenati register list --format json

apt-get install -y -qq --no-install-recommends xvfb xauth imagemagick fonts-dejavu-core python3-pip > /dev/null
# The window must still be open after a while, 124 is how timeout says that it closed it, and must not be blank.
cat > /tmp/open.sh <<'EOF'
timeout 25 antenati-gui & app=$!
sleep 18
import -window root "$1"
status=0; wait $app || status=$?
test "$status" -eq 124
EOF
xvfb-run -a -s '-screen 0 1400x900x24' sh /tmp/open.sh "/shots/$2.png"
colours=$(identify -format %k "/shots/$2.png")
echo "The window has $colours colours"
test "$colours" -gt 50

python3 -m pip install --quiet --target /tmp/tools pytest==9.2.0 responses==0.26.3
# pytest colours differences with a part of Pygments that the package leaves out.
mkdir /tmp/work /tmp/whole
cp -r /tmp/tools/pygments /tmp/whole/
cp -r /src/tests /src/pyproject.toml /src/docs /src/skills /src/README.md /src/CHANGELOG.md /tmp/work/
(cd /tmp/work && PYTHONPATH=/tmp/whole:/usr/lib/antenati:/tmp/tools python3 -m pytest -q -p no:cacheprovider -m 'not integration')

apt-get remove -y -qq antenati > /dev/null
test ! -e /usr/lib/antenati
