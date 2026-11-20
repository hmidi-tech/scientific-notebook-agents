from scientific_notebook_agents.corpus.selection import (
    CandidateStatus,
    NotebookCandidate,
    rank_candidates,
)


def test_candidate_ranking_requires_all_rights_and_reproducibility_facts():
    ready = NotebookCandidate(
        notebook_id="1",
        repository="owner/repo",
        source_revision="a" * 40,
        notebook_license="mit",
        data_license="cc-by-4.0",
        source_available=True,
        data_available=True,
        environment_reconstructable=True,
        scientific_output_clear=True,
        computational_feasible=True,
        historical_status="CLEAN",
    )
    unknown = NotebookCandidate(
        notebook_id="2",
        repository="owner/other",
        source_revision=None,
        notebook_license=None,
        data_license=None,
        source_available=True,
        data_available=False,
        environment_reconstructable=False,
        scientific_output_clear=False,
        computational_feasible=False,
        historical_status="UNKNOWN",
    )
    assert ready.eligibility() == CandidateStatus.READY
    assert unknown.eligibility() == CandidateStatus.REVIEW_REQUIRED
    ranked = rank_candidates([unknown, ready])
    assert ranked[0]["notebook_id"] == "1"


def test_excluded_candidate_never_ranked_ready():
    excluded = NotebookCandidate(
        notebook_id="242",
        repository="rionbr/CANA",
        source_revision="a" * 40,
        notebook_license="mit",
        data_license=None,
        source_available=True,
        data_available=False,
        environment_reconstructable=False,
        scientific_output_clear=False,
        computational_feasible=False,
        historical_status="EXCLUDE",
    )
    assert excluded.eligibility().value == "EXCLUDE"
