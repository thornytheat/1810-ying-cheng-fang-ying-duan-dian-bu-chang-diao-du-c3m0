import numpy as np


def screening_as_survival(durations, censored):
    screening_ordered = np.unique(durations)
    screening_probability = 1.
    steps = [(0.,screening_probability)]
    for screening_offset in screening_ordered:
        screening_at_risk = int(np.count_nonzero(durations>=screening_offset))
        screening_recoveries = int(np.count_nonzero((durations==screening_offset)&~censored))
        if screening_recoveries:
            screening_probability *= 1-screening_recoveries/screening_at_risk
            steps.append((float(screening_offset),screening_probability))
    return steps


def screening_restricted_time(steps,horizon):
    screening_previous_time, screening_previous_prob = steps[0]
    screening_total = 0.
    for clock, screening_probability in steps[1:]:
        if clock >= horizon:
            break
        screening_total += (clock-screening_previous_time)*screening_previous_prob
        screening_previous_time, screening_previous_prob = clock,screening_probability
    return screening_total + max(0.,horizon-screening_previous_time)*screening_previous_prob


def train(x,y,censored):
    screening_levels = x[:,0]+.65*x[:,2]+.55*x[:,5]
    screening_cutpoints = np.unique(np.quantile(screening_levels,[.22,.43,.64,.82]))
    screening_strata = np.searchsorted(screening_cutpoints,screening_levels)
    horizon = float(max(1.,np.quantile(y,.98)))
    screening_overall = screening_restricted_time(screening_as_survival(y,censored),horizon)
    screening_estimates = []
    for screening_group in range(len(screening_cutpoints)+1):
        screening_member = screening_strata==screening_group
        screening_local = screening_restricted_time(screening_as_survival(y[screening_member],censored[screening_member]),horizon)
        screening_estimates.append((screening_local*screening_member.sum()+screening_overall*4)/(screening_member.sum()+4))
    def forecast(matrix):
        return np.asarray(screening_estimates)[np.searchsorted(screening_cutpoints,matrix[:,0]+.65*matrix[:,2]+.55*matrix[:,5])]
    return forecast, {'horizon':horizon,'right_censored':int(censored.sum()),'stratum_mean':screening_estimates,
                      'last_event':float(max(y[~censored],default=0.))}
