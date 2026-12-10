FROM sna-track-b-python-recovery:scientific-20261203
COPY wheels /opt/failure-recovery-wheels/
COPY environment.lock /opt/failure-recovery-wheels/environment.lock
RUN python -m pip install --no-cache-dir --no-index --find-links=/opt/failure-recovery-wheels \
    --require-hashes -r /opt/failure-recovery-wheels/environment.lock \
    && python -m pip check
