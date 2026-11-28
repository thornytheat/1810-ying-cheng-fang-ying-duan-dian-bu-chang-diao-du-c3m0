from collections import Counter
from .contracts import screening_ShiftReport
from .buckets import screening_column_shift, screening_fit_breaks, screening_hist_counts, screening_psi
from ..playback_features.service import screening_FEATURE_NAMES, screening_support_check
from ..profile import screening_AREA_NAMES


def screening_watch(reference, present, geometry):
    screening_known = {row.area for row in reference}
    screening_outside = Counter(row.area for row in present if not screening_support_check(row, geometry, screening_known).accepted)
    screening_old_areas = Counter(row.area for row in reference)
    screening_new_areas = Counter(row.area for row in present)
    screening_buckets = [screening_column_shift(name, [r.number[i] for r in reference], [r.number[i] for r in present])
               for i, name in enumerate(screening_FEATURE_NAMES)]
    screening_risk = sum(screening_outside.values())
    screening_areas = tuple({'area': name, 'training': screening_old_areas[name], 'current': screening_new_areas[name], 'outside': screening_outside[name],
                   'share_delta': round(screening_new_areas[name]/max(1,len(present))-screening_old_areas[name]/max(1,len(reference)), 5)}
                  for name in screening_AREA_NAMES)
    screening_maximum = max(screening_entry.divergence for screening_entry in screening_buckets)
    if not present:
        screening_level = 'EMPTY'
    elif screening_risk/len(present) > .25:
        screening_level = 'HIGH_OOD'
    elif screening_maximum >= .25:
        screening_level = 'WATCH_SHIFT'
    else:
        screening_level = 'STABLE'
    return screening_ShiftReport(tuple(sorted(screening_buckets,key=lambda row: (-row.divergence, row.column))), screening_areas, screening_level, len(present), screening_risk)


def screening_largest_contributors(report, take=3):
    if take < 1:
        raise ValueError('至少保留一列漂移证据')
    return tuple(screening_feature.public() for screening_feature in report.features[:take])


def screening_conditional_population(report, reference, present):
    # A global mix change can hide a stable process in each work area.
    screening_evidence = []
    for area in screening_AREA_NAMES:
        screening_previous = tuple(row for row in reference if row.area==area)
        current = tuple(row for row in present if row.area==area)
        if not screening_previous or not current:
            screening_evidence.append({'area':area,'state':'NO_PAIR','source':len(screening_previous),'present':len(current),'variables':[]})
            continue
        screening_components = []
        for screening_column, name in enumerate(screening_FEATURE_NAMES):
            source = [row.number[screening_column] for row in screening_previous]
            screening_delivered = [row.number[screening_column] for row in current]
            screening_candidate = screening_column_shift(name,source,screening_delivered)
            screening_overall = next(screening_item for screening_item in report.features if screening_item.column==screening_candidate.column)
            screening_components.append({'feature':name,'conditional_psi':screening_candidate.divergence,
                               'global_psi':screening_overall.divergence,'excess':screening_candidate.divergence-screening_overall.divergence})
        screening_evidence.append({'area':area,'state':'LOW_COUNTS' if min(len(screening_previous),len(current))<8 else 'COMPARABLE',
                         'source':len(screening_previous),'present':len(current),
                         'variables':sorted(screening_components,key=lambda screening_item:(-screening_item['conditional_psi'],screening_item['feature']))})
    return screening_evidence


def screening_isolate_mix(reference,present):
    screening_source_areas = Counter(screening_item.area for screening_item in reference)
    screening_current_areas = Counter(screening_item.area for screening_item in present)
    if not screening_source_areas or not screening_current_areas:
        return {'balance':0.,'focus':None,'rows':[]}
    screening_n_old,screening_n_new = sum(screening_source_areas.values()),sum(screening_current_areas.values())
    screening_entries = []
    for area in screening_AREA_NAMES:
        screening_previous = screening_source_areas[area]/screening_n_old
        current = screening_current_areas[area]/screening_n_new
        screening_entries.append({'area':area,'before':screening_previous,'now':current,'distance':abs(current-screening_previous)})
    screening_dominant = max(screening_entries,key=lambda screening_item:(screening_item['distance'],screening_item['area']))
    return {'balance':sum(screening_item['distance'] for screening_item in screening_entries)/2,'focus':screening_dominant['area'],'rows':screening_entries}


def screening_window_feedback(area, baseline, current, threshold=.25):
    from math import isfinite
    if threshold<=0 or not isfinite(threshold):
        raise ValueError('漂移报警线须为正有限值')
    baseline = [row for row in baseline if row.area==area]
    current = [row for row in current if row.area==area]
    if not baseline or not current:
        return []
    screening_identified = []
    for screening_column, name in enumerate(screening_FEATURE_NAMES):
        screening_score = screening_column_shift(name,[row.number[screening_column] for row in baseline],[row.number[screening_column] for row in current])
        if screening_score.divergence>=threshold:
            screening_identified.append(screening_score.public())
    return sorted(screening_identified,key=lambda screening_item:(-screening_item['psi'],screening_item['feature']))
def screening_paired_historical_reasons(present,geometry,reference):
    screening_known = {screening_record.area for screening_record in reference}
    screening_suspect = [screening_support_check(screening_record,geometry,screening_known) for screening_record in present]
    counts = Counter(code for screening_finding in screening_suspect for code in screening_finding.reasons)
    return {'items':len(screening_suspect),'review':sum(not screening_finding.accepted for screening_finding in screening_suspect),
            'reasons':dict(counts),'furthest':max((screening_item.novelty for screening_item in screening_suspect),default=0.)}

def screening_observable_shift_alerts(present, reference, geometry):
    current = tuple(present)
    screening_training = tuple(reference)
    screening_changes = screening_watch(screening_training,current,geometry)
    return [{'area':area,'alerts':screening_window_feedback(area,screening_training,current)} for area in screening_AREA_NAMES
            if any(screening_part['area']==area and screening_part['current']>=3 for screening_part in screening_changes.areas)]
