from datetime import UTC, date, datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

Instant = Annotated[AwareDatetime, AfterValidator(lambda t: t.astimezone(UTC))]
Text = Annotated[str, Field(min_length=1)]


class Contract(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, allow_inf_nan=False, str_strip_whitespace=True
    )


class Fact(Contract):
    data_mode: Literal["DEMO"]
    source_id: Literal["fixture"]
    source_url: Literal["fixture://demo"]
    source_record_id: Text
    instrument_id: Annotated[str, Field(pattern=r"^DEMO:(INDEX|[A-E])$")]
    asof_period_end: date
    published_at: Instant | None
    first_seen_at: Instant
    available_at: Instant
    ingested_at: Instant
    revision_id: Text
    value: Annotated[float, Field(strict=True, gt=0)] | None
    unit: Literal["point", "TWD/share"]
    currency: Literal["TWD"] | None
    quality_status: Literal["OK", "MISSING"]
    missing_reason: Text | None
    raw_hash: Annotated[str, Field(pattern="^[a-f0-9]{64}$")]

    @model_validator(mode="after")
    def check(self):
        earliest = self.published_at or self.first_seen_at
        if self.asof_period_end > earliest.astimezone(ZoneInfo("Asia/Taipei")).date():
            raise ValueError("future period")
        if self.source_record_id != self.instrument_id.split(":")[1]:
            raise ValueError("identity")
        expected = (
            ("point", None)
            if self.instrument_id == "DEMO:INDEX"
            else ("TWD/share", "TWD")
        )
        if (self.unit, self.currency) != expected:
            raise ValueError("units")
        if not (
            (self.value is None)
            == (self.quality_status == "MISSING")
            == (self.missing_reason is not None)
        ):
            raise ValueError("missing reason")
        if (
            not (self.published_at or self.first_seen_at)
            <= self.available_at
            <= self.first_seen_at
            <= self.ingested_at
        ):
            raise ValueError("timeline")
        return self

    def visible(self, asof: datetime):
        return self.available_at <= asof


class Horizon(Contract):
    horizon: Literal["ULTRA_SHORT", "SHORT", "MEDIUM", "LONG"]
    forecast_trading_days: int
    score: None = None
    coverage: None = None
    stance: Literal["NOT_EVALUABLE"] = "NOT_EVALUABLE"
    reason: Literal["NOT_IMPLEMENTED"] = "NOT_IMPLEMENTED"


class Sample(Contract):
    fact: Fact
    horizons: tuple[Horizon, ...]


class Davis(Contract):
    applicability: Literal["NOT_EVALUABLE"] = "NOT_EVALUABLE"
    prob_double_play: None = None
    prob_double_kill: None = None
    reason: Literal["NOT_IMPLEMENTED"] = "NOT_IMPLEMENTED"


class Report(Contract):
    schema_version: Literal["1.0"] = "1.0"
    config_version: Text
    model_version: Literal["none"] = "none"
    data_mode: Literal["DEMO"] = "DEMO"
    as_of: Instant
    run_id: Text
    run_manifest: dict[str, str]
    samples: tuple[Sample, ...]
    davis: Davis = Davis()
    risk_review: Literal["FAIL"] = "FAIL"
    blocked_reasons: tuple[Text, ...]
    disclaimer: Literal["DEMO 合成資料，僅供離線測試。"] = (
        "DEMO 合成資料，僅供離線測試。"
    )

    @model_validator(mode="after")
    def check(self):
        from tsia.config import DAYS

        ids = {s.fact.instrument_id for s in self.samples}
        if len(self.samples) != 6 or len(ids) != 6:
            raise ValueError("universe")
        for sample in self.samples:
            if not sample.fact.visible(self.as_of):
                raise ValueError("future")
            if [(h.horizon, h.forecast_trading_days) for h in sample.horizons] != list(
                DAYS.items()
            ):
                raise ValueError("horizons")
        return self
