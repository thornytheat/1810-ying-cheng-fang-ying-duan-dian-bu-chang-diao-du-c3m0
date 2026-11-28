import numpy as np
from .contracts import screening_Scaling, screening_Support
from .derivations import screening_FEATURE_NAMES, screening_feature_facts, screening_signal_row, screening_scaled_inputs
from ..profile import screening_AREA_NAMES


def screening_as_matrix(rows):
    matrix = np.asarray([row.number for row in rows], dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[1] != len(screening_FEATURE_NAMES):
        raise ValueError('需要非空且列宽一致的特征矩阵')
    if not np.isfinite(matrix).all():
        raise ValueError('报告含非有限特征')
    return matrix


def screening_learn_geometry(rows):
    matrix = screening_as_matrix(rows)
    screening_center = np.median(matrix, axis=0)
    screening_quantiles = np.quantile(matrix, [.15, .85], axis=0)
    screening_width = screening_quantiles[1] - screening_quantiles[0]
    screening_degenerate = screening_width <= 1e-9
    return screening_Scaling(tuple(screening_center), tuple(np.where(screening_degenerate, 1., screening_width)),
                   tuple(name for name, screening_closed in zip(screening_FEATURE_NAMES, screening_degenerate, strict=True) if screening_closed), len(matrix))


def screening_to_standard(matrix, geometry):
    return (np.asarray(matrix, dtype=np.float64) - geometry.centers) / geometry.scales


def screening_support_check(row, geometry, seen_areas):
    screening_standard = screening_to_standard(row.number, geometry)
    screening_raw_positions = screening_scaled_inputs(row.source_values)
    screening_reasons = []
    screening_novel = [screening_FEATURE_NAMES[i] for i, screening_position in enumerate(screening_raw_positions) if not -.18 <= screening_position <= 1.18]
    if screening_novel:
        screening_reasons.append('OUTSIDE_READING_ENVELOPE')
    if row.area not in seen_areas:
        screening_reasons.append('AREA_WITHOUT_HISTORY')
    screening_columns = tuple(screening_FEATURE_NAMES[i] for i in np.argsort(-np.abs(screening_standard), kind='stable')[:3])
    screening_distance = float(np.max(np.abs(screening_standard)))
    if screening_distance > 4.2:
        screening_reasons.append('OUTSIDE_TRAINING_SUPPORT')
    return screening_Support(screening_distance, tuple(screening_reasons), tuple(screening_novel) or screening_columns)


def screening_per_area(rows):
    rows = tuple(rows)
    return {name: sum(row.area == name for row in rows) for name in screening_AREA_NAMES}


def screening_perturbation_paths(ticket, geometry):
    from dataclasses import replace
    from ..profile import screening_FIELDS
    screening_origin = screening_signal_row(ticket)
    raw = screening_origin.source_values
    screening_positive = []
    screening_negative = []
    for screening_position, (field,screening_label,screening_lower,screening_upper) in enumerate(screening_FIELDS):
        screening_span = float(screening_upper)-float(screening_lower)
        screening_step = max(.01, screening_span*.04)
        screening_measure = raw[screening_position]
        screening_upper_perturbation = list(raw)
        screening_lower_perturbation = list(raw)
        screening_upper_perturbation[screening_position] = screening_measure + screening_step
        screening_lower_perturbation[screening_position] = max(0.,screening_measure-screening_step)
        screening_up = screening_signal_row(replace(ticket,readings=tuple(screening_upper_perturbation)))
        screening_down = screening_signal_row(replace(ticket,readings=tuple(screening_lower_perturbation)))
        screening_positive.append((field,screening_label,screening_measure,screening_upper_perturbation[screening_position],screening_up))
        screening_negative.append((field,screening_label,screening_measure,screening_lower_perturbation[screening_position],screening_down))
    screening_findings = []
    baseline = screening_to_standard(screening_origin.number,geometry)
    for screening_up,screening_down in zip(screening_positive,screening_negative,strict=True):
        screening_high_delta = screening_to_standard(screening_up[-1].number,geometry)-baseline
        screening_low_delta = screening_to_standard(screening_down[-1].number,geometry)-baseline
        screening_fields = tuple(screening_FEATURE_NAMES[screening_slot] for screening_slot,value in enumerate(screening_high_delta) if abs(value)>1e-8)
        screening_findings.append({'field':screening_up[0],'label':screening_up[1],'original':screening_up[2],'low':screening_down[3],'high':screening_up[3],
                         'lower_input':screening_down[-1].number,'upper_input':screening_up[-1].number,'affected':screening_fields,
                         'span_movement':float(np.linalg.norm(screening_high_delta-screening_low_delta))})
    return screening_findings


def screening_feature_quality(rows,geometry):
    samples = tuple(rows)
    matrix = screening_to_standard(screening_as_matrix(samples),geometry)
    screening_violations = []
    for screening_slot, name in enumerate(screening_FEATURE_NAMES):
        screening_column = matrix[:,screening_slot]
        screening_center = float(np.median(screening_column))
        screening_deviations = np.abs(screening_column-screening_center)
        screening_violations.append({'feature':name,'max_robust_distance':float(np.max(screening_deviations)),
                           'beyond_training_width':int(np.count_nonzero(screening_deviations>1.)),
                           'same_center':int(np.count_nonzero(screening_deviations<1e-6))})
    return screening_violations
def screening_summarize_feature_flags(rows, geometry, observed_areas):
    items = [screening_support_check(row,geometry,observed_areas) for row in rows]
    screening_counters = {}
    for screening_item in items:
        for screening_column in screening_item.contributing:
            if screening_item.reasons:
                screening_counters[screening_column] = screening_counters.get(screening_column,0) + 1
    return {'review_columns':screening_counters,'observed':len(items),'accepted':sum(screening_item.accepted for screening_item in items),
            'out_of_support':sum(not screening_item.accepted for screening_item in items)}
