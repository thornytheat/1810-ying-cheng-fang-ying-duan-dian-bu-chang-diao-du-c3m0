from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class screening_Calibration:
    bias: float
    slope: float
    radius: float
    count: int
    status: str
    classification: bool

    def apply(self, forecast):
        value = self.bias + self.slope * forecast
        return max(0., min(1., value)) if self.classification else max(0., value)

    def band(self, forecast):
        adjusted = self.apply(forecast)
        low = max(0., adjusted - self.radius)
        high = min(1., adjusted + self.radius) if self.classification else adjusted + self.radius
        return low, high

    def public(self):
        return dict(offset=self.bias, scale=self.slope, residual_width=self.radius,
                    samples=self.count, status=self.status)

@dataclass(frozen=True, slots=True)
class screening_AreaInterval:
    """恢复预测区间，按分区选定。半宽以分钟计，零点为校准后的预测值。"""
    area: str
    radius: float
    samples: int
    status: str
    source: str
    target: float

    def band(self, forecast, classification):
        low = max(0., forecast - self.radius)
        high = forecast + self.radius
        if classification:
            high = min(1., high)
        return low, high

    def public(self):
        return {'area': self.area, 'radius': self.radius, 'samples': self.samples,
                'status': self.status, 'source': self.source, 'target': self.target}


@dataclass(frozen=True, slots=True)
class screening_IntervalAudit:
    """留出窗按选定区间复核：已恢复计覆盖，未恢复超过上限计漏掉，其余记未知。"""
    target: float
    covered: int
    missed: int
    unknown: int
    coverage: float | None
    compliant: bool
    strata: tuple[dict, ...]

    def public(self):
        return {'target': self.target, 'covered': self.covered, 'missed': self.missed,
                'unknown': self.unknown, 'coverage': self.coverage, 'compliant': self.compliant,
                'strata': list(self.strata)}


@dataclass(frozen=True, slots=True)
class screening_Validation:
    metric: str
    model: float | None
    baseline: float | None
    count: int
    positive: int
    covered: int
    average_precision: float | None
    strata: tuple[dict, ...]

    def public(self):
        return {'metric': self.metric, 'model': self.model, 'baseline': self.baseline,
                'count': self.count, 'positives': self.positive, 'covered': self.covered,
                'average_precision': self.average_precision, 'strata': list(self.strata)}
