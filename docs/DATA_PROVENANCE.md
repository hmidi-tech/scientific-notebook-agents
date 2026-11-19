# Data provenance and licensing

## Integration disposition — 19 November 2026

The [integration receipt](../reports/d3-team-integration-20261119.json) records
the original paths, sizes and SHA-256 hashes of Mohamed Yebari's Task 95 and 290
artifacts from `cfbb313`. Solver code stays under `experiments/task_*/solver/`.
The two archived instructions match the canonical copies in
[`benchmarks/pilot/instructions/`](../benchmarks/pilot/instructions/) byte for
byte. Input datasets, excerpts and data-derived predictions remain in the
existing restricted history and in ignored local working copies. The receipt
lets authorized curators identify the bytes without adding them to the tip.
The matching PDB output hash is an artifact comparison with the trusted native
control, whose execution has its own receipt.

SENSAAS identifies its code as BSD-3-Clause. GSTools uses LGPL v3 and documents
a DWD station extract and a Cartopy border polygon for the example. Individual
molecular files, the exact station extract and the border still require a
dataset-specific provenance and rights decision. The transformed Iris input for
Task 389 also has unresolved file-level provenance. Keep repository and artifact
access within the approved team scope pending those reviews.
[SENSAAS](https://github.com/SENSAAS/sensaas) ·
[GSTools example](https://geostat-framework.readthedocs.io/projects/gstools/en/stable/examples/08_geo_coordinates/01_dwd_krige.html) ·
[Task 389 input provenance](TRACK_A2_REAL_TASK_PLAN.md)

## Approved acquisition — 18 November 2026

The user explicitly authorized the official archive transfer, checksum check,
selected database extraction and read-only inspection. The transfer used the
refreshed metadata file `data/raw/pilot-20261117/zenodo-metadata.json` and its
official HTTPS file URL; no credentials were used.

| Artifact/check | Observed result |
|---|---|
| Archive size | 415,649,384 bytes |
| Publisher MD5 | Verified: `a8c528be034878b166aa591f5eaa5378` |
| Archive SHA-256 | `14cd6056c20cd2b582388945378c329d6c321b3a4fd2891976044ff3befbc61d` |
| Extracted database size | 1,492,819,968 bytes |
| Database SHA-256 | `069e379dd8754638f3943aef0734ab5ca9914f86797fbe9adddc99cfac37185e` |
| Observed schema SHA-256 | `2ab602e670e8e639fb1971c1c417dc6a51522f33c0891e25a4914d9e77fe31ea` |
| Integrity / schema | `PRAGMA integrity_check`: `ok`; 24 tables; all row counts measured |

Receipts: [download](../reports/zenodo-20261118/download-attempt-01.json),
[extraction](../reports/zenodo-20261118/extraction.json),
[inspection](../reports/zenodo-20261118/inspection.json),
[SQL and sample metadata](../reports/zenodo-20261118/cohort-audit-v4.json).
The database was unchanged across inspection/analysis. Five archived source files
were read as text/JSON to establish flag/filter semantics; hashes are in the
[source receipt](../reports/zenodo-20261118/source-inspection.json). None was executed.
Raw ZIP, SQLite and source excerpts remain ignored. Only authored aggregate
reports, schema metadata and provenance are prepared for local review.

CC0 record metadata, the internal GPL v3 notice, repository licenses and
third-party data rights remain distinct. This approval covers local acquisition
and analysis; it does not establish redistribution rights or authorize execution.

## Historical metadata observations — 16 November 2026

The table below records what had been accessed by 16 November. Its Zenodo
database row was superseded by the explicitly approved acquisition and read-only
inspection documented above on 18 November; the historical entry is retained
to preserve provenance.

| Object | Observed source/version | Access performed | License / limitations |
|---|---|---|---|
| D3 workflow | [GitHub](https://github.com/OSU-NLP-Group/D3-Gym), SHA in sources/d3_upstream.json | Selected text files through the connector; never executed | MIT LICENSE inspected; does not automatically cover other repositories' datasets |
| D3 metadata | [Hugging Face](https://huggingface.co/datasets/osunlp/D3-Gym) | Page only; no table retrieved | MIT dataset card; includes eval_script, so never give the complete table to a solver |
| D3 images | hananemoussa/d3-gym:task_<id> | No image retrieved | Per-task digest/size/rights UNKNOWN |
| Samuel–Mietchen v2 | [Zenodo 8226725](https://zenodo.org/records/8226725), DOI 10.5281/zenodo.8226725 | API JSON, ZIP directory and two small documents via HTTP Range | Record metadata license.id=cc-zero; internal LICENSE header GNU GPL v3; preserve this distinction |
| Real database | Member identified in the Zenodo receipt | No SQLite content read or extracted | Actual schema, license categories and content rights require verification after approval |
| Local fixtures | tests/fixtures/ and experiments/configs/miniature_funnel.json | Authored and tested locally | SYNTHETIC; no external scientific dataset |

Declared archive size: **415,649,384 bytes**; publisher checksum
`md5:a8c528be034878b166aa591f5eaa5378` is metadata, not a verified full-archive hash.
Located member:
`computational-reproducibility-pmc/computational-reproducibility-pmc/analyses/db.sqlite`,
**1,492,819,968 bytes** uncompressed, **294,831,288 bytes** compressed.
The archive directory lists 634 members. The first inspection transferred
121,428 bytes in 3 Range requests; the second, including README/LICENSE,
transferred 136,186 bytes in 9 requests. Neither retrieved the full ZIP or database.

The internal README documents 24 tables and the archaeology/analyses directories.
That is author documentation, not our introspection of the real database. The
GPL header does not establish the rights of every archived item. Source notebooks
and datasets need separate checks. The three authors have not selected a project
redistribution license.

Reviewed public metadata: [Zenodo receipt](sources/zenodo_8226725.json).
Raw responses remain in ignored data/raw/. No third-party material with unclear
rights has been staged. No upload, remote or publication has occurred.

## Refresh and pilot metadata — 17 November 2026

Fresh bounded public reads confirmed the Zenodo sizes/checksum declaration;
136,186 bytes in nine Range requests inspected 634 directory members and two small
documents. No DB bytes retrieved. See [fresh receipt](sources/zenodo_20261117_refresh.json).
The earlier full-archive hash remains unverified, and cc-zero metadata is distinct
from the internal GPL notice and individual notebook/data rights.

D3 official entries were retrieved at HF revision
8499689ac98882a7cac9b5ef9e93365cc37df57e, with response X-Revision checks and byte
hashes. Three selected task cards and source/current-license inspection references
are in [the pilot](../benchmarks/pilot/README.md); raw rows and public source text
snapshots remain ignored. The complete table contains evaluators and is curator
material. Current-source bytes are not substituted for unseen image inputs.

All selected image tags/digests/sizes were queried without pulling. Data licenses,
image-layer inventory, packaged source commits and dependency versions remain
unknown. Selected code license texts: SENSAAS BSD-3-Clause, OrthoFinder GPL v3,
GSTools LGPL v3; none grants blanket permission for all associated data.
Local feature-branch changes are uncommitted. The remote existed before this
session; nothing was uploaded or shared by this work.

## Read-only corpus findings and exploratory candidate selection — 18 November 2026

The approved local database (`data/raw/db.sqlite`) was extracted from the
415,649,384-byte archive; the extraction receipt pins its SHA-256 and size.
Read-only inspection verified the SQLite integrity, observed schema and archived
counts. Subsequent aggregate SQL recorded 27,271 notebooks, 1,203 clean-finish
flags and 879 identical-output flags; the alternative `reason IS NULL` and
`diff_count=0` criteria yield 1,287 and 947, including timeout-marked records.
These are measurements of archived metadata and historical execution flags,
not new notebook runs.

An additional query conditionally selected 426 distinct records using
`reason IS NULL`, `diff_count=0`, and the repository `license_key` values
`apache-2.0`, `bsd-2-clause`, `bsd-3-clause`, `cc-by-4.0`, `cc0-1.0`, and `mit`.
This **exploratory six-license hypothesis** partitions exactly into 400
clean-identical and 26 timeout-marked records with no overlap, unclassified
candidate or duplicate join row. The keys were not confirmed by Antonio and do
not establish rights for notebook contents, datasets, or redistribution.
Repository, article, notebook and dataset licenses remain separate questions.
See [the funnel definitions](FUNNEL_ANALYSIS.md) and
[versioned partition receipt](../reports/zenodo-20261118/exploratory-six-license-partition-v1.local.json).
No raw data or third-party source material was redistributed.


## Real image and notebook source follow-up — 18 November 2026

Task_95 uses the operator's existing local digest; no repeat pull occurred.
The user later explicitly approved task_88/task_290 immutable pulls for stopped
inspection. Only named inputs and source/configuration text were copied into
ignored mode-0700 curation directories. All three image instructions/evaluators
match pinned metadata; SENSAAS input hashes match the prior source snapshots.
No gold output was read/copied, and no raw dataset was added to public artifacts.
Local evaluation permission is distinct from redistribution rights.

The three Zenodo-selected notebooks were fetched at archived commits and matched
to Git blobs. Repository license files for pymCADRE (GPLv3) and CANA (MIT) were
read at those commits. read2tree_paper's complete pinned tree has no license file.
External scientific-data rights remain unverified. Notebook source was parsed,
never executed. Transfer hashes and sources are in
[public reads](../reports/task95-20261118/public-reads-v2.json),
[source audit](../reports/zenodo-20261118/notebook-source-audit-v2.json) and
[additional image audit](../reports/task95-20261118/additional-tasks-v1.json).
