# AIMS VQA backend: Phi-3.5V + LoRA adapters + BiomedCLIP retrieval behind demo/serve.py.
#
# Needs an NVIDIA GPU with about 24 GB (L4 / A10 / RTX 3090 / 4090 / A100); a 16 GB T4 ran out of memory in CFG generation.
# The image holds code and libraries only. Model weights, the authors' processor files and our own files
# (adapters, entropy.json, knowledge base) live in the /data volume: see docker/README.md.
#
# Versions follow the environment the team verified on Colab: Python 3.12, torch 2.11 + cu128, numpy 1.26, bf16, eager.
FROM nvidia/cuda:12.8.1-cudnn-runtime-ubuntu24.04

# The team repository (phi35cfg, common, tools) at a fixed commit. Change it only after re-checking results.
ARG AIMS_BASEMENT_REF=9953bf7295257ca81fd864acdff740ceb0e60311

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3.12 python3.12-venv git ca-certificates curl \
 && rm -rf /var/lib/apt/lists/* \
 && python3.12 -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH

RUN pip install torch==2.11.0 torchvision --index-url https://download.pytorch.org/whl/cu128

RUN git clone https://github.com/MinseongKim-dev/AIMS_basement /opt/aims_basement \
 && git -C /opt/aims_basement checkout "$AIMS_BASEMENT_REF" \
 && rm -rf /opt/aims_basement/.git

COPY demo/requirements-serve.txt /tmp/requirements-serve.txt
RUN pip install -r /opt/aims_basement/phi35/requirements.txt -r /tmp/requirements-serve.txt

# The authors' processor files are fetched at start-up (they have no license: nothing of theirs is baked in).
# The tool writes below phi35/assets and phi3/assets, which point into the volume so the download happens once.
RUN ln -s /data/assets/phi35 /opt/aims_basement/phi35/assets \
 && ln -s /data/assets/phi3 /opt/aims_basement/phi3/assets

WORKDIR /app
COPY demo ./demo
COPY docker/entrypoint.sh /entrypoint.sh

# Where things are expected in the /data volume. To serve only one dataset, set both its _ADAPTER_ and _ENTROPY_ variables to "".
ENV AIMS_BASEMENT=/opt/aims_basement \
    HF_HOME=/data/hf \
    PHI35_BASE_DIR=/data/Phi-3.5-vision-instruct \
    PHI35_ADAPTER_VQARAD=/data/adapters/phi35-vqarad-e10-s42-v1 \
    PHI35_ENTROPY_VQARAD=/data/entropy/vqarad/entropy.json \
    PHI35_ADAPTER_SLAKE=/data/adapters/phi35-slake-e5-s42-v1 \
    PHI35_ENTROPY_SLAKE=/data/entropy/slake/entropy.json \
    PHI35_KB=/data/kb \
    AIMS_FEEDBACK_DIR=/data/feedback

VOLUME /data
EXPOSE 8000
ENTRYPOINT ["sh", "/entrypoint.sh"]
