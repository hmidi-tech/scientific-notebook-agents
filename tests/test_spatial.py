import numpy as np
import pytest
from scipy.spatial.distance import cdist

from scientific_notebook_agents.evaluation.spatial import (
    RADIUS_KM,
    design,
    scores,
    spherical,
    xyz,
)


def test_spatial_design_and_spherical_kernel_are_deterministic():
    positions = np.array([[51.3, 10.3], [52.3, 11.3]])
    assert np.array_equal(design(positions), np.array([[1.0, 0.0], [1.0, 1.0]]))
    assert spherical(np.array([0.0, 250.0, 1000.0]), 500.0) == pytest.approx([1.0, 0.3125, 0.0])


def test_xyz_output_is_symmetric_and_finite():
    positions = np.array([[47.0, 5.0], [56.1, 16.1]])
    sites = xyz(positions)
    distances = cdist(sites, sites)
    assert sites.shape == (2, 3)
    assert np.isfinite(sites).all()
    assert np.allclose(distances, distances.T)
    assert np.allclose(np.linalg.norm(sites, axis=1), RADIUS_KM)


def test_scores_reject_shape_and_nonfinite_inputs():
    assert scores(np.array([1.0, 3.0]), np.array([1.0, 1.0])) == {
        "rmse": pytest.approx(1.4142135623730951),
        "mae": 1.0,
    }
    with pytest.raises(ValueError):
        scores(np.array([1.0]), np.array([1.0, 2.0]))
    with pytest.raises(ValueError):
        scores(np.array([np.nan]), np.array([1.0]))


@pytest.mark.parametrize(
    "positions",
    [
        np.empty((0, 2)),
        np.array([[91.0, 10.0]]),
        np.array([[51.0, 181.0]]),
        np.array([[51.0, np.nan]]),
    ],
)
def test_xyz_rejects_empty_or_invalid_coordinates(positions):
    with pytest.raises(ValueError):
        xyz(positions)
