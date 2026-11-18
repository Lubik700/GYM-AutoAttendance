"""Content-based exercise selection with balanced body-part sampling."""
import numpy as np
import pandas as pd

from . import config as C

LEVEL_POOLS = {
    "Beginner": ["Beginner"],
    "Intermediate": ["Beginner", "Intermediate"],
    "Expert": ["Intermediate", "Expert"],   # catalogue has almost no Expert rows
}


class ExerciseSelector:
    def __init__(self, exercises: pd.DataFrame):
        self.df = exercises.reset_index(drop=True)
        if C.EX_RATING in self.df.columns:
            rating = pd.to_numeric(self.df[C.EX_RATING], errors="coerce").fillna(0)
        else:
            rating = pd.Series(0.0, index=self.df.index)
        self._base_weight = 1.0 + rating / 10.0

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _allocate(n: int, k: int) -> list[int]:
        """Spread n exercises over k body parts as evenly as possible."""
        base, extra = divmod(n, k)
        return [base + (1 if i < extra else 0) for i in range(k)]

    def _stages(self, level, equipment, types):
        """Progressively relaxed filters, from strict to permissive."""
        levels = LEVEL_POOLS[level]
        eq_plus = list(dict.fromkeys(list(equipment) + ["Body Only"]))
        return [
            (levels, equipment, types),
            (levels, equipment, None),
            (levels, eq_plus, None),
            (None, eq_plus, None),
            (None, None, None),
        ]

    def _pick_for_part(self, part, level, equipment, types, exclude, k, rng) -> list[int]:
        chosen: list[int] = []
        base = self.df[self.df[C.EX_BODY_PART] == part]
        for levels, eq, tys in self._stages(level, equipment, types):
            if len(chosen) >= k:
                break
            pool = base
            if levels is not None:
                pool = pool[pool[C.EX_LEVEL].isin(levels)]
            if eq is not None:
                pool = pool[pool[C.EX_EQUIPMENT].isin(eq)]
            if tys is not None:
                pool = pool[pool[C.EX_TYPE].isin(tys)]
            pool = pool[~pool[C.EX_TITLE].isin(exclude) & ~pool.index.isin(chosen)]
            if pool.empty:
                continue
            w = self._base_weight.loc[pool.index].copy()
            w[pool[C.EX_LEVEL] == level] += 1.0     # prefer the exact level
            p = (w / w.sum()).to_numpy()
            take = min(k - len(chosen), len(pool))
            idx = rng.choice(pool.index.to_numpy(), size=take, replace=False, p=p)
            chosen.extend(int(i) for i in idx)
        return chosen

    def _row(self, i: int) -> dict:
        r = self.df.loc[i]
        return {
            "title": r[C.EX_TITLE],
            "body_part": r[C.EX_BODY_PART],
            "equipment": r[C.EX_EQUIPMENT],
            "level": r[C.EX_LEVEL],
            "type": r[C.EX_TYPE],
        }

    # --------------------------------------------------------------- public API
    def pick(
        self,
        body_parts: list[str],
        level: str,
        equipment: list[str],
        n: int,
        preferred_types: tuple[str, ...] | None = None,
        exclude: set[str] | None = None,
        rng: np.random.Generator | None = None,
    ) -> list[dict]:
        rng = rng or np.random.default_rng()
        exclude = set(exclude or ())
        types = list(preferred_types) if preferred_types else None
        picked: list[int] = []

        def used_titles() -> set[str]:
            return exclude | {self.df.loc[i, C.EX_TITLE] for i in picked}

        for part, k in zip(body_parts, self._allocate(n, len(body_parts))):
            if k:
                picked.extend(self._pick_for_part(part, level, equipment, types, used_titles(), k, rng))

        # Fill any shortfall (a body part with too few exercises) from the other parts.
        unique_parts = list(dict.fromkeys(body_parts))
        while len(picked) < n:
            before = len(picked)
            for part in unique_parts:
                if len(picked) >= n:
                    break
                picked.extend(self._pick_for_part(part, level, equipment, types, used_titles(), 1, rng))
            if len(picked) == before:
                break
        return [self._row(i) for i in picked[:n]]

    def pick_cardio(self, level: str, equipment: list[str], exclude: set[str] | None = None,
                    rng: np.random.Generator | None = None) -> dict | None:
        rng = rng or np.random.default_rng()
        eq = list(dict.fromkeys(list(equipment) + ["Body Only"]))
        cardio = self.df[self.df[C.EX_TYPE] == "Cardio"]
        pool = cardio[cardio[C.EX_EQUIPMENT].isin(eq) & ~cardio[C.EX_TITLE].isin(exclude or set())]
        if pool.empty:
            pool = cardio
        if pool.empty:
            return None
        return self._row(int(rng.choice(pool.index.to_numpy())))
