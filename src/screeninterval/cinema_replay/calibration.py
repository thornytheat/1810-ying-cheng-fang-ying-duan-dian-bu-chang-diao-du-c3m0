import math
import numpy as np
from .contracts import screening_Calibration


def screening_stable_probability(logits):
    return np.exp(-np.logaddexp(0.0, -np.asarray(logits, dtype=float)))


def screening_observed_pairs(pairs):
    return [(forecast, row.target) for forecast, row in pairs if row.target is not None and not row.censored]


def screening_residual_radius(residuals):
    residuals = sorted(float(abs(screening_error)) for screening_error in residuals)
    if not residuals:
        return 0.0
    screening_rank = min(len(residuals), math.ceil((len(residuals) + 1) * .80))
    return residuals[screening_rank - 1]


def screening_calibrate(pairs, classification):
    screening_known = screening_observed_pairs(pairs)
    if not screening_known:
        return screening_Calibration(0., 1., 1. if classification else 0., 0, 'NO_LABELS', classification)
    screening_estimated, screening_measured = np.asarray(screening_known, dtype=float).T
    if classification and len(set(screening_measured)) < 2:
        return screening_Calibration(0., 1., screening_residual_radius(screening_estimated-screening_measured), len(screening_known), 'SINGLE_CLASS', classification)
    if len(screening_known) < 8:
        return screening_Calibration(0., 1., screening_residual_radius(screening_estimated-screening_measured), len(screening_known), 'LOW_SUPPORT', classification)
    if classification:
        screening_limited = np.clip(screening_estimated, 1e-6, 1.-1e-6)
        logits = np.log(screening_limited / (1-screening_limited))
        screening_alternatives = []
        for screening_temp in (.70, .85, 1., 1.15, 1.4, 1.8):
            screening_probabilities = screening_stable_probability(logits / screening_temp)
            screening_alternatives.append((float(np.mean((screening_probabilities-screening_measured)**2)), abs(screening_temp-1.), screening_temp))
        screening_temperature = min(screening_alternatives)[2]
        screening_shaped = screening_stable_probability(logits / screening_temperature)
        screening_spread = float(np.var(screening_shaped))
        screening_slope = float(np.clip(np.mean((screening_shaped-screening_shaped.mean()) * (screening_measured-screening_measured.mean())) / (screening_spread+.022), .50, 1.35))
        screening_bias = float((screening_measured.mean() - screening_slope * screening_shaped.mean())*.65)
        # Keep the exported calibrator affine in raw probability and compare on the calibrator window.
        screening_candidate = np.clip(screening_bias+screening_slope*screening_estimated, 0., 1.)
        if np.mean((screening_candidate-screening_measured)**2) >= np.mean((screening_estimated-screening_measured)**2):
            screening_bias, screening_slope, screening_candidate = 0., 1., screening_estimated
        return screening_Calibration(screening_bias, screening_slope, screening_residual_radius(screening_candidate-screening_measured), len(screening_known), 'AFFINE_VALIDATED', True)
    screening_bias = float(np.median(screening_measured-screening_estimated))
    return screening_Calibration(screening_bias, 1., screening_residual_radius(screening_measured-screening_estimated-screening_bias), len(screening_known), 'RESIDUAL_VALIDATED', False)
