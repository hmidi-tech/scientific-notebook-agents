FROM python:3.12-slim

# This image contains only the dependency needed by task_389. Build it from
# the cached base image with --pull=false; no project files enter the image.
RUN python -m pip install --no-cache-dir --disable-pip-version-check \
    numpy==1.26.4 pandas==2.2.3

WORKDIR /task
