use numpy::{IntoPyArray, PyArray1, PyReadonlyArray1};
use pyo3::prelude::*;

/// LTTB (Largest-Triangle-Three-Buckets) downsampling.
///
/// Preserves the visual shape of the signal by maximising the triangle area
/// formed between the last selected point, a candidate point in the current
/// bucket, and the average of the next bucket.
///
/// # Arguments
/// * `x` - 1-D float64 array of x values (must be sorted ascending)
/// * `y` - 1-D float64 array of y values (same length as x)
/// * `threshold` - target number of output points (must be >= 3)
///
/// Returns (x_out, y_out) as two float64 arrays of length `threshold`.
#[pyfunction]
fn lttb_downsample<'py>(
    py: Python<'py>,
    x: PyReadonlyArray1<'py, f64>,
    y: PyReadonlyArray1<'py, f64>,
    threshold: usize,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
    let x = x.as_slice()?;
    let y = y.as_slice()?;
    let n = x.len();

    // Return original data if no downsampling needed
    if threshold == 0 || threshold >= n {
        return Ok((
            x.to_vec().into_pyarray_bound(py),
            y.to_vec().into_pyarray_bound(py),
        ));
    }

    // Degenerate case: just return first and last
    if threshold < 3 {
        return Ok((
            vec![x[0], x[n - 1]].into_pyarray_bound(py),
            vec![y[0], y[n - 1]].into_pyarray_bound(py),
        ));
    }

    let mut out_x = Vec::with_capacity(threshold);
    let mut out_y = Vec::with_capacity(threshold);

    // First point is always included
    out_x.push(x[0]);
    out_y.push(y[0]);

    let bucket_size = (n - 2) as f64 / (threshold - 2) as f64;
    let mut last_idx = 0usize;

    for i in 0..(threshold - 2) {
        // Bounds of the current bucket
        let curr_start = (i as f64 * bucket_size + 1.0) as usize;
        let curr_end = ((i + 1) as f64 * bucket_size + 1.0) as usize;
        let curr_start = curr_start.max(1);
        let curr_end = curr_end.min(n - 1);

        // Bounds of the next bucket (used to compute the reference average)
        let next_start = ((i + 1) as f64 * bucket_size + 1.0) as usize;
        let next_end = ((i + 2) as f64 * bucket_size + 1.0) as usize;
        let next_start = next_start.min(n - 1);
        let next_end = next_end.min(n);

        let next_count = (next_end - next_start) as f64;
        let avg_x: f64 = x[next_start..next_end].iter().sum::<f64>() / next_count;
        let avg_y: f64 = y[next_start..next_end].iter().sum::<f64>() / next_count;

        // Find the point in the current bucket with the largest triangle area
        let ax = x[last_idx];
        let ay = y[last_idx];
        let mut max_area = -1.0f64;
        let mut max_idx = curr_start;

        for j in curr_start..=curr_end {
            // Area of triangle (last, candidate, avg_next) — the 0.5 factor cancels in comparison
            let area = ((ax - avg_x) * (y[j] - ay) - (ax - x[j]) * (avg_y - ay)).abs();
            if area > max_area {
                max_area = area;
                max_idx = j;
            }
        }

        out_x.push(x[max_idx]);
        out_y.push(y[max_idx]);
        last_idx = max_idx;
    }

    // Last point is always included
    out_x.push(x[n - 1]);
    out_y.push(y[n - 1]);

    Ok((
        out_x.into_pyarray_bound(py),
        out_y.into_pyarray_bound(py),
    ))
}

/// MinMax downsampling.
///
/// Divides the signal into `n_out / 2` buckets and picks the min and max
/// sample from each bucket (in chronological order).  This preserves peaks
/// and troughs, which is critical for biomedical signals.
///
/// # Arguments
/// * `x` - 1-D float64 array of x values
/// * `y` - 1-D float64 array of y values
/// * `n_out` - target number of output points (must be even; actual output
///             may be slightly less if buckets are unequal)
///
/// Returns (x_out, y_out).
#[pyfunction]
fn minmax_downsample<'py>(
    py: Python<'py>,
    x: PyReadonlyArray1<'py, f64>,
    y: PyReadonlyArray1<'py, f64>,
    n_out: usize,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
    let x = x.as_slice()?;
    let y = y.as_slice()?;
    let n = x.len();

    if n_out == 0 || n_out >= n {
        return Ok((
            x.to_vec().into_pyarray_bound(py),
            y.to_vec().into_pyarray_bound(py),
        ));
    }

    let n_buckets = (n_out / 2).max(1);
    let bucket_size = n as f64 / n_buckets as f64;

    let mut out_x = Vec::with_capacity(n_out + 2);
    let mut out_y = Vec::with_capacity(n_out + 2);

    for i in 0..n_buckets {
        let start = (i as f64 * bucket_size) as usize;
        let end = (((i + 1) as f64 * bucket_size) as usize).min(n);

        if start >= end {
            continue;
        }

        let mut min_idx = start;
        let mut max_idx = start;

        for j in (start + 1)..end {
            if y[j] < y[min_idx] {
                min_idx = j;
            }
            if y[j] > y[max_idx] {
                max_idx = j;
            }
        }

        // Emit in chronological order so the line doesn't cross itself
        if min_idx == max_idx {
            out_x.push(x[min_idx]);
            out_y.push(y[min_idx]);
        } else if min_idx < max_idx {
            out_x.push(x[min_idx]);
            out_y.push(y[min_idx]);
            out_x.push(x[max_idx]);
            out_y.push(y[max_idx]);
        } else {
            out_x.push(x[max_idx]);
            out_y.push(y[max_idx]);
            out_x.push(x[min_idx]);
            out_y.push(y[min_idx]);
        }
    }

    Ok((
        out_x.into_pyarray_bound(py),
        out_y.into_pyarray_bound(py),
    ))
}

/// M4 downsampling.
///
/// Divides the signal into `n_out / 4` buckets and keeps, from each bucket,
/// the first, last, minimum, and maximum sample (deduplicated, in
/// chronological order). Like MinMax this preserves peaks and troughs, but
/// it also preserves each bucket's boundary samples — at the cost of up to
/// twice the point budget per bucket for the same visual bucket resolution.
///
/// # Arguments
/// * `x` - 1-D float64 array of x values
/// * `y` - 1-D float64 array of y values
/// * `n_out` - target number of output points (multiple of 4 recommended;
///             actual output may be less if some buckets have fewer than
///             4 distinct samples)
///
/// Returns (x_out, y_out).
#[pyfunction]
fn m4_downsample<'py>(
    py: Python<'py>,
    x: PyReadonlyArray1<'py, f64>,
    y: PyReadonlyArray1<'py, f64>,
    n_out: usize,
) -> PyResult<(Bound<'py, PyArray1<f64>>, Bound<'py, PyArray1<f64>>)> {
    let x = x.as_slice()?;
    let y = y.as_slice()?;
    let n = x.len();

    if n_out == 0 || n_out >= n {
        return Ok((
            x.to_vec().into_pyarray_bound(py),
            y.to_vec().into_pyarray_bound(py),
        ));
    }

    let n_buckets = (n_out / 4).max(1);
    let bucket_size = n as f64 / n_buckets as f64;

    let mut out_x = Vec::with_capacity(n_out + 4);
    let mut out_y = Vec::with_capacity(n_out + 4);

    for i in 0..n_buckets {
        let start = (i as f64 * bucket_size) as usize;
        let end = (((i + 1) as f64 * bucket_size) as usize).min(n);

        if start >= end {
            continue;
        }

        let first_idx = start;
        let last_idx = end - 1;
        let mut min_idx = start;
        let mut max_idx = start;

        for j in (start + 1)..end {
            if y[j] < y[min_idx] {
                min_idx = j;
            }
            if y[j] > y[max_idx] {
                max_idx = j;
            }
        }

        // Chronological order, deduplicated (a bucket with < 4 distinct
        // samples would otherwise repeat a point, e.g. first == min).
        let mut idxs = [first_idx, min_idx, max_idx, last_idx];
        idxs.sort_unstable();
        let mut prev: Option<usize> = None;
        for &idx in idxs.iter() {
            if prev == Some(idx) {
                continue;
            }
            out_x.push(x[idx]);
            out_y.push(y[idx]);
            prev = Some(idx);
        }
    }

    Ok((
        out_x.into_pyarray_bound(py),
        out_y.into_pyarray_bound(py),
    ))
}

// The function name must match the last segment of `module-name` in
// pyproject.toml ("plothero._core") — PyO3 derives the PyInit_<name> symbol
// Python's import machinery looks for from this name, not from the crate name.
#[pymodule]
fn _core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(lttb_downsample, m)?)?;
    m.add_function(wrap_pyfunction!(minmax_downsample, m)?)?;
    m.add_function(wrap_pyfunction!(m4_downsample, m)?)?;
    Ok(())
}
