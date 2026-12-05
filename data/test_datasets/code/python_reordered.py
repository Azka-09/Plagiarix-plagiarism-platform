def summarise(class_list):
    summary = {}
    for who, points in class_list.items():
        mean_value = compute_mean(points)
        summary[who] = (round(mean_value, 1), grade_for(mean_value))
    return summary


def grade_for(x):
    if x >= 85:
        return "A"
    elif x >= 70:
        return "B"
    elif x >= 55:
        return "C"
    return "F"


def compute_mean(points):
    running = 0
    for p in points:
        running += p
    return running / len(points)
