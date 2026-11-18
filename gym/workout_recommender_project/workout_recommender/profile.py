"""User profile and input validation."""
from dataclasses import dataclass, field
from enum import Enum

from . import config as C


class Goal(str, Enum):
    MUSCLE_GAIN = "muscle_gain"
    WEIGHT_LOSS = "weight_loss"
    MAINTENANCE = "maintenance"


@dataclass
class UserProfile:
    age: int
    height_cm: float
    weight_kg: float
    goal: Goal
    experience: int                      # 1 = beginner, 2 = intermediate, 3 = expert
    days_per_week: int
    equipment: list[str] = field(default_factory=lambda: list(C.DEFAULT_EQUIPMENT))
    gender: str = "Unspecified"          # only used by the optional calorie model

    def __post_init__(self) -> None:
        self.goal = Goal(self.goal)
        if not 14 <= self.age <= 90:
            raise ValueError("age must be between 14 and 90")
        if not 120 <= self.height_cm <= 230:
            raise ValueError("height_cm must be between 120 and 230")
        if not 30 <= self.weight_kg <= 250:
            raise ValueError("weight_kg must be between 30 and 250")
        if self.experience not in (1, 2, 3):
            raise ValueError("experience must be 1, 2 or 3")
        if not 1 <= self.days_per_week <= 7:
            raise ValueError("days_per_week must be between 1 and 7")
        if not self.equipment:
            self.equipment = ["Body Only"]

    @property
    def height_m(self) -> float:
        return self.height_cm / 100

    @property
    def bmi(self) -> float:
        return self.weight_kg / (self.height_m ** 2)

    @property
    def bmi_category(self) -> str:
        b = self.bmi
        if b < 18.5:
            return "underweight"
        if b < 25:
            return "healthy"
        if b < 30:
            return "overweight"
        return "obese"

    @property
    def level_name(self) -> str:
        return C.LEVEL_NAMES[self.experience]
