FROM sna-track-b-python-recovery:geospatial-20261207
COPY wheels /opt/statistics-recovery-wheels/
COPY environment.lock /opt/statistics-recovery-wheels/environment.lock
RUN python -m pip install --no-cache-dir --no-index --find-links=/opt/statistics-recovery-wheels \
    --require-hashes -r /opt/statistics-recovery-wheels/environment.lock \
    && python -m pip check
