"""Exact timeline time arithmetic using rational frame rates."""
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal
from .errors import ValidationError

RoundingMode = Literal["floor", "ceil", "nearest"]

def _positive_int(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValidationError(f"{name} must be a positive integer")

def _round_fraction(value: Fraction, mode: RoundingMode) -> int:
    q, r = divmod(value.numerator, value.denominator)
    if mode == "floor": return q
    if mode == "ceil": return q if r == 0 else q + 1
    if mode == "nearest": return q + (1 if 2 * r >= value.denominator else 0)
    raise ValidationError(f"Unsupported rounding mode: {mode}")

@dataclass(frozen=True, slots=True)
class Timebase:
    frame_rate_num: int = 30
    frame_rate_den: int = 1

    def __post_init__(self) -> None:
        _positive_int(self.frame_rate_num, "frame_rate_num")
        _positive_int(self.frame_rate_den, "frame_rate_den")

    @property
    def frames_per_second(self) -> Fraction:
        return Fraction(self.frame_rate_num, self.frame_rate_den)

    def frame_to_seconds(self, frame_index: int) -> Fraction:
        if isinstance(frame_index, bool) or not isinstance(frame_index, int) or frame_index < 0:
            raise ValidationError("frame_index must be a non-negative integer")
        return Fraction(frame_index * self.frame_rate_den, self.frame_rate_num)

    def seconds_to_frame(self, seconds: Fraction | int | str, *, rounding: RoundingMode = "nearest") -> int:
        if isinstance(seconds, (bool, float)):
            raise ValidationError("Use Fraction, int, or decimal string; float is not accepted")
        try:
            exact = Fraction(seconds)
        except (TypeError, ValueError, ZeroDivisionError) as exc:
            raise ValidationError("Invalid rational time value") from exc
        if exact < 0:
            raise ValidationError("seconds must be non-negative")
        return _round_fraction(exact * self.frames_per_second, rounding)
