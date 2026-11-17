# Data provenance and licensing — observations from 16 November 2026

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
