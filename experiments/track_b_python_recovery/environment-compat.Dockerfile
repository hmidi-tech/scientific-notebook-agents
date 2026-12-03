FROM sna-track-b-python-recovery:20261203
COPY param-2.2.1-py3-none-any.whl environment-compat.lock /opt/compatibility/
RUN python -m pip install --no-cache-dir --no-index --find-links=/opt/compatibility \
    --require-hashes -r /opt/compatibility/environment-compat.lock \
    && python -m pip check
