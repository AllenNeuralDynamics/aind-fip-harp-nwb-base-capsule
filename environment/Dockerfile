# hash:sha256:d9ad6438e1d23aac8ceecd0f2d00ab2d3fcd1e9a7a4dd01ee21d3a1fd891ea2f
ARG REGISTRY_HOST
FROM $REGISTRY_HOST/codeocean/mambaforge3:24.5.0-0-python3.12.4-ubuntu22.04

ARG DEBIAN_FRONTEND=noninteractive
ARG GIT_ASKPASS
COPY git-ask-pass /

RUN pip install -U --no-cache-dir \
    aind-data-schema==2.9.2 \
    aind-nwb-utils==0.3.0 \
    aind-qcportal-schema==0.6.4 \
    hdmf-zarr==0.13.0 \
    log-schema==0.2.10.dev1 \
    numpy==2.3.5 \
    pandas==2.3.3 \
    pydantic-settings==2.12.0 \
    watchtower==3.4.0
