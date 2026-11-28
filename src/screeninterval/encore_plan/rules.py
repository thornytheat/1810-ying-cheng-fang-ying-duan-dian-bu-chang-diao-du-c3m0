from math import ceil, isfinite
from .contracts import screening_Candidate
from ..playback_features.service import screening_feature_facts, screening_scaled_inputs


def screening_demand_and_limits(readings, prediction, band):
    screening_buffer_loss, screening_projection_age, screening_reboots, screening_audio_delay = screening_scaled_inputs(readings)
    screening_expected_screeninterval = prediction
    screening_requested_screeninterval = max(4,screening_expected_screeninterval*.55+9*screening_audio_delay)
    screening_deadline_screeninterval = ceil(33+23*screening_buffer_loss+17*screening_reboots)
    screening_cutoff_screeninterval = 17.00 + .06 * screening_projection_age
    screening_priority_screeninterval = screening_expected_screeninterval * (1.4 + screening_reboots) + screening_projection_age * .6

    screening_reasons = []
    if screening_buffer_loss>.81 and screening_reboots>.73:
        screening_reasons.append('MANAGER_TAKEOVER')
    if screening_projection_age>.83 and screening_audio_delay>.72:
        screening_reasons.append('FALLBACK_PROJECTOR_CHECK')
    if screening_audio_delay>.90 and screening_reboots<.16:
        screening_reasons.append('AUDIO_PATH_RECHECK')

    return (screening_requested_screeninterval, screening_deadline_screeninterval, screening_cutoff_screeninterval,
            screening_priority_screeninterval, tuple(screening_reasons))


def screening_judge(ticket, signal, mapping, support, model, intervals=()):
    raw = model.predict(signal.number)
    prediction = mapping.apply(raw)
    interval = next((rule for rule in intervals if rule.area == ticket.area), None)
    band = interval.band(prediction, mapping.classification) if interval is not None else mapping.band(raw)
    if not isfinite(prediction):
        raise ValueError('预测应为有限值')
    request, screening_deadline, threshold, screening_priority, screening_errors = screening_demand_and_limits(ticket.readings, prediction, band)
    screening_reasons = screening_errors + support.reasons
    if mapping.status in {'NO_LABELS', 'SINGLE_CLASS', 'LOW_SUPPORT'}:
        screening_reasons += ('CALIBRATION_REVIEW',)
    if interval is not None and interval.status in {'NO_LABELS', 'LOW_SUPPORT'}:
        screening_reasons += ('AREA_INTERVAL_REVIEW',)
    return screening_Candidate(ticket.reference, ticket.area, round(prediction,6), tuple(round(v,6) for v in band),
                     max(1,ceil(request)), round(screening_priority,8), screening_reasons, threshold,
                     tuple(screening_feature_facts(ticket.readings)), screening_deadline, ticket.revision)
