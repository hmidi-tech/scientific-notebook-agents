FROM sna-track-b-python-recovery:polynomial-20261207
COPY GPC.py /usr/local/lib/python3.12/site-packages/pygpc/GPC.py
RUN python -c 'import pygpc'
