# One recipe for every backend. compose.nvidia.yaml / compose.amd.yaml choose
# BASE_IMAGE and BACKEND; with no override you get the CPU image.
#   nvidia : nvidia/cuda base image (set in compose.nvidia.yaml)
#   amd    : plain Ubuntu - the PyTorch ROCm wheels ship their own ROCm libraries
#   cpu    : plain Ubuntu
ARG BASE_IMAGE=ubuntu:24.04
FROM ${BASE_IMAGE}

ARG BACKEND=cpu
ARG DEBIAN_FRONTEND=noninteractive

ENV BACKEND=${BACKEND}
ENV VIRTUAL_ENV=/opt/venv
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

RUN apt-get update && apt-get install -y \
    python3 python3-venv python3-pip \
    build-essential git libglib2.0-0 libgl1 \
    wget \
    curl \
    vim \
    pkg-config \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgtk-3-dev \
    x11-apps \
    mesa-utils \
    ffmpeg \
    fonts-dejavu-core \
    libnuma1 \
    libdrm-amdgpu1 \
    libxcb-icccm4 \
    libxcb-image0 \
    libxcb-keysyms1 \
    libxcb-render-util0 \
    libxcb-xinerama0 \
	python3-tk \
    && rm -rf /var/lib/apt/lists/*

COPY requirements/ /opt/requirements/
COPY entrypoint.sh /entrypoint.sh
COPY check_python_gpu_and_gui.sh /usr/local/bin/check-gpu

# Strip Windows line endings (CRLF) in case the scripts were checked out on
# Windows - a CRLF shebang line would otherwise fail with "bad interpreter".
RUN sed -i 's/\r$//' /entrypoint.sh /usr/local/bin/check-gpu \
    && chmod +x /entrypoint.sh /usr/local/bin/check-gpu

ENTRYPOINT ["/entrypoint.sh"]
CMD ["bash"]
