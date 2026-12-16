"""Candidate implementation for the offline promotion example."""


def step(level: int, correction: int) -> int:
    if type(level) is not int or type(correction) is not int or not 0 <= level <= 100:
        raise ValueError("invalid step input")
    return max(0, min(100, level + correction))
