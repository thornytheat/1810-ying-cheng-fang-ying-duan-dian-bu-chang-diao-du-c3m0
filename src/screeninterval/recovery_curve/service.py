from hashlib import sha256
from math import isfinite
import numpy as np
from .contracts import screening_Fitted
from .estimator import train
from ..profile import screening_ALGORITHM,screening_CLASSIFICATION
from ..playback_features.service import screening_as_matrix, screening_FEATURE_NAMES


def screening_fit(signals):
    screening_pool = tuple(signals)
    if len({row.reference for row in screening_pool})!=len(screening_pool):
        raise ValueError('训练存在重复单据')
    screening_matured = [r for r in screening_pool if r.target is not None and (screening_ALGORITHM=='survival' or not r.censored)]
    if len(screening_matured)<12:
        raise ValueError('训练至少需要 12 条已成熟单据')
    x = screening_as_matrix(screening_matured)
    y = np.asarray([row.target for row in screening_matured],dtype=float)
    if not np.isfinite(y).all() or (y<0).any():
        raise ValueError('训练标签非法')
    if screening_CLASSIFICATION and not set(y).issubset({0.,1.}):
        raise ValueError('分类标签必须为 0 或 1')
    censored = np.asarray([row.censored for row in screening_matured],dtype=bool)
    if screening_CLASSIFICATION and len(set(y))==1:
        screening_rate = float((y.sum()+1)/(len(y)+2))
        screening_callback = lambda matrix: np.full(len(matrix),screening_rate)
        screening_parameters = {'fallback':'SINGLE_CLASS_TRAINING','prior':screening_rate}
    else:
        screening_callback,screening_parameters = train(x,y,censored)
    screening_signature = sha256(np.asarray(np.column_stack((x,y,censored)),dtype='<f8').tobytes()).hexdigest()
    return screening_Fitted(screening_ALGORITHM,screening_callback,{**screening_parameters,'fit_sha256':screening_signature},len(screening_FEATURE_NAMES),screening_CLASSIFICATION,len(x))


def screening_paired(model, records):
    rows = tuple(records)
    if not rows:
        return ()
    screening_forecasts = model.batch(screening_as_matrix(rows))
    return tuple((float(screening_estimate),row) for screening_estimate,row in zip(screening_forecasts,rows,strict=True))


def screening_local_sensitivity(model, row, delta=.04):
    if not isfinite(delta) or delta<=0:
        raise ValueError('扰动尺度必须为正数')
    screening_origin = row.vector()
    screening_patterns = np.repeat(screening_origin[None,:],len(screening_origin),axis=0)
    screening_locations = np.arange(len(screening_origin))
    screening_patterns[screening_locations,screening_locations]+=delta
    prediction = model.predict(screening_origin)
    screening_change = model.batch(screening_patterns)-prediction
    return [{'feature':name,'difference':round(float(screening_effect),8),'change':delta}
            for name,screening_effect in zip(screening_FEATURE_NAMES,screening_change,strict=True)]


def screening_measurement_uncertainty(model, measurements):
    from .contracts import screening_Fitted
    screening_variants = tuple(measurements)
    if not screening_variants:
        return []
    screening_alternatives = []
    for screening_probe in screening_variants:
        screening_alternatives += [screening_probe['lower_input'],screening_probe['upper_input']]
    forecast = model.batch(screening_alternatives)
    screening_summary = []
    for screening_position,screening_probe in enumerate(screening_variants):
        low,high = forecast[2*screening_position:2*screening_position+2]
        screening_center = {key:screening_probe[key] for key in ('field','label','original','low','high','affected','span_movement')}
        screening_center.update({'forecast_at_low':float(low),'forecast_at_high':float(high),
                       'marginal_difference':float(high-low),'monotonic_here':bool(high>=low)})
        screening_summary.append(screening_center)
    return screening_summary


def screening_grouped_fit_effects(model, samples):
    from collections import defaultdict
    screening_observations = screening_paired(model,[screening_item for screening_item in samples if not screening_item.censored and screening_item.target is not None])
    screening_lanes = defaultdict(list)
    for screening_projection,screening_point in screening_observations:
        screening_lanes[screening_point.area].append((screening_projection,screening_point.target))
    screening_evidence = []
    for screening_district,pairs in sorted(screening_lanes.items()):
        screening_predictions, screening_actual = np.asarray(pairs).T
        screening_evidence.append({'district':screening_district,'votes':len(pairs),'residual_mean':float(np.mean(screening_actual-screening_predictions)),
                         'prediction_min':float(screening_predictions.min()),'prediction_max':float(screening_predictions.max()),
                         'overestimate_count':int(np.count_nonzero(screening_predictions>screening_actual)),
                         'underestimate_count':int(np.count_nonzero(screening_predictions<screening_actual))})
    return screening_evidence
def screening_attribution_breakdown(model,signal):
    screening_measures = sorted(screening_local_sensitivity(model,signal),key=lambda screening_item:(-abs(screening_item['difference']),screening_item['feature']))
    screening_total = sum(abs(screening_item['difference']) for screening_item in screening_measures)
    return [{**screening_score,'share':abs(screening_score['difference'])/screening_total if screening_total else 0.} for screening_score in screening_measures]


def screening_scored_revisions(model,records):
    screening_features = tuple(records)
    return [{'reference':row.reference,'area':row.area,'estimate':screening_score,
             'mature':row.target is not None,'censored':row.censored} for screening_score,row in screening_paired(model,screening_features)]

def screening_low_high_accounts(model, data):
    screening_result = list(screening_paired(model,data))
    if not screening_result:
        return {'smallest':None,'largest':None,'n':0}
    screening_sorted_results = sorted(screening_result,key=lambda screening_item:(screening_item[0],screening_item[1].reference))
    screening_edges = screening_sorted_results[0], screening_sorted_results[-1]
    return {'smallest':{'forecast':screening_edges[0][0],'ref':screening_edges[0][1].reference},
            'largest':{'forecast':screening_edges[1][0],'ref':screening_edges[1][1].reference},'n':len(screening_result)}
