import pytest
from smart_waste_core import classify_waste, validate_reading


@pytest.mark.parametrize("inductive, moisture, optical, expected", [
    (1, 80, "organic", "METAL"),    # Wet metal can still routes to METAL
    (0, 78, "organic", "ORGANIC"),  # High moisture routes to ORGANIC
    (0, 18, "plastic", "PLASTIC"),  # Dry polymer routes to PLASTIC
    (0, 14, "paper", "PAPER"),      # Dry cellulose routes to PAPER
])
def test_classify_waste_priority(inductive, moisture, optical, expected):
    assert classify_waste(inductive, moisture, optical) == expected


@pytest.mark.parametrize("row, expected_fill, expected_err", [
    ({"bin_id": "BIN-14", "inductive": "0", "moisture_pct": "78", "optical_label": "organic", "ultrasonic_distance_cm": "12"}, 88, None),
    ({"bin_id": "", "inductive": "0", "moisture_pct": "20", "optical_label": "paper", "ultrasonic_distance_cm": "50"}, None, "Missing bin_id"),
    ({"bin_id": "BIN-16", "inductive": "0", "moisture_pct": "abc", "optical_label": "plastic", "ultrasonic_distance_cm": "40"}, None, "Invalid numeric sensor reading"),
    ({"bin_id": "BIN-17", "inductive": "0", "moisture_pct": "22", "optical_label": "paper", "ultrasonic_distance_cm": "-5"}, None, "Ultrasonic distance out of range (0-100 cm)"),
])
def test_validate_reading_rules(row, expected_fill, expected_err):
    cleaned, err = validate_reading(row, bin_height_cm=100)
    assert err == expected_err
    if cleaned is not None:
        assert cleaned["fill_pct"] == expected_fill
