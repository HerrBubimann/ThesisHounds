#!/bin/sh
set -eu
test "$(magnitude --version)" = "$MAGNITUDE_EXPECTED_VERSION"
test -s /seed/config.json
umask 077
mkdir -p /data/.magnitude
cp /seed/config.json /data/.magnitude/config.json
exec tini -- magnitude serve
