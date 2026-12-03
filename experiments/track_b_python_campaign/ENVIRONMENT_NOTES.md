# Environment and input notes

- The extended image uses 36,048,670 bytes of wheels for Seaborn, Plotly,
  hvPlot, Bokeh sampledata, Jupyter Bokeh and xarray, with their resolved
  additional dependency. Its package consistency check passed.
- The scientific image adds Pastas, interpret-core, fdtd, ruptures, Altair,
  vega-datasets and bqplot, with additional wheel dependencies listed in the
  lock. Its wheels total 65,037,365 bytes. Its package consistency check passed.
- The selected pygpc release, 0.4.2, supplied no compatible Linux ARM64 Python
  3.12 wheel or source archive through PyPI. The local image has no C/C++
  compiler. The pygpc import remains listed for the affected notebooks.
- The notes for Pastas identify KNMI and DINOloket as data providers for some
  time series, and Wagna measurements have their own terms. The campaign
  supplied verified Seaborn example CSVs. Research datasets require their own
  provider terms.
  [Pastas example](https://pastas.readthedocs.io/v0.21.0/examples/015_recharge_estimation.ipynb.html)
  · [KNMI historical observations](https://www.knmi.nl/kennis-en-datacentrum/achtergrond/data-ophalen-vanuit-een-script)
  · [DINOloket data notes](https://www.dinoloket.nl/en/explanatory-notes-on-data)
