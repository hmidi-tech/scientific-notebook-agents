FROM sna-track-b-python-recovery:clustering-20261207
COPY wheels /opt/climate-wheels/
COPY environment.lock /opt/climate-wheels/environment.lock
RUN python -m pip install --no-cache-dir --no-index --find-links=/opt/climate-wheels \
    --require-hashes -r /opt/climate-wheels/environment.lock \
    && python -m pip check
