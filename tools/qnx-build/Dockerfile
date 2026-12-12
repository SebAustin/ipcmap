# A minimal Linux environment for running the QNX SDP 8.0 host tools on a
# machine QNX does not support as a host, such as an Apple Silicon Mac.
#
# It contains no QNX software. The SDP is mounted from the host at run time.
FROM --platform=linux/amd64 ubuntu:22.04

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        make bash coreutils file ca-certificates openssh-client \
    && rm -rf /var/lib/apt/lists/*

ENV QNX_SDP=/qnx800
WORKDIR /work
ENTRYPOINT ["/bin/bash", "-c", "source \"$QNX_SDP/qnxsdp-env.sh\" >/dev/null && exec \"$@\"", "--"]
CMD ["bash"]
