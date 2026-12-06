FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    bc build-essential bzip2 ca-certificates cpio curl file git gzip \
    libncurses-dev libssl-dev patch perl python3 python3-pip rsync \
    sed tar unzip wget xz-utils \
    && rm -rf /var/lib/apt/lists/*

ARG BUILDROOT_VER=2024.11.1
WORKDIR /opt
RUN curl -fsSL "https://buildroot.org/downloads/buildroot-${BUILDROOT_VER}.tar.xz" | tar -xJ \
    && mv "buildroot-${BUILDROOT_VER}" /opt/buildroot

WORKDIR /opt/buildroot
