FROM sna-track-b-python-recovery:failure-extension-20261207
COPY wheels /opt/geospatial-recovery-wheels/
COPY environment.lock /opt/geospatial-recovery-wheels/environment.lock
RUN python -m pip install --no-cache-dir --no-index --find-links=/opt/geospatial-recovery-wheels \
    --require-hashes -r /opt/geospatial-recovery-wheels/environment.lock \
    && python -m pip check
