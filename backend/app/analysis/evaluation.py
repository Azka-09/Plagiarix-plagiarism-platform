"""Detection metrics computed from labelled pairs. No values are assumed; everything is measured."""

from dataclasses import dataclass


@dataclass
class Metrics:
    tp: int = 0
    fp: int = 0
    tn: int = 0
    fn: int = 0

    def add(self, label: int, predicted: bool) -> None:
        if label and predicted:
            self.tp += 1
        elif label:
            self.fn += 1
        elif predicted:
            self.fp += 1
        else:
            self.tn += 1

    @staticmethod
    def _ratio(num: int, den: int) -> float | None:
        return round(num / den, 3) if den else None

    def summary(self) -> dict:
        precision = self._ratio(self.tp, self.tp + self.fp)
        recall = self._ratio(self.tp, self.tp + self.fn)
        f1 = (
            round(2 * precision * recall / (precision + recall), 3)
            if precision is not None and recall is not None and (precision + recall)
            else None
        )
        return {
            "n": self.tp + self.fp + self.tn + self.fn,
            "precision": precision,
            "recall": recall,
            "f1": f1,
            "false_positive_rate": self._ratio(self.fp, self.fp + self.tn),
            "tp": self.tp,
            "fp": self.fp,
            "tn": self.tn,
            "fn": self.fn,
        }
