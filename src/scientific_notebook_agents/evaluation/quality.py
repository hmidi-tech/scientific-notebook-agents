"""Verifier errors require independent labels; absent denominators return None."""


def verifier_metrics(labels: list[bool], accepted: list[bool]) -> dict:
    if len(labels) != len(accepted) or any(type(v) is not bool for v in labels + accepted):
        raise ValueError("Equal-length boolean annotations and decisions required")
    tp = sum(y and p for y, p in zip(labels, accepted, strict=True))
    tn = sum(not y and not p for y, p in zip(labels, accepted, strict=True))
    fp = sum(not y and p for y, p in zip(labels, accepted, strict=True))
    fn = sum(y and not p for y, p in zip(labels, accepted, strict=True))
    return {
        "n_annotated": len(labels),
        "true_pass": tp,
        "true_fail": tn,
        "false_pass": fp,
        "false_fail": fn,
        "agreement": (tp + tn) / len(labels) if labels else None,
        "false_positive_rate": fp / (fp + tn) if fp + tn else None,
        "false_negative_rate": fn / (fn + tp) if fn + tp else None,
    }
