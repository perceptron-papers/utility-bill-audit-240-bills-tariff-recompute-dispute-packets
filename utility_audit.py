"""Multi-site utility bill audit, run inside a Floo sandbox.
Phase 1 seeds 240 simulated bills (60 sites x 4 months) as files, recomputes
each against the tariff, writes approval_queue.json. Phase 2 reads the
approval file, writes dispute packets, scores against planted truth.
Simulated data, zero model calls.
"""
import hashlib, json, os, random, sys, time

TARIFF = {"energy_per_kwh": 0.118, "demand_per_kw": 14.50, "customer_charge": 38.0,
          "tax_rate": 0.0625, "late_fee": 25.0}

def expected(b):
    energy = round(b["kwh"] * TARIFF["energy_per_kwh"], 2)
    demand = round(b["peak_kw"] * TARIFF["demand_per_kw"], 2)
    subtotal = round(energy + demand + TARIFF["customer_charge"], 2)
    tax = 0.0 if b["tax_exempt"] else round(subtotal * TARIFF["tax_rate"], 2)
    return {"energy": energy, "demand": demand, "customer": TARIFF["customer_charge"],
            "tax": tax, "late_fee": 0.0, "total": round(subtotal + tax, 2)}

def seed():
    rng = random.Random(1219)
    os.makedirs("/work/bills", exist_ok=True)
    bills, planted = [], {}
    kinds = (["demand_ratchet"] * 12 + ["estimated_no_trueup"] * 10 +
             ["wrong_rate_schedule"] * 9 + ["duplicate_meter"] * 7 +
             ["tax_on_exempt"] * 8 + ["late_fee_autopay"] * 6)
    error_slots = set(rng.sample(range(240), len(kinds)))
    kind_iter = iter(kinds)
    for i in range(240):
        site, month = i // 4 + 1, i % 4 + 1
        b = {"bill": f"UB-{i+1:04d}", "site": f"site-{site:02d}", "month": month,
             "meter": f"M{site:03d}", "kwh": rng.randint(4200, 18500),
             "peak_kw": round(rng.uniform(28, 140), 1),
             "tax_exempt": site % 6 == 0, "autopay": site % 3 != 0}
        exp = expected(b)
        billed = dict(exp)
        if i in error_slots:
            kind = next(kind_iter)
            if kind == "demand_ratchet":  # billed on last summer peak, not this month
                billed["demand"] = round(exp["demand"] * rng.uniform(1.25, 1.6), 2)
            elif kind == "estimated_no_trueup":  # estimated kwh billed, actual lower
                billed["energy"] = round((b["kwh"] + rng.randint(900, 3200)) * TARIFF["energy_per_kwh"], 2)
            elif kind == "wrong_rate_schedule":  # residential energy rate on a commercial meter
                billed["energy"] = round(b["kwh"] * 0.164, 2)
            elif kind == "duplicate_meter":  # customer charge + demand billed twice
                billed["customer"] = TARIFF["customer_charge"] * 2
                billed["demand"] = round(exp["demand"] * 2, 2)
            elif kind == "tax_on_exempt":
                b["tax_exempt"] = True
                exp = expected(b); billed = dict(exp)
                billed["tax"] = round(exp["total"] * TARIFF["tax_rate"], 2)
            elif kind == "late_fee_autopay":
                b["autopay"] = True
                billed["late_fee"] = TARIFF["late_fee"]
            billed["total"] = round(sum(v for k, v in billed.items() if k != "total"), 2)
            planted[b["bill"]] = kind
        b["billed"] = billed
        bills.append(b)
        json.dump(b, open(f"/work/bills/{b['bill']}.json", "w"), indent=1)
    json.dump(TARIFF, open("/work/tariff.json", "w"), indent=1)
    json.dump(planted, open("/work/planted.json", "w"), indent=1)
    return bills

def audit():
    flagged = {}
    for fname in sorted(os.listdir("/work/bills")):
        b = json.load(open(f"/work/bills/{fname}"))
        exp, billed, reasons = expected(b), b["billed"], []
        if billed["demand"] > exp["demand"] * 1.9:
            reasons.append("duplicate_meter")
        elif billed["demand"] > exp["demand"] + 0.01:
            reasons.append("demand_ratchet")
        if billed["energy"] > exp["energy"] + 0.01:
            implied_rate = billed["energy"] / b["kwh"]
            reasons.append("wrong_rate_schedule" if abs(implied_rate - 0.164) < 0.001
                           else "estimated_no_trueup")
        if billed["customer"] > exp["customer"] + 0.01 and "duplicate_meter" not in reasons:
            reasons.append("duplicate_meter")
        if b["tax_exempt"] and billed["tax"] > 0.01:
            reasons.append("tax_on_exempt")
        if b["autopay"] and billed["late_fee"] > 0.01:
            reasons.append("late_fee_autopay")
        over = round(billed["total"] - exp["total"], 2)
        if over > 0.01:
            flagged[b["bill"]] = {"site": b["site"], "billed": billed["total"],
                                  "expected": exp["total"], "overcharge": over,
                                  "reasons": sorted(set(reasons))}
    return flagged

def phase1():
    t0 = time.perf_counter()
    seed()
    flagged = audit()
    by_reason = {}
    for v in flagged.values():
        for r in v["reasons"]:
            by_reason[r] = by_reason.get(r, 0) + 1
    queue = {"audited": 240, "flagged": flagged,
             "overcharge_total": round(sum(v["overcharge"] for v in flagged.values()), 2)}
    json.dump(queue, open("/work/approval_queue.json", "w"), indent=1)
    print(json.dumps({"audited": 240, "flagged_count": len(flagged),
                      "overcharge_total": queue["overcharge_total"],
                      "by_reason": by_reason,
                      "audit_seconds": round(time.perf_counter() - t0, 4)}))

def phase2():
    approval = json.load(open("/work/approvals.json"))
    assert approval["decision"] == "file_disputes", approval
    queue = json.load(open("/work/approval_queue.json"))
    planted = json.load(open("/work/planted.json"))
    os.makedirs("/work/disputes", exist_ok=True)
    manifest = {}
    for bill, v in sorted(queue["flagged"].items()):
        packet = {"bill": bill, **v, "action": "dispute_with_utility"}
        raw = json.dumps(packet, sort_keys=True)
        manifest[bill] = hashlib.sha256(raw.encode()).hexdigest()
        json.dump(packet, open(f"/work/disputes/{bill}.json", "w"), indent=1)
    json.dump(manifest, open("/work/disputes/manifest.json", "w"), indent=1)
    tp = len(set(queue["flagged"]) & set(planted))
    reason_match = sum(1 for b in planted if b in queue["flagged"]
                       and planted[b] in queue["flagged"][b]["reasons"])
    print(json.dumps({"dispute_packets": len(manifest), "true_positives": tp,
                      "false_positives": len(queue["flagged"]) - tp,
                      "false_negatives": len(planted) - tp,
                      "reason_match": reason_match,
                      "overcharge_total": queue["overcharge_total"]}))

if __name__ == "__main__":
    {"phase1": phase1, "phase2": phase2}[sys.argv[1]]()
