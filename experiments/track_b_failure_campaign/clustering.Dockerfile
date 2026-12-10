FROM mcr.microsoft.com/devcontainers/python:3.12 AS builder
COPY wheels /work/wheels/
COPY environment.lock numeric.lock hdbscan-source.tar.gz /work/
RUN python -m pip install --no-index --find-links=/work/wheels --require-hashes -r /work/environment.lock -r /work/numeric.lock \
    && python -m pip wheel --no-deps --no-build-isolation --no-index -w /work/output /work/hdbscan-source.tar.gz

FROM sna-track-b-python-recovery:polynomial-data-20261207
COPY --from=builder /work/output/*.whl /tmp/recovery-wheels/
RUN python -m pip install --no-index --no-cache-dir /tmp/recovery-wheels/*.whl \
    && python -m pip check \
    && python -c 'import hdbscan'
