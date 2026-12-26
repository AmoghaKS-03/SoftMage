FROM ghcr.io/anomalyco/opencode:2.6.0@sha256:400f26f52d8b5702766ccdd3a96e4c2affba02da779441cfe796707e20aa68f6 AS opencode

FROM python:3.12-alpine3.22@sha256:9381e50cc82f4279b949fcd2d2f5e57cf97b1da2399eb956502364ceea2f4e83

COPY --from=opencode /usr/local/bin/opencode /usr/local/bin/opencode
COPY --from=opencode /usr/lib/libgcc_s.so.1 /usr/lib/libgcc_s.so.1
COPY --from=opencode /usr/lib/libstdc++.so.6.0.34 /usr/lib/libstdc++.so.6.0.34

RUN set -eux; \
    ln -s libstdc++.so.6.0.34 /usr/lib/libstdc++.so.6; \
    chmod 0555 /usr/local/bin/opencode; \
    python3 --version | grep -F 'Python 3.12.'; \
    opencode --version | grep -F 'opencode v2.6.0'

LABEL org.opencontainers.image.title="SoftMage OpenCode canary test image" \
      org.opencontainers.image.version="2.6.0" \
      org.opencontainers.image.source="https://github.com/anomalyco/opencode"

USER 1000:1000
