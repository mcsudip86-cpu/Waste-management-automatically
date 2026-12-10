# Automated Smart Waste Management — Google Colab Companion Script


# ======================================================================
import json
import shutil
from pathlib import Path

# Clean previous demo output so every full notebook run starts fresh
if Path("output").exists():
    shutil.rmtree("output")

settings_data = {
    "city_zone": "Zone-B",
    "bin_height_cm": 100,
    "alert_threshold_pct": 85,
    "moisture_organic_min": 60
}
Path("bin_settings.json").write_text(json.dumps(settings_data, indent=2), encoding="utf-8")

csv_content = """bin_id,inductive,moisture_pct,optical_label,ultrasonic_distance_cm
BIN-14,0,78,organic,12
BIN-14,0,18,plastic,58
BIN-14,1,10,metal,75
BIN-15,0,14,paper,30
BIN-18,1,65,metal,10
BIN-16,0,abc,plastic,40
BIN-17,0,22,paper,-5
,1,15,metal,50
"""
Path("sensor_telemetry.csv").write_text(csv_content, encoding="utf-8")

print("Created bin_settings.json:")
print(Path("bin_settings.json").read_text(encoding="utf-8"))
print("Created sensor_telemetry.csv (8 rows):")
print(Path("sensor_telemetry.csv").read_text(encoding="utf-8"))


# ======================================================================
from datetime import datetime
from pathlib import Path

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)


def log_event(message):
    """Append one timestamped event line to output/automation.log."""
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(OUTPUT_DIR / "automation.log", "a", encoding="utf-8") as log_file:
        log_file.write(f"{stamp} | {message}\n")


def classify_waste(inductive, moisture_pct, optical_label, moisture_min=60):
    """Route an item into METAL, ORGANIC, PLASTIC, or PAPER using priority order."""
    if inductive == 1:
        return "METAL"
    if moisture_pct >= moisture_min:
        return "ORGANIC"
    if optical_label.strip().lower() == "plastic":
        return "PLASTIC"
    return "PAPER"


# Quick check of all 4 waste categories (including a wet metal drink can)
print("Wet soda can (inductive=1, moisture=65%) ->", classify_waste(1, 65, "organic"))
print("Banana peel  (inductive=0, moisture=78%) ->", classify_waste(0, 78, "organic"))
print("Water bottle (inductive=0, moisture=18%) ->", classify_waste(0, 18, "plastic"))
print("Dry notebook (inductive=0, moisture=14%) ->", classify_waste(0, 14, "paper"))


# ======================================================================
def validate_reading(row, bin_height_cm=100):
    """Validate one CSV sensor row; return (cleaned_dict, None) or (None, error_reason)."""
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

    return {
        "bin_id": bin_id,
        "inductive": inductive,
        "moisture": moisture,
        "optical": optical,
        "fill_pct": fill_pct,
    }, None


# Demonstrate validation on one valid row and one broken row
good_sample = {"bin_id": "BIN-14", "inductive": "0", "moisture_pct": "78", "optical_label": "organic", "ultrasonic_distance_cm": "12"}
bad_sample = {"bin_id": "BIN-16", "inductive": "0", "moisture_pct": "abc", "optical_label": "plastic", "ultrasonic_distance_cm": "40"}

print("Valid sample result :", validate_reading(good_sample))
print("Broken sample result:", validate_reading(bad_sample))


# ======================================================================
import csv


def run_pipeline(csv_filename="sensor_telemetry.csv", settings_filename="bin_settings.json"):
    OUTPUT_DIR.mkdir(exist_ok=True)
    log_event("Pipeline run started")

    with open(settings_filename, encoding="utf-8") as cfg_file:
        settings = json.load(cfg_file)

    zone = settings["city_zone"]
    bin_height = settings["bin_height_cm"]
    alert_limit = settings["alert_threshold_pct"]
    moisture_min = settings["moisture_organic_min"]

    accepted = []
    rejected = []
    alerts = []

    with open(csv_filename, newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        if not {"bin_id", "inductive", "moisture_pct", "optical_label", "ultrasonic_distance_cm"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV is missing required sensor columns")

        for row in reader:
            cleaned, error = validate_reading(row, bin_height)
            if error:
                raw_id = (row.get("bin_id") or "").strip()
                rejected.append({"bin_id": raw_id, "reason": error})
                log_event(f"{raw_id or '(blank)'} REJECTED: {error}")
                continue

            stream = classify_waste(
                cleaned["inductive"], cleaned["moisture"], cleaned["optical"], moisture_min
            )
            cleaned["stream"] = stream
            accepted.append(cleaned)

            if cleaned["fill_pct"] >= alert_limit:
                alert_msg = f"{cleaned['bin_id']} ({stream}) at {cleaned['fill_pct']}% -> Dispatch {zone} Truck"
                alerts.append(alert_msg)
                log_event(f"ALERT: {alert_msg}")
            else:
                log_event(f"OK: {cleaned['bin_id']} ({stream}) at {cleaned['fill_pct']}% full")

    summary = {
        "zone": zone,
        "alert_threshold_pct": alert_limit,
        "accepted_readings": len(accepted),
        "rejected_readings": len(rejected),
        "truck_dispatch_count": len(alerts),
        "dispatch_alerts": alerts,
    }

    with open(OUTPUT_DIR / "dispatch_summary.json", "w", encoding="utf-8") as out_json:
        json.dump(summary, out_json, indent=2)

    with open(OUTPUT_DIR / "rejected_telemetry.csv", "w", newline="", encoding="utf-8") as out_csv:
        writer = csv.DictWriter(out_csv, fieldnames=["bin_id", "reason"])
        writer.writeheader()
        writer.writerows(rejected)

    log_event("Pipeline run finished")
    return summary, accepted, rejected


summary_run1, accepted_run1, rejected_run1 = run_pipeline()
print("=== RUN 1 SUMMARY (output/dispatch_summary.json) ===")
print(json.dumps(summary_run1, indent=2))
print("\n=== REJECTED ROWS (output/rejected_telemetry.csv) ===")
print((OUTPUT_DIR / "rejected_telemetry.csv").read_text(encoding="utf-8"))


# ======================================================================
repaired_csv = Path("sensor_telemetry.csv").read_text(encoding="utf-8").replace(
    "BIN-16,0,abc,plastic,40",
    "BIN-16,0,20,plastic,14"
)
Path("sensor_telemetry_repaired.csv").write_text(repaired_csv, encoding="utf-8")

summary_run2, accepted_run2, rejected_run2 = run_pipeline(csv_filename="sensor_telemetry_repaired.csv")
print("=== RUN 2 SUMMARY AFTER FIXING BIN-16 ===")
print(json.dumps(summary_run2, indent=2))

print("\n=== PERSISTENT AUDIT LOG (output/automation.log — Both Runs Kept) ===")
print((OUTPUT_DIR / "automation.log").read_text(encoding="utf-8"))


# ======================================================================
import matplotlib.pyplot as plt

labels = [f"{item['bin_id']}\n({item['stream']})" for item in accepted_run2]
fills = [item["fill_pct"] for item in accepted_run2]
colors = ["#dc2626" if pct >= 85 else "#059669" for pct in fills]

fig, ax = plt.subplots(figsize=(8.5, 4.2), dpi=140)
bars = ax.bar(labels, fills, color=colors, width=0.52, edgecolor="#0f172a", linewidth=0.8)
ax.axhline(85, color="#d97706", linestyle="--", linewidth=2, label="85% Truck Dispatch Threshold")

for bar, pct in zip(bars, fills):
    ax.text(bar.get_x() + bar.get_width() / 2, pct + 2, f"{pct}%", ha="center", va="bottom", fontsize=10, fontweight="bold")

ax.set_ylim(0, 108)
ax.set_ylabel("Compartment Fill Level (%)", fontsize=10.5, fontweight="bold")
ax.set_title("Validated Smart Bin Fill Levels & Automated Pickup Triggers (Zone-B)", fontsize=12, fontweight="bold", pad=12)
ax.legend(loc="upper right")
ax.grid(axis="y", linestyle=":", alpha=0.5)
plt.tight_layout()
plt.savefig(OUTPUT_DIR / "bin_fill_chart.png", dpi=150)
plt.show()


# ======================================================================
import subprocess
import sys

core_code = '''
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
'''
Path("smart_waste_core.py").write_text(core_code.strip() + "\n", encoding="utf-8")

test_code = '''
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
'''
Path("test_smart_waste.py").write_text(test_code.strip() + "\n", encoding="utf-8")

# Install pytest automatically if running on a fresh Google Colab VM, then run tests
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pytest"], check=True)
result = subprocess.run([sys.executable, "-m", "pytest", "-v", "test_smart_waste.py"], capture_output=True, text=True)
print(result.stdout)
