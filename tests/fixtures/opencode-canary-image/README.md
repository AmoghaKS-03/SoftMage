# OpenCode model-canary image

This fixture is a test-only image for the `SOFTMAGE_SANDBOX_OPENCODE_TEST_IMAGE`
integration canary. It combines the official OpenCode **CLI** v2.6.0 with
Python 3.12. It contains no provider credentials, SSH material, project source,
or Docker socket.

## Pinned inputs

- OpenCode source image: `ghcr.io/anomalyco/opencode:2.6.0`,
  `linux/amd64`, manifest digest
  `sha256:400f26f52d8b5702766ccdd3a96e4c2affba02da779441cfe796707e20aa68f6`.
- Python base: `python:3.12-alpine3.22`, Linux/amd64 manifest digest
  `sha256:9381e50cc82f4279b949fcd2d2f5e57cf97b1da2399eb956502364ceea2f4e83`.
- The Alpine base is required because the official OpenCode binary uses the
  musl dynamic loader.
- The official image's matching `libstdc++` and `libgcc_s` runtime libraries
  are copied alongside the binary; build-time version checks exercise both
  executables.
- The Dockerfile copies only the official CLI and its C++ runtime libraries
  from the official image, then verifies `python3 --version` and
  `opencode --version` during the build.

Both inputs are pinned to their Linux/amd64 image digests; this fixture is
intentionally specific to the current WSL2/Linux-amd64 test host.

## Build and verify

Use a unique local tag and do not push it:

```bash
sg docker -c 'docker buildx build --pull --load \
  --metadata-file /tmp/opencode/softmage-opencode-canary-metadata.json \
  --tag softmage/opencode-canary:2.6.0-20261221 \
  tests/fixtures/opencode-canary-image'
```

Record both the local image ID and BuildKit's `containerimage.digest` from the
metadata file. The image ID is the immutable config digest and is accepted by
the sandbox manager as a local, digest-pinned image reference. Do not retag or
push the fixture to a registry for this canary.

The verified local image digest is
`sha256:9e0349f6e6b3fdbf64bdb310da072a2b0a31adbb5dc0d2fba0b6fbf6cdba36c4`.
The runtime suite should use:

```bash
SOFTMAGE_SANDBOX_TEST_IMAGE=busybox@sha256:fd7dc98638c8e305f4dc34e979f1c0fdfdcaeb0fbf8fcff77ae834b6da3d7e6e \
SOFTMAGE_SANDBOX_OPENCODE_TEST_IMAGE=sha256:9e0349f6e6b3fdbf64bdb310da072a2b0a31adbb5dc0d2fba0b6fbf6cdba36c4 \
  python3.12 -m unittest discover -s tests -p 'test_sandbox.py' -v
```

`SandboxManager` uses `--pull=never` and runs OpenCode as the manager-selected
non-root user. The model replies come from a Python HTTP mock listening on
container loopback; the test uses only a synthetic API key and synthetic file
markers. No host OpenCode data, environment variables, network credentials,
or host files are passed into the container.
