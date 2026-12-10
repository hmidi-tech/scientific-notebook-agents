FROM sna-track-b-python-recovery:climate-20261208
COPY wheels /opt/spatial-analysis-wheels/
COPY environment.lock /opt/spatial-analysis-wheels/environment.lock
RUN python -m pip install --no-cache-dir --no-index --find-links=/opt/spatial-analysis-wheels \
    --require-hashes -r /opt/spatial-analysis-wheels/environment.lock \
    && python -m pip check
