def classify_waste(inductive, moisture_pct, optical_label, moisture_min=60):
    if inductive == 1:
        return "METAL"
    if moisture_pct >= moisture_min:
        return "ORGANIC"
    if optical_label.strip().lower() == "plastic":
        return "PLASTIC"
    return "PAPER"


def validate_reading(row, bin_height_cm=100):
    bin_id = (row.get("bin_id") or "").strip()
    if not bin_id:
        return None, "Missing bin_id"
    try:
        inductive = int(row.get("inductive", ""))
        moisture = int(row.get("moisture_pct", ""))
        distance_cm = int(row.get("ultrasonic_distance_cm", ""))
    except ValueError:
        return None, "Invalid numeric sensor reading"
    if inductive not in (0, 1):
        return None, "Inductive flag must be 0 or 1"
    if not (0 <= moisture <= 100):
        return None, "Moisture out of range (0-100%)"
    if not (0 <= distance_cm <= bin_height_cm):
        return None, f"Ultrasonic distance out of range (0-{bin_height_cm} cm)"
    fill_pct = round(((bin_height_cm - distance_cm) / bin_height_cm) * 100)
    optical = (row.get("optical_label") or "paper").strip()
    return {"bin_id": bin_id, "inductive": inductive, "moisture": moisture, "optical": optical, "fill_pct": fill_pct}, None
