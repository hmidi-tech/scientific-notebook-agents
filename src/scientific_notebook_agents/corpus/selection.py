"""Pre-execution ranking for rights-cleared scientific notebook candidates."""

from dataclasses import dataclass
from enum import StrEnum


class CandidateStatus(StrEnum):
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    READY = "READY"
    EXCLUDE = "EXCLUDE"


@dataclass(frozen=True)
class NotebookCandidate:
    notebook_id: str
    repository: str
    source_revision: str | None
    notebook_license: str | None
    data_license: str | None
    source_available: bool
    data_available: bool
    environment_reconstructable: bool
    scientific_output_clear: bool
    computational_feasible: bool
    historical_status: str
    notes: tuple[str, ...] = ()

    def eligibility(self) -> CandidateStatus:
        if self.historical_status == "EXCLUDE":
            return CandidateStatus.EXCLUDE
        if not self.source_available or not self.data_available:
            return CandidateStatus.REVIEW_REQUIRED
        if not self.notebook_license or not self.data_license:
            return CandidateStatus.REVIEW_REQUIRED
        if not self.source_revision:
            return CandidateStatus.REVIEW_REQUIRED
        if not all(
            (
                self.environment_reconstructable,
                self.scientific_output_clear,
                self.computational_feasible,
            )
        ):
            return CandidateStatus.REVIEW_REQUIRED
        return CandidateStatus.READY


def rank_candidates(candidates: list[NotebookCandidate]) -> list[dict]:
    """Rank without using execution or agent success as a selection signal."""
    ranks = []
    for candidate in candidates:
        score = 0
        score += 2 if candidate.source_available else 0
        score += 2 if candidate.data_available else 0
        score += 2 if candidate.notebook_license else 0
        score += 2 if candidate.data_license else 0
        score += 1 if candidate.environment_reconstructable else 0
        score += 1 if candidate.scientific_output_clear else 0
        score += 1 if candidate.computational_feasible else 0
        ranks.append(
            {
                "notebook_id": candidate.notebook_id,
                "repository": candidate.repository,
                "score": score,
                "status": candidate.eligibility().value,
                "notes": list(candidate.notes),
            }
        )
    return sorted(ranks, key=lambda row: (-row["score"], row["notebook_id"]))
