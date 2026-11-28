from collections import defaultdict
from statistics import mean, median
from .calibration import screening_calibrate, screening_residual_radius
from .contracts import screening_Validation, screening_IntervalAudit


def screening_benchmark(labels, classification):
    screening_settled = [screening_label for screening_label in labels if screening_label is not None]
    if not screening_settled:
        raise ValueError('参考线缺少成熟结果')
    return mean(screening_settled) if classification else median(screening_settled)


def screening_average_precision(points):
    screening_total = sum(screening_actual == 1 for _, screening_actual in points)
    if not screening_total:
        return None
    screening_buckets = defaultdict(list)
    for screening_estimate, screening_actual in points:
        screening_buckets[screening_estimate].append(screening_actual)
    screening_considered = screening_retrieved = 0
    screening_result = 0.0
    for screening_score in sorted(screening_buckets, reverse=True):
        screening_group = screening_buckets[screening_score]
        screening_hits = int(sum(screening_group))
        screening_retrieved += screening_hits
        screening_considered += len(screening_group)
        screening_result += screening_hits / screening_total * screening_retrieved / screening_considered
    return screening_result


def screening_evaluate(pairs, mapping, baseline, classification):
    screening_by_area = defaultdict(list)
    for raw, row in pairs:
        if row.target is None or row.censored:
            continue
        screening_estimate = mapping.apply(raw)
        low, high = mapping.band(raw)
        screening_by_area[row.area].append((screening_estimate, row.target, low <= row.target <= high))
    rows = [screening_record for screening_group in screening_by_area.values() for screening_record in screening_group]
    screening_loss = lambda guess, screening_actual: (guess-screening_actual)**2 if classification else abs(guess-screening_actual)
    screening_strata = tuple({'area': area, 'n': len(records), 'loss': round(mean(screening_loss(e, y) for e, y, _ in records), 6),
                    'covered': sum(screening_covered for _, _, screening_covered in records)} for area, records in sorted(screening_by_area.items()))
    return screening_Validation('Brier' if classification else 'MAE',
                      mean(screening_loss(screening_estimate, screening_actual) for screening_estimate, screening_actual, _ in rows) if rows else None,
                      mean(screening_loss(baseline, screening_actual) for _, screening_actual, _ in rows) if rows else None,
                      len(rows), sum(y == 1 for _, y, _ in rows) if classification else 0,
                      sum(screening_overlap for _, _, screening_overlap in rows),
                      screening_average_precision([(e,y) for e,y,_ in rows]) if classification else None, screening_strata)


def screening_audit_intervals(pairs, mapping, intervals, classification, target=.80):
    """留出窗复核选定区间：已恢复在区间内计覆盖，在区间外计漏掉；
    未恢复（截尾）若停留已超过区间上限计漏掉，其余记未知。合规线为覆盖率达 target。"""
    by_area = {interval.area: interval for interval in intervals}
    global_radius = mapping.radius
    covered = missed = unknown = 0
    buckets = defaultdict(lambda: {'n': 0, 'covered': 0, 'missed': 0, 'unknown': 0, 'radius': 0.})
    for raw, row in pairs:
        if row.target is None:
            continue
        interval = by_area.get(row.area)
        radius = interval.radius if interval is not None else global_radius
        low, high = (interval.band(mapping.apply(raw), classification) if interval is not None
                     else (max(0., mapping.apply(raw)-radius), mapping.apply(raw)+radius))
        record = buckets[row.area]
        record['n'] += 1
        record['radius'] = radius
        if row.censored:
            if row.target > high + 1e-12:
                missed += 1
                record['missed'] += 1
            else:
                unknown += 1
                record['unknown'] += 1
        elif low - 1e-12 <= row.target <= high + 1e-12:
            covered += 1
            record['covered'] += 1
        else:
            missed += 1
            record['missed'] += 1
    settled = covered + missed
    coverage = covered / settled if settled else None
    strata = tuple({'area': area, 'n': record['n'], 'radius': round(record['radius'], 6),
                    'covered': record['covered'], 'missed': record['missed'], 'unknown': record['unknown'],
                    'coverage': record['covered'] / (record['covered'] + record['missed']) if record['covered'] + record['missed'] else None,
                    'compliant': record['covered'] + record['missed'] > 0 and record['covered'] / (record['covered'] + record['missed']) >= target}
                   for area, record in sorted(buckets.items()))
    return screening_IntervalAudit(target, covered, missed, unknown, coverage,
                                   bool(coverage is not None and coverage >= target), strata)


def screening_audit_residuals(pairs,calibration):
    from statistics import median
    residuals = [(calibration.apply(screening_score)-row.target,row.area) for screening_score,row in pairs
                 if row.target is not None and not row.censored]
    if not residuals:
        return {'median':None,'bias':None,'coverage':None,'bands':[]}
    screening_buckets = []
    for area in sorted({name for _,name in residuals}):
        screening_signed = [screening_error for screening_error,name in residuals if name==area]
        screening_inside = sum(abs(screening_error)<=calibration.radius+1e-12 for screening_error in screening_signed)
        screening_buckets.append({'area':area,'observed':len(screening_signed),'bias':mean(screening_signed),
                        'covered':screening_inside,'overestimate':sum(screening_error>0 for screening_error in screening_signed),
                        'underestimate':sum(screening_error<0 for screening_error in screening_signed)})
    screening_global_error = [screening_error for screening_error,_ in residuals]
    return {'median':median(screening_global_error),'bias':mean(screening_global_error),'bands':screening_buckets,
            'coverage':sum(row['covered'] for row in screening_buckets)/len(screening_global_error)}


def screening_reliability_points(pairs,mapping):
    screening_effective = [(mapping.apply(screening_score),row.target) for screening_score,row in pairs if row.target is not None and not row.censored]
    if not mapping.classification:
        return []
    screening_bins = [[] for _ in range(5)]
    for screening_projection,screening_actual in screening_effective:
        screening_bins[min(4,int(screening_projection*5))].append((screening_projection,screening_actual))
    screening_reliability = []
    for screening_index,points in enumerate(screening_bins):
        if points:
            screening_avg_pred = mean(prediction for prediction,_ in points)
            screening_rate = mean(screening_actual for _,screening_actual in points)
        else:
            screening_avg_pred = screening_rate = None
        screening_reliability.append({'bin':screening_index,'bounds':[screening_index/5,(screening_index+1)/5],'n':len(points),
                            'predicted':screening_avg_pred,'observed':screening_rate,
                            'gap':abs(screening_avg_pred-screening_rate) if points else None})
    return screening_reliability
def screening_choose_operating_threshold(pairs,mapping,missed_cost=3.,false_cost=1.):
    if min(missed_cost,false_cost)<=0:
        raise ValueError('复核成本须为正')
    if not mapping.classification:
        return None
    labels = [(mapping.apply(screening_score),screening_point.target) for screening_score,screening_point in pairs if not screening_point.censored and screening_point.target is not None]
    if len({screening_label for _,screening_label in labels})<2:
        return None
    screening_cases = []
    for screening_level in (.15,.25,.35,.45,.55,.65,.75,.85):
        screening_missed = sum(screening_score<screening_level and screening_observed==1 for screening_score,screening_observed in labels)
        screening_unnecessary = sum(screening_score>=screening_level and screening_observed==0 for screening_score,screening_observed in labels)
        screening_cases.append({'threshold':screening_level,'missed':screening_missed,'unnecessary':screening_unnecessary,
                      'dispatch_loss':missed_cost*screening_missed+false_cost*screening_unnecessary})
    return {'minimum':min(screening_cases,key=lambda screening_item:(screening_item['dispatch_loss'],screening_item['missed'],screening_item['threshold'])),'grid':screening_cases}
