FROM sna-track-b-22652:repaired
COPY wheels /opt/recovery-wheels
COPY environment.lock /opt/recovery-wheels/environment.lock
RUN python -m pip install --no-cache-dir --no-index --find-links=/opt/recovery-wheels \
    --require-hashes -r /opt/recovery-wheels/environment.lock \
    && python -m pip check
