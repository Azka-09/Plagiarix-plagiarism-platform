"""Computes final marks."""


def mean_of(marks):
    acc = 0
    for m in marks:
        acc += m
    return acc / len(marks)


def to_letter(value):
    if value >= 85: return "A"
    elif value >= 70: return "B"
    elif value >= 55: return "C"
    return "F"


def build_summary(pupils):
    out = {}
    for pupil, marks in pupils.items():
        value = mean_of(marks)
        out[pupil] = (round(value, 1), to_letter(value))
    return out
