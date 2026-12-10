FROM sna-track-b-python-recovery:statistics-20261207
COPY wheels /opt/spreadsheet-wheels/
COPY environment.lock /opt/spreadsheet-wheels/environment.lock
RUN python -m pip install --no-cache-dir --no-index --find-links=/opt/spreadsheet-wheels \
    --require-hashes -r /opt/spreadsheet-wheels/environment.lock \
    && python -m pip check
