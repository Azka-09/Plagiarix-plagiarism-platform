# Grade calculator for a course
def average(scores):
    total = 0
    for score in scores:
        total += score
    return total / len(scores)


def letter_grade(avg):
    if avg >= 85:
        return "A"
    elif avg >= 70:
        return "B"
    elif avg >= 55:
        return "C"
    return "F"


def report(students):
    results = {}
    for name, scores in students.items():
        avg = average(scores)
        results[name] = (round(avg, 1), letter_grade(avg))
    return results
