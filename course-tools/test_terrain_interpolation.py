"""The smoother must preserve DEM anchors and must not invent new extrema."""
import numpy as np
import pytest

from terrain_interpolation import _axis, monotone_resample


def test_square_grid_preserves_every_source_height():
    y, x = np.mgrid[:7, :7]
    grid = np.sin(x) + np.cos(y*.6)
    out = monotone_resample(grid, 61)
    np.testing.assert_allclose(out[::10, ::10], grid, atol=1e-13)


def test_plane_on_rectangular_grid_and_flat_water_are_exact():
    y, x = np.mgrid[:3, :7]
    out = monotone_resample(12. + .19*x - .7*y, 13)
    qy, qx = np.meshgrid(np.linspace(0, 2, 13), np.linspace(0, 6, 13), indexing="ij")
    np.testing.assert_allclose(out, 12. + .19*qx - .7*qy, atol=1e-13)
    assert np.all(monotone_resample(np.full((4, 5), 88.3), 13) == 88.3)


def test_sharp_bank_stays_inside_each_dem_cell_range():
    z = np.array([[2, 2, 2, 2], [2, 2, 8, 8], [2, 8, 2, 4]], dtype=float)
    smooth = monotone_resample(z, 49)
    for j in range(2):
        for i in range(3):
            cell = z[j:j+2, i:i+2]
            patch = smooth[24*j:24*j+25, 16*i:16*i+17]
            assert np.min(patch) >= np.min(cell)
            assert np.max(patch) <= np.max(cell)


def test_bank_slope_is_continuous_across_source_samples():
    h = 1e-6
    line = np.array([[0., .1, .8, 1.1, 1.32]])
    y = _axis(line, np.array([2.-h, 2., 2.+h]))[0]
    left, right = np.diff(y)/h
    assert abs(left-right) < 2e-6
    assert abs(left - (2*.7*.3)/(.7+.3)) < 2e-6


def test_unsupported_grids_fail_before_sampling():
    with pytest.raises(ValueError, match="at least as fine"):
        monotone_resample(np.zeros((3, 5)), 4)
    with pytest.raises(ValueError, match="finite"):
        monotone_resample([[0., 1.], [2., np.nan]], 5)
