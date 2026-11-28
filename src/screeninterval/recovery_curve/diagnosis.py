from statistics import mean, median
from .service import screening_paired


def screening_error_band(model, rows):
    screening_guesses = screening_paired(model,rows)
    screening_errors = sorted(abs(prediction-screening_record.target) for prediction,screening_record in screening_guesses if screening_record.target is not None and not screening_record.censored)
    if not screening_errors:
        return {'count':0,'mean':None,'median':None,'maximum':None}
    return {'count':len(screening_errors),'mean':mean(screening_errors),'median':median(screening_errors),'maximum':screening_errors[-1]}


def screening_stable_slice(model, rows):
    screening_bulk = screening_paired(model,rows)
    screening_worst = max((abs(prediction-model.predict(screening_item.number)) for prediction,screening_item in screening_bulk),default=0.)
    return {'samples':len(screening_bulk),'singleton_delta':screening_worst,'passed':screening_worst<=1e-8}
