FROM mcr.microsoft.com/devcontainers/python:3.12 AS builder
COPY wheels /work/wheels/
COPY environment.lock numeric.lock /work/
COPY fastmat-0.2.2.tar.gz pygpc.tar.gz /work/
RUN python -m pip install --no-index --find-links=/work/wheels --require-hashes -r /work/environment.lock -r /work/numeric.lock \
    && python -m pip wheel --no-deps --no-build-isolation --no-index -w /work/output /work/fastmat-0.2.2.tar.gz /work/pygpc.tar.gz \
    && cp -L "$(gcc -print-file-name=libgomp.so.1)" /work/output/libgomp.so.1

FROM sna-track-b-python-recovery:statistics-20261207
COPY --from=builder /work/output/libgomp.so.1 /usr/local/lib/libgomp.so.1
COPY --from=builder /work/output/*.whl /tmp/recovery-wheels/
COPY wheels/julia-*.whl wheels/six-*.whl /tmp/recovery-wheels/
RUN ldconfig \
    && python -m pip install --no-index --no-cache-dir --find-links=/tmp/recovery-wheels /tmp/recovery-wheels/*.whl \
    && python -m pip check \
    && python -c 'import pygpc, fastmat'
