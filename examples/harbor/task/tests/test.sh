#!/bin/sh
# Fail closed if someone runs the generic verifier instead of the trusted host plugin.
mkdir -p /logs/verifier
printf '0\n' > /logs/verifier/reward.txt
printf 'Custom host verifier required; no parity assessed.\n' >&2
exit 1
