from typing import Any


def check_trigger(row: dict[str, Any], tolerance_percent: float) -> dict[str, Any]:
    if not row["valid"]:
        return {"trigger_hit": False, "hit_boundary": None, "distance_percent": None}

    close = row["today_close"]
    distances = {
        "Lower 1": abs(close - row["lower_1"]) / row["lower_1"] * 100,
        "Upper 1": abs(close - row["upper_1"]) / row["upper_1"] * 100,
    }
    nearest = min(distances, key=distances.get)
    distance = distances[nearest]
    hit = distance <= tolerance_percent
    return {
        "trigger_hit": hit,
        "hit_boundary": nearest if hit else None,
        "distance_percent": distance,
    }
