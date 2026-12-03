# Real corpus analysis — 18 November 2026

The approved Zenodo v2 database has been downloaded, checksum-verified and
inspected read-only. These are measurements of archived records. **No notebook
was rerun, and no new output reproduction or recovery was measured.**

## Results and definitions

| Criterion | Distinct notebooks | Previous denominator | Interpretation |
|---|---:|---:|---|
| Stored notebook records | 27,271 | 27,271 | `notebooks.id` |
| Finished without timeout or exception | 1,203 | 27,271 | `(executions.processed & 44) = 32` |
| Same upstream outputs, among finished | 879 | 1,203 | Additionally `(processed & 16) = 16` |
| Missing execution reason, exploratory alternative | 1,287 | 27,271 | `reason IS NULL`; not a success guarantee |
| Missing reason and zero recorded differences | 947 | 1,287 | Additionally `diff_count = 0`; not a completion guarantee |
| Antonio's permissively licensed stage | NOT_ESTABLISHED | His proposed 947 | Allowlist, scope and original SQL still required |

The first three counts agree with the [published article](https://academic.oup.com/gigascience/article/doi/10.1093/gigascience/giad113/7516267).
The alternative was investigated after observing 1,287 NULL reasons; it is an
**exploratory explanation**, not a preregistered result or proof of Antonio's SQL.
No filter was adjusted to achieve a target count.

The archived `archaeology/consts.py` defines E_EXCEPTION=4, E_TIMEOUT=8,
E_SAME_RESULTS=16 and E_EXECUTED=32. The archived
`analyses/analysis_helpers_executions.py:get_repro_finished/get_repro_same`
implements the bit predicates above. We read these files as text; no archived
module or notebook was executed. Their hashes and exact member paths are in the
[source receipt](../reports/zenodo-20261118/source-inspection.json).

### The discrepancy includes timeout-marked records

| `processed` among NULL-reason records | Stored interpretation | Notebooks | Zero `diff_count` |
|---|---|---:|---:|
| 35 | Executed, no timeout/exception, different results | 324 | 0 |
| 43 | Executed plus TIMEOUT, different results | 16 | 0 |
| 51 | Executed and SAME_RESULTS, no timeout/exception | 879 | 879 |
| 59 | Executed, SAME_RESULTS and TIMEOUT | 68 | 68 |

Thus 1,287 includes **84 timeout-marked records**, and 947 includes **68**.
The differences from 1,203/879 are exactly those sets in this database. We have
not independently checked whether the original timeout flags accurately describe
execution. `E_SAME_RESULTS` alone is also unsafe: 7,094 records have it, including
6,215 that fail the clean-finish predicate. Zero differences cannot certify that
all intended cells executed.

## Units, keys and joins

The real schema contains 24 tables, including 27,271 notebooks, 17,965 executions,
5,240 repositories, 5,237 repository metadata rows, 3,467 articles and 890,096
cells. Full table counts, columns, foreign keys and indexes are in the
[inspection receipt](../reports/zenodo-20261118/inspection.json).
`PRAGMA integrity_check` returned `ok`; the file remained unchanged.

- Notebook IDs and execution IDs are nonnull and unique. There is exactly one
  execution row per represented notebook in this export, so any-versus-latest
  selection does not change these counts. The schema supplies no execution timestamp.
- All 17,965 execution records have `skip=0`; skip filtering does not explain the
  discrepancy. There are 7,618 mode-3 and 10,347 mode-5 records.
- No orphan execution/notebook/repository-metadata links or conflicting execution
  repository IDs were observed in the four joins audited. This is not a claim
  that every foreign key in all 24 tables was validated.
- Repository metadata is one-to-one where available; three repositories have no
  metadata row. LEFT JOIN preserves missing license information.
- The archived readable/nonempty notebook predicate selects 27,200, excluding
  71 zero-cell records. After excluding the explicit skipping reason, 15,818
  active attempts remain. Retaining NULL reasons matches the archived pandas
  inequality; SQL `reason != ...` alone would silently drop them.
- All funnel stages retain raw rows, distinct IDs, duplicate counts and previous/
  total denominators. All measured funnel duplicate counts are zero here.

The dependency stage needs careful wording: `processed>0` with the archived
active-attempt filter gives 1,940 mode-3 records (declared dependencies) and 8,449
mode-5 records (the helper's non-declared-dependency route). One mode-5 record has
`<Read notebook error>`; excluding it leaves 10,388. This arithmetic matches the
published intermediate count but does not establish that 10,388 installations
occurred. The helper's named `get_total_installed_dependencies` uses mode 3 only.
Retain this distinction when describing the paper's denominator.

## Licensing remains a separate question

The 879 clean identical records include 229 NULL and 169 `other` repository
license keys. The exploratory 947 include 255 NULL and 179 `other`. These are
observed metadata categories, not a rights determination. Full distributions
are retained in the aggregate receipt. No allowlist was chosen to reproduce 426.
Repository licenses, article licenses and the rights to external datasets remain
separate. The Zenodo metadata CC0 label and archive GPL notice do not establish
all underlying data rights; no third-party material has been redistributed.

### Later exploratory six-license partition — 18 November 2026

The following analysis postdates the aggregate receipt above. It tests an
**exploratory selection hypothesis**, not Antonio's approved licensing policy:

```sql
WHERE e.reason IS NULL
  AND e.diff_count = 0
  AND d.license_key IN (
    'apache-2.0', 'bsd-2-clause', 'bsd-3-clause',
    'cc-by-4.0', 'cc0-1.0', 'mit'
  )
```

The query joins `notebooks` to `executions` by notebook ID and LEFT JOINs
`repository_data` by repository ID. The exact candidate classification is:

- clean-identical: `(processed & 44) = 32 AND (processed & 16) = 16`;
- timeout-marked: `(processed & 8) = 8`.

The read-only query returned **426 joined rows and 426 distinct notebook IDs**:
400 clean-identical (all `processed=51`) and 26 timeout-marked (all
`processed=59`). The sets have **zero overlap**, **zero unclassified candidates**,
and **zero duplicate join rows**. This verifies an exact partition conditional
on the stated exploratory license selection and SQL predicates; it does not
verify that these six keys were Antonio's intended allowlist, that repository
metadata accurately licenses notebook/data contents, or that redistribution is
permitted. No cohort configuration was redefined. The non-overwriting query and
results are recorded in
[the exploratory partition receipt](../reports/zenodo-20261118/exploratory-six-license-partition-v1.local.json).

The earlier statement that no allowlist had been selected to investigate 426
describes the preceding aggregate audit and is superseded only by this
explicitly exploratory follow-up. The approved definition remains unknown.

## Reproduction and evidence

Three version-1 definitions are pinned to the observed database and schema:
[all-record flags](../experiments/configs/zenodo_8226725_all_flags_v1.json),
[archived active cohort](../experiments/configs/zenodo_8226725_active_v1.json), and
[exploratory NULL-reason cohort](../experiments/configs/zenodo_8226725_null_reason_v1.json).
The existing read-only funnel engine checks their hashes before SQL.

```bash
python scripts/corpus_readiness.py --database data/raw/db.sqlite --profile --output reports/inspection.new.local.json
python scripts/zenodo_audit.py --output reports/cohort-audit.new.local.json
```

The audit refuses to replace a previous receipt. SQL has a 60-second aggregate
budget and 1,000-row output cap; funnel queries retain the existing five-second
transaction budget. The final [cohort audit](../reports/zenodo-20261118/cohort-audit-v4.json)
contains 14 aggregate queries and three funnels. Earlier v1/v2/v3 run receipts are
preserved; the v4 receipt includes the metadata sample and final script hash. Download and
extraction receipts are in the same directory. All raw data remain ignored.

Next scientific steps: confirm Antonio's exact SQL, timeout handling and license
allowlist; select a reviewed failure-stratified notebook sample; recover original
notebooks/data with provenance; obtain an isolated execution environment and
approval before any baseline or recovery run. Real reruns remain `NOT_RUN`.


## Current recheck and measured figure — 18 November 2026

A new read-only audit reproduces all three versioned funnels and 14 aggregate
queries with unchanged database identity. See [v6 audit](../reports/zenodo-20261118/cohort-audit-v6.local.json)
and [integrity recheck](../reports/zenodo-20261118/inspection-v3.local.json).
The [figure and denominator table](../reports/figures/pilot-20261118-v2/figure-provenance.json)
use these measurements; they do not depict new notebook executions.
Original source inspection now covers all three selected notebooks; see
[the notebook protocol](NOTEBOOK_PROTOCOL.md). Execution/recovery is still NOT_RUN.
