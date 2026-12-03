# Task 95 scientific review

The audit rehashed all 21 sealed predictions, bound each to its prepared and native
receipts, rechecked the pinned input, instruction and source hashes, reproduced the
Decimal reference byte for byte and applied an independent strict policy. The native
decisions come from the 18 November Docker receipts. Human review is pending.
[Full audit](../reports/task95-20261118/scientific-review-v1.json) ·
[21-row review matrix](../reports/task95-20261118/scientific-review-v1.csv)

| Frozen label | Controls | Native accepted | Native rejected | Strict v1 accepted | Strict v1 rejected |
|---|---:|---:|---:|---:|---:|
| Positive | 2 | 2 | 0 | 2 | 0 |
| Authored contract negative | 17 | 3 | 14 | 0 | 17 |
| Review required | 2 | 2 | 0 | 0 | 2 |

The instruction requests the supplied coordinate transformation and an output
maintaining the original PDB format. Applying the transformation alone implies
keeping atom correspondence and topology. The three labelled findings concern
that scoped contract.

- **Atom identity.** The first HETATM, serial 1, changes its name field from
  ` O  ` to ` XX ` in columns 13–16. Everything else on the line is identical.
  The element field is blank in both files. This is a change to an atom label
  that downstream code may use as identity. Its chemical interpretation and
  impact are unmeasured. [wwPDB coordinate format](https://www.wwpdb.org/documentation/file-format-content/format33/sect9.html)
- **Connectivity.** The single changed CONECT record links absent serials 9999
  and 9998 in place of the recorded pair 1 and 16. The 60 original coordinate
  serials resolve the original connectivity fields. [wwPDB connectivity format](https://www.wwpdb.org/documentation/file-format-content/format33/sect10.html)
- **Coordinate layout.** All 60 coordinate records have invalid fixed columns
  31–54. The appended triples match the reference. The recorded native
  reason identifies an alternative token parse. A whitespace reader may recover
  the same numbers while a fixed-column PDB reader cannot. [wwPDB coordinate format](https://www.wwpdb.org/documentation/file-format-content/format33/sect9.html)

## Numerical verification

The 4 × 4 matrix has a homogeneous last row. The binary64 determinant is
1.0000000000000016 and the maximum defect in the orthogonality check is
1.3323 × 10⁻¹⁵. The translation vector is approximately (−5.70653, 6.44563,
−7.58064) Å. The Decimal implementation applies the matrix to column vectors.
For errors `e_i = predicted_i − expected_i`, RMSD is
`sqrt(sum(dot(e_i, e_i)) / N)`. Round-half-even to 0.001 Å limits each
component error to 0.0005 Å, hence the Euclidean bound of 0.00086603 Å.
The sum of the two endpoint bounds constrains each absolute distance change.
Measured vector RMSD is 0.00051026 Å, maximum atom error is 0.00068840 Å
and maximum distance change is 0.00122918 Å. The third place in the output
improves precision over the source's two-place coordinate fields.

The nominal 0.5 Å single-atom displacement would contribute
`0.5 / sqrt(60) = 0.06454972 Å` in isolation. The observed RMSD is 0.06461143 Å
against the unrounded reference, with maximum error 0.50046283 Å. This supports
reporting the local maximum alongside the average. Scientific acceptability is
a separate human decision. The altered REMARK remains review-required as well.

## Independent policy and review

Task 95 strict v1 combines the existing record-preserving geometry policy with
finite F8.3 output fields, unique coordinate serials, and syntactically valid
CONECT references that resolve. It accepts both LF and CRLF. This small-molecule
policy applies to this artifact contract and tested variants. It requires
preserved non-coordinate records and rejects equivalent molecular
representations that change that serialization. A general PDB validator needs
other format cases and domain-approved tolerances. The native evaluator is
still the fixed-image baseline.

Reviewers should trace the three disputed artifacts to their frozen hashes,
assess atom naming and connectivity against the task's coordinate-only scope,
consider allowed serializations and decide the minimum output precision and
local coordinate tolerance. They should record decisions in a new annotation
layer, including the two open cases. The result describes three observed
contract false acceptances on 17 purposively selected negatives. It supports
neither a benchmark-wide rate nor a population confidence interval.
