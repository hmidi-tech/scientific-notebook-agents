# Recipe for the sandbox image used in the report (`sna-sci:v3`).
#
# Reconstructed from the build history of the local image
# sha256:60b4f5f9c6775654cf80585c199b7efbbf9d43020742e3c279d3bde85265bd51
# (Python 3.12.14 on Debian bookworm). A rebuild pulls the base image and the
# wheels below from the network and gets a different image ID; transitive
# packages are not pinned. Build:
#
#   docker build -t sna-sci:v3 -f docker/sna-sci.Dockerfile docker/
#
# The two examples need only Python (any python:3.12 image works); the union
# audits and the generated-evaluator sample need this image.
FROM python:3.12.14-slim-bookworm

RUN pip install --no-cache-dir --only-binary=:all: \
      numpy==2.1.3 scipy==1.14.1 pandas==2.2.3 scikit-learn==1.5.2 \
      statsmodels==0.14.4 networkx==3.4.2 scikit-image==0.24.0 \
      sympy==1.13.3 astropy==6.1.7 biopython==1.84 matplotlib==3.9.4 \
 && pip freeze > /opt/sna-sci-v3.freeze.txt

ENV MPLBACKEND=Agg
