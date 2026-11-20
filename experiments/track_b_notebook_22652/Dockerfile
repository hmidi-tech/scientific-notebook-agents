FROM docker.io/library/python@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b AS baseline
COPY baseline.lock /tmp/baseline.lock
RUN python -m pip --isolated install --disable-pip-version-check --no-cache-dir \
    --index-url https://pypi.org/simple --only-binary=:all: --require-hashes \
    --no-deps -r /tmp/baseline.lock && python -m pip check

FROM baseline AS repaired
COPY widget.lock /tmp/widget.lock
RUN python -m pip --isolated install --disable-pip-version-check --no-cache-dir \
    --index-url https://pypi.org/simple --only-binary=:all: --require-hashes \
    --no-deps -r /tmp/widget.lock && python -m pip check
