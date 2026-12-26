# -*- coding: utf-8 -*-
"""Land Rover specs re-read from Thai pages (26 Dec 2026), because Thana wants the car as sold in Thailand.

The other 34 new cars were already sourced from Thai pages. For the Land Rovers this
* uses the electric range Thai pages give (Defender 110 PHEV 43 km, Range Rover 116 km) and recalculates consumption
* confirms airbags and equipment from Thai listings of the same model
* records that landrover.co.th itself links to the technical data sheets used for consumption, boot and clearance

Run once from backend/:  python3 scripts/data_update_2026_12h.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import data_update_2026_12e as add  # noqa: E402
import data_update_2026_12f as fix  # noqa: E402
import data_update_2026_12g as lr  # noqa: E402

MARK = "Thai-page check 26 Dec 2026"
ZIG = "zigwheels.co.th/en/new-cars/land-rover/"
SEEN = "front, side and curtain; counted from the airbag positions listed"
SHEETS = {"def": (242, 316, 317, 318), "rrs": (320,), "rr": (321,)}  # landrover.co.th/wltp/<key> opens the sheet
R242 = "headlightmag.com/?p=172880 and autolifethailand.tv/official-price-land-rover-defender-110-trophy-edition-thailand/"
R321 = "landrover.co.th/range-rover/27my/range-rover/overview"

# id: battery kWh, range km, source / airbags source / equipment confirmed / length source
FIX = {
    242: dict(range=(19.2, 43, R242), spec=(["rear_ac_vents", "rear_seat_fold_flat"], ZIG + "defender-110/specifications (2.0 AWD SE Plus)"),
              length=ZIG + "defender-110/specifications"),
    316: dict(length=ZIG + "defender-90"),
    317: dict(spec=(["rear_seat_fold_flat"], "landrover.co.th/defender/27my/defender-110/overview"),
              length="headlightmag.com/official-price-land-rover-defender-90-110/"),
    318: dict(airbags=ZIG + "defender-130 (" + SEEN + ")", length="autolifethailand.tv/official-price-land-rover-defender-130-lwb/"),
    319: dict(spec=(["rear_ac_vents"], ZIG + "range-rover-velar/specifications (2.0 AWD Dynamic SE)"),
              length=ZIG + "range-rover-velar/specifications"),
    320: dict(range=(38.2, 118, "landrover.co.th/range-rover/27my/range-rover-sport/overview"),
              airbags=ZIG + "range-rover-sport/specifications (" + SEEN + "); same positions on the PHEV SE: "
                              "euroncap.com/en/results/land-rover/range-rover-sport/47131",
              spec=(["adas", "ground_clearance_mm", "isofix", "rear_ac_vents", "rear_seat_fold_flat"],
                    ZIG + "range-rover-sport/specifications and landrover.co.th/showroom/range-rover-sport-2025-phev-p460e-petrol-"
                          "plug-in-hybrid-giola-green-116793 (Thai stock car)"),
              length="headlightmag.com/2023-05-03-range-rover-sport-thailand/"),
    321: dict(range=(38.2, 116, R321),
              airbags=ZIG + "range-rover/specifications (" + SEEN + "); same positions: euroncap.com/en/results/land-rover/range-rover/47130",
              spec=(["adas", "isofix", "rear_ac_vents"],
                    "landrover.co.th/showroom/undefined-range-rover-2024-phev-p460e-petrol-plug-in-hybrid-santprini-black-76305 "
                    "(Thai stock car, Autobiography LWB); rear vents: " + ZIG + "range-rover/specifications"),
              length="autolifethailand.tv/official-price-all-new-range-rover-thailand/"),
}


def new_source(source, cid, f):
    notes = source.split(" · ")
    if "airbags" in f:
        notes[0] = notes[0].replace(". Not yet verified: airbags", "")
    new = []
    if "range" in f:
        kwh, km, src = f["range"]
        notes = [n for n in notes if not n.startswith(("Consumption", "Electric range"))]
        new += ["Electric range %d km WLTP: %s" % (km, src),
                "Consumption calculated %.1f kWh/100km = battery %s kWh / official range %d km WLTP (not a published consumption "
                "figure): https://%s" % (kwh / km * 100, kwh, km, src.split(" and ")[0])]
    if "airbags" in f:
        new.append("Airbags 6: " + f["airbags"])
    if "spec" in f:
        new.append("Specs %s: %s" % (", ".join(f["spec"][0]), f["spec"][1]))
    notes = [n for n in notes if not n.startswith("Length")]
    new.append("Length: " + f["length"])
    for key, ids in SHEETS.items():
        if cid in ids:
            new.append("The official technical data sheet is the one Land Rover Thailand links to: landrover.co.th/wltp/" + key)
    return " · ".join(notes + [MARK] + ["%s, %s" % (n, add.READ) for n in new])


def main():
    specs, over, dims = (fix.load(n) for n in ("car_specs.json", "car_specs_overrides.json", "car_dimensions.json"))
    by_id = {c["id"]: c for c in specs}
    assert MARK not in by_id[242]["source"], "already applied"
    text = open(add.DB, encoding="utf-8", newline="").read()
    for cid, f in FIX.items():
        row, ov = by_id[cid], over[str(cid)]
        source = new_source(row["source"], cid, f)
        sure = {k: row[k] for k in f.get("spec", ([],))[0]}
        if "range" in f:
            kwh, km, _ = f["range"]
            sure["economy"] = round(km / kwh, 2)
            text = lr.edit_line(text, cid, {"consumption": "%s km/kWh" % sure["economy"]})
        for rec in (row, ov):
            rec.update(sure, source=source)
            rec["estimated"] = [x for x in rec.get("estimated", []) if x not in sure]
        dims["verified"][str(cid)] = "%s, %s" % (f["length"], add.READ)
    open(add.DB, "w", encoding="utf-8", newline="").write(text)
    fix.save("car_specs.json", specs)
    fix.save("car_specs_overrides.json", over)
    fix.save("car_dimensions.json", dims)
    lr.refresh_audit(set(FIX))


if __name__ == "__main__":
    main()
