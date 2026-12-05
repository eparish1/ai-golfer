"""Bounded slope-continuous elevation interpolation on a regular DEM grid.

This reconstructs between samples, not beyond the raster or below its source
resolution. Tangents at local extrema are zero, so steep banks and crests do
not sprout oscillations like they can with unconstrained bicubic interpolation.
"""
import numpy as np


def _axis(grid, coordinates):
    """Monotone cubic Hermite interpolation along the last axis."""
    delta = np.diff(grid, axis=-1)
    tangents = np.empty_like(grid)
    tangents[..., 0], tangents[..., -1] = delta[..., 0], delta[..., -1]
    left, right = delta[..., :-1], delta[..., 1:]
    # Uniform sample spacing: the harmonic mean of adjacent slopes is the
    # PCHIP tangent. A sign change or a flat interval gets a zero tangent.
    same_sign = ((left > 0) & (right > 0)) | ((left < 0) & (right < 0))
    tangents[..., 1:-1] = np.divide(
        2. * left * right, left + right, out=np.zeros_like(left), where=same_sign,
    )
    index = np.minimum(coordinates.astype(np.intp), grid.shape[-1] - 2)
    u = coordinates - index
    v = 1. - u
    lo = grid[..., index]
    hi = grid[..., index + 1]
    # Use the local difference form; flat cells stay exactly flat.
    # A small clip absorbs floating-point roundoff at interval endpoints.
    value = lo + u*u*(3. - 2.*u)*(hi-lo) + u*v*(v*tangents[..., index] - u*tangents[..., index+1])
    return np.clip(value, np.minimum(lo, hi), np.maximum(lo, hi))


def monotone_resample(grid, size):
    """Densify a rectangular grid to size × size with identical extents.

    Each reconstructed point lies within the elevation range of the original
    four cell corners. The full-size output should sample at least as densely
    as the DEM along both axes; this is not an antialiasing downsampler.
    """
    grid = np.asarray(grid, dtype=np.float64)
    if grid.ndim != 2 or min(grid.shape) < 2 or size < max(grid.shape):
        raise ValueError("Monotone terrain interpolation requires a grid at least as fine as the DEM")
    if not np.isfinite(grid).all():
        raise ValueError("Monotone terrain interpolation requires finite elevations")
    rows, cols = grid.shape
    x = np.linspace(0., cols-1, size)
    y = np.linspace(0., rows-1, size)
    return _axis(_axis(grid, x).T, y).T
