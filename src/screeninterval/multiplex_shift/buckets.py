import numpy as np
from .contracts import screening_FeatureShift


def screening_hist_counts(values, cuts):
    screening_assignments = np.searchsorted(cuts, values, side='right')
    return np.bincount(screening_assignments, minlength=len(cuts)+1)


def screening_fit_breaks(values):
    if not len(values):
        raise ValueError('漂移参考窗为空')
    source = np.asarray(values, dtype=float)
    raw = np.quantile(source, [.10,.25,.5,.75,.90])
    if np.ptp(source)<1e-9:
        screening_center = float(source[0])
        return (screening_center-max(1e-8, abs(screening_center)*1e-7), screening_center+max(1e-8, abs(screening_center)*1e-7))
    return tuple(float(screening_bound) for screening_bound in np.unique(raw) if source.min() < screening_bound < source.max())


def screening_stabilized_distribution(counts):
    screening_padded = np.asarray(counts, dtype=float) + .5
    return screening_padded / screening_padded.sum()


def screening_psi(reference_counts, live_counts):
    if not sum(live_counts):
        return 0.0
    screening_ref = screening_stabilized_distribution(reference_counts)
    screening_new = screening_stabilized_distribution(live_counts)
    return float(np.sum((screening_new-screening_ref)*np.log(screening_new/screening_ref)))


def screening_column_shift(name, train, live):
    cuts = screening_fit_breaks(train)
    screening_old = screening_hist_counts(train, cuts)
    screening_new = screening_hist_counts(live, cuts)
    return screening_FeatureShift(name, screening_psi(screening_old,screening_new), len(train), len(live),
                        tuple(int(v) for v in screening_old), tuple(int(v) for v in screening_new), cuts)
