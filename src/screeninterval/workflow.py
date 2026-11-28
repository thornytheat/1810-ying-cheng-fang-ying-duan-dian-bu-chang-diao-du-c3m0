from dataclasses import asdict
from datetime import datetime
from pathlib import Path
import json
from .profile import screening_CLASSIFICATION, screening_BASE_CAPACITY, screening_AREA_NAMES
from .show_interruption.service import screening_reconcile_delivery
from .booth_history.contracts import screening_Clock
from .booth_history.service import screening_for_decision, screening_revision_chain, screening_embargo_audit, screening_clock_diagnostics, screening_cutoff_comparison
from .playback_features.service import screening_learn_geometry, screening_signal_row, screening_support_check, screening_perturbation_paths, screening_feature_quality, screening_summarize_feature_flags
from .recovery_curve.service import screening_fit, screening_paired, screening_local_sensitivity, screening_measurement_uncertainty, screening_grouped_fit_effects, screening_attribution_breakdown, screening_scored_revisions, screening_low_high_accounts
from .cinema_replay.calibration import screening_area_intervals
from .cinema_replay.service import screening_calibrate, screening_evaluate, screening_benchmark, screening_audit_residuals, screening_audit_intervals, screening_reliability_points, screening_choose_operating_threshold
from .multiplex_shift.service import screening_watch, screening_conditional_population, screening_isolate_mix, screening_paired_historical_reasons, screening_observable_shift_alerts
from .encore_plan.service import screening_build_plan, screening_judge, screening_affected, screening_reserve_sensitivity, screening_availability_impact
from .projection_reports.service import screening_fingerprint

screening_DATA = Path(__file__).resolve().parents[2]/'sample_data'
screening_DEFAULT_INPUT = screening_DATA/'screeninterval-business-export.csv'
screening_DEFAULT_CLOCK = screening_DATA/'decision-window.json'


class Session:
    def __init__(self, source=screening_DEFAULT_INPUT, specification=screening_DEFAULT_CLOCK):
        payload = Path(source).read_bytes()
        raw_clock = json.loads(Path(specification).read_text(encoding='utf-8'))
        self.clock = screening_Clock(*(datetime.fromisoformat(raw_clock[key]) for key in
                             ('opened','fit_end','calibration_end','scored')), raw_clock['embargo_hours'])
        self.source = screening_reconcile_delivery(payload)
        self.replay = screening_for_decision(self.source.rows,self.clock)
        screening_training = tuple(screening_signal_row(row) for row in self.replay.fit.booked)
        cal_rows = tuple(screening_signal_row(row) for row in self.replay.calibration.booked)
        audit_rows = tuple(screening_signal_row(row) for row in self.replay.audit.booked)
        self.training = screening_training
        self.audit = audit_rows
        self.calibration_rows = cal_rows
        self.by_reference = {row.reference:row for row in self.replay.live}
        self.live_signals = {row.reference:screening_signal_row(row) for row in self.replay.live}
        self.geometry = screening_learn_geometry(screening_training)
        self.model = screening_fit(screening_training)
        self.calibration = screening_calibrate(screening_paired(self.model,cal_rows),screening_CLASSIFICATION)
        self.intervals = screening_area_intervals(screening_paired(self.model,cal_rows),self.calibration,
                                                  screening_AREA_NAMES)
        baseline = screening_benchmark([row.target for row in screening_training if not row.censored],screening_CLASSIFICATION)
        self.validation = screening_evaluate(screening_paired(self.model,audit_rows),self.calibration,baseline,screening_CLASSIFICATION)
        self.interval_audit = screening_audit_intervals(screening_paired(self.model,audit_rows),self.calibration,
                                                        self.intervals,screening_CLASSIFICATION)
        self.shift = screening_watch(screening_training,tuple(self.live_signals.values()),self.geometry)
        self.candidates = tuple(screening_judge(ticket,self.live_signals[ticket.reference],self.calibration,
                                      screening_support_check(self.live_signals[ticket.reference],self.geometry,
                                                    {row.area for row in screening_training}),self.model,
                                      self.intervals)
                                for ticket in self.replay.live)
        self.data_key = screening_fingerprint({'payload':self.source.digest,'window':raw_clock,
                                     'estimator':self.model.describe(),'policy':'screeninterval-1'})

    def evidence(self):
        return {'source': {'delivered':self.source.delivery_count,'accepted':len(self.source.rows),
                            'rejected':len(self.source.rejected),'digest':self.source.digest},
                'replay':screening_embargo_audit(self.replay),'validation':self.validation.public(),
                'intervals':[interval.public() for interval in self.intervals],
                'interval_audit':self.interval_audit.public(),
                'model':self.model.describe(),'calibration':self.calibration.public(),
                'geometry':self.geometry.inspect(),'shift':self.shift.public(),'as_of':self.clock.scored.isoformat()}

    def diagnostics(self):
        incoming = tuple(self.live_signals.values())
        evaluation = screening_paired(self.model,self.audit)
        return {'timeline':screening_clock_diagnostics(self.source.rows,self.replay,self.clock),
                'training_support':screening_feature_quality(self.training,self.geometry),
                'training_residuals':screening_grouped_fit_effects(self.model,self.training),
                'projection_boundaries':screening_low_high_accounts(self.model,incoming),
                'shift_alerts':screening_observable_shift_alerts(incoming,self.training,self.geometry),
                'flagged_signals':screening_summarize_feature_flags(incoming,self.geometry,{row.area for row in self.training}),
                'residuals':screening_audit_residuals(evaluation,self.calibration),
                'interval_audit':self.interval_audit.public(),
                'reliability':screening_reliability_points(evaluation,self.calibration),
                'operating_threshold':screening_choose_operating_threshold(screening_paired(self.model,self.calibration_rows),self.calibration),
                'outlier_reasons':screening_paired_historical_reasons(incoming,self.geometry,self.training),
                'audited_records':screening_scored_revisions(self.model,self.audit),
                'conditional_drift':screening_conditional_population(self.shift,self.training,incoming),
                'composition':screening_isolate_mix(self.training,incoming),
                'capacity_sensitivity':screening_reserve_sensitivity(self.candidates,screening_BASE_CAPACITY,()),
                'area_impact':screening_availability_impact(self.candidates,screening_BASE_CAPACITY)}

    def preview(self, capacity=screening_BASE_CAPACITY, unavailable=()):
        scenario = {'capacity':capacity,'unavailable':sorted(set(unavailable))}
        plan = screening_build_plan(self.candidates,capacity,scenario['unavailable'])
        key = screening_fingerprint({'source':self.data_key,'scenario':scenario})
        return key, plan, scenario

    def document(self, capacity=screening_BASE_CAPACITY, unavailable=()):
        key,plan,scenario = self.preview(capacity,unavailable)
        return {'scenario':scenario,'fingerprint':key,'summary':plan.summary(),
                'queue':[screening_item.public() for screening_item in plan.queue], 'evidence':self.evidence()}

    def explain(self, reference):
        source = self.by_reference[reference]
        ticket = next(screening_item for screening_item in self.candidates if screening_item.reference==reference)
        interval = next(rule for rule in self.intervals if rule.area==source.area)
        return {**ticket.public(),'record':source.public(),'interval':interval.public(),
                'revisions':screening_revision_chain(self.source.rows,reference,self.clock.scored),
                'sensitivity':screening_local_sensitivity(self.model,self.live_signals[reference]),
                'measurement_bounds':screening_measurement_uncertainty(self.model,screening_perturbation_paths(source,self.geometry)),
                'importance':screening_attribution_breakdown(self.model,self.live_signals[reference]),
                'cutoff_transition':screening_cutoff_comparison(self.source.rows,reference,self.clock.calibration_end,self.clock.scored)}

    def rejection_manifest(self):
        return [asdict(screening_item) for screening_item in self.source.rejected]

    def difference(self, capacity, unavailable):
        before = self.preview()[1]
        after = self.preview(capacity,unavailable)[1]
        return {'before':before.summary(),'after':after.summary(),'changed':screening_affected(before,after)}
