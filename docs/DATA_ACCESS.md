# Real corpus access — approval required before the large download

The sandbox shell initially could not resolve DNS. Small public reads succeeded
through authorized network executions; web/GitHub tools were also available.
This was not a general absence of Internet access.

Lightweight metadata inspection (network required; no full dataset download):

```bash
python scripts/zenodo.py metadata --output data/raw/zenodo-8226725.metadata.json
python scripts/zenodo.py remote-manifest --metadata data/raw/zenodo-8226725.metadata.json --output data/raw/zenodo-8226725.zip-manifest.json
```

`--include-docs` additionally reads the small README/LICENSE members only.
Responses that ignore HTTP Range are rejected before reading the body. The
cumulative limit is 2 MB, with at most 16 requests and a 3-second timeout per request.

**Do not run the following commands without explicit approval** for the
415,649,384-byte transfer and license review. This is a manual continuation
procedure, not an authorized or completed download:

```bash
python scripts/zenodo.py download --metadata data/raw/zenodo-8226725.metadata.json --output data/raw/computational-reproducibility-pmc.zip --license-reviewed --approve-large-download
python scripts/zenodo.py manifest data/raw/computational-reproducibility-pmc.zip
python scripts/zenodo.py extract data/raw/computational-reproducibility-pmc.zip --member computational-reproducibility-pmc/computational-reproducibility-pmc/analyses/db.sqlite --output data/raw/db.sqlite --max-bytes 1600000000
PYTHONPATH=src python -m scientific_notebook_agents inspect-db data/raw/db.sqlite --output reports/schema.real.json
```

Each download attempt is limited to 120 seconds and resumes through `.part`.
The publisher checksum is verified before renaming, and a local SHA-256 is
computed. There is no infinite retry. A checksum failure preserves the partial
file for diagnosis without promoting it. If a resume request receives a full
response, the file restarts from byte zero. A differently sized existing target
is not overwritten.

Extraction reads exactly one member, rejects unsafe paths/links/encryption, and
checks size, ZIP CRC and the SQLite header. The 500 MB default extraction limit
intentionally rejects this 1.49 GB database; the command explicitly raises it.
Allow at least approximately 2 GB for ZIP plus database, and more for caches.
The initially observed free space exceeded that requirement; no cleanup was needed.

Only then inspect the actual schema and version real SQL separately from the
fixture, retaining denominators. Never apply miniature_funnel.json to Zenodo.

Offline preparation: `python scripts/corpus_readiness.py` writes the observed
schema and hash if the database exists; otherwise it returns exit 2 and
MISSING_DATABASE. A REAL definition requires an ID/version, schema_sha256,
database_sha256 from the extracted artifact, HTTPS provenance and documented
stages. Hashes are checked before SQL. No real definition is generated from the
miniature. See `INTEGRATION_AUDIT.md`.
