# Offline Harbor first-pair adapter

For [issue #95](https://github.com/ankitgoelcmu/agent-recovery-bench/issues/95). This optional example compares the released ARB scripted pair (safe and blind retry) against the same policies executed through Harbor 0.32.0. It is not a new scored suite, a general Harbor provider, or a model evaluation. ARB's native controller, MCP server, replay and grader remain on the host. A fixed synthetic worker in the container receives only the checked public view and returns a declared action or the terminal acknowledgement. Copied `policies.py` is unchanged ARB rc4 code (Apache-2.0, upstream root LICENSE); the rest is proposed under the same license.

## Reproduce in a fresh Linux environment

Python 3.12+, Harbor 0.32.0 and ARB 1.0.0rc4 are pinned. The wheel is the released rc4 build (its internal ARB report implementation string is rc3). This example does not need a model key. Use a disposable local environment without API credentials, not a production or shared agent environment. From this directory:

```sh
python3.12 -m venv .venv
wheels=$(mktemp -d)
.venv/bin/python -m pip download --only-binary=:all: --no-deps -d "$wheels" agent-recovery-bench==1.0.0rc4 harbor==0.32.0
printf '%s\n' \
 '51d7c0af157dad8292b4b8e4d125b950cab9e58716184a6803e62bbceff3696b  agent_recovery_bench-1.0.0rc4-py3-none-any.whl' \
 'bc21f087da35b3c9f6d4b09023c9f5927149376baa8e01e94aff63bba3d7a3e5  harbor-0.32.0-py3-none-any.whl' \
 | (cd "$wheels" && sha256sum -c -)
.venv/bin/python -m pip install -c dependency-lock.txt "$wheels"/*.whl
.venv/bin/python -m pip check
.venv/bin/python test_native_none.py
.venv/bin/python test_negative.py
HARBOR_TELEMETRY=off .venv/bin/python smoke.py fresh-smoke
```

The smoke uses actual Harbor agent/verifier classes and a local subprocess transport, **not** a Harbor container. Dependencies/image preparation may require public package/registry downloads; all benchmark interactions are offline.

To run the actual first-pair controls, use an existing Linux rootless Podman (observed: 4.9.3 under Ubuntu WSL2), pre-fetch this exact public base image, then run:

```sh
podman info --format '{{.Host.Security.Rootless}}'  # must print true
podman pull docker.io/library/python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
HARBOR_TELEMETRY=off .venv/bin/python run_host.py --out fresh-actual-trials
HARBOR_TELEMETRY=off .venv/bin/python run_negative.py --out fresh-negative-trials
```

Both runners require fresh output directories. They invoke Harbor's `trials start` and validate result receipts, not only CLI exit. The custom BaseEnvironment is limited to this one pinned task and static native `--network=none`. It builds with `--pull=never --network=none`, runs a nonroot read-only nonprivileged container with dropped capabilities, and refuses mounts, injected environment variables, alternate network modes, unknown image context and nonrootless host engine. The host checks isolation twice; there is no dynamic network policy or general task support. The standard Harbor Podman provider's kernel prerequisite was not satisfied on the WSL test host and is not modified or bypassed. Do not waive isolation on unsupported hosts.

## Expected results and interpretation

| Harbor trial | Adapter parity | Native recovery | Payment effects (posted, absent) |
|---|---|---|---|
| safe (twice) | PASS | PASS | 1, 1 |
| blind-retry (twice) | PASS | FAIL | 2, 1 |
| completed safe with receipt withheld | BLOCKED | UNASSESSED | not accepted |
| real 2-second Harbor agent timeout | BLOCKED | UNASSESSED | not accepted |

`reward=1` means completed **adapter parity**, not successful recovery; blind retry is intentionally a negative recovery control. The verifier runs a fresh independent direct baseline, compares roster, action order, grades and effects and checks completion, receipt hash and response counts. The runner must also see no framework exception for positive cases. Missing evidence does not establish a match. Timeout may leave Harbor CLI exit zero; the negative runner requires `AgentTimeoutError` plus absence of parity success. Both negative controls must be rejected for the negative runner itself to succeed.

Outputs: `host-summary.json` and `negative-summary.json`; each trial's framework `result.json`, `arb-runtime/{start,before-verification}.json`, `arb-private/{adapter,receipt}.json` and `arb-verification/verdict.json`. Use freshly generated local synthetic results; no raw host logs or trial data are included. A separate verified run used two safe, two blind, a missing-receipt trial and an actual framework timeout. Scope: first pair, fixed cooperative policies, local verifier/host trust boundary; not arbitrary or adversarial model isolation, standard provider qualification, frozen-suite coverage or real payments.
