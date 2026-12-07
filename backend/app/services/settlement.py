"""
Final settlement from ACTUAL expenses and ACTUAL harvest sale (deterministic, transparent).

produce_share : revenue split by the ratio. Each head's actual cost is owed by owner/farmer per the
                agreed allocation; if someone paid a head that the other party owes, a balancing transfer
                is computed.
profit_share  : every expense is first reimbursed to whoever paid it; the remaining net profit
                (or loss) is split by the ratio.
"""
from agrisetu_ml.economics import COST_HEADS


def compute_settlement(revenue, farmer_pct, owner_pays, expenses, mode):
    s = farmer_pct / 100
    per_head = {h: {"total": 0.0, "owner_paid": 0.0, "farmer_paid": 0.0} for h in COST_HEADS}
    for e in expenses:
        row = per_head.setdefault(e["head"], {"total": 0.0, "owner_paid": 0.0, "farmer_paid": 0.0})
        row["total"] += e["amount_rs"]
        row["owner_paid" if e["paid_by"] == "OWNER" else "farmer_paid"] += e["amount_rs"]
    owner_paid = sum(r["owner_paid"] for r in per_head.values())
    farmer_paid = sum(r["farmer_paid"] for r in per_head.values())
    total = owner_paid + farmer_paid
    owner_owes = sum(r["total"] * owner_pays.get(h, 0) for h, r in per_head.items())
    farmer_owes = total - owner_owes

    out = {"mode": mode, "revenue_rs": round(revenue), "total_expenses_rs": round(total),
           "expenses_paid": {"owner_rs": round(owner_paid), "farmer_rs": round(farmer_paid)},
           "per_head": {h: {k: round(v) for k, v in r.items()} for h, r in per_head.items() if r["total"]},
           "farmer_share_pct": farmer_pct}
    if mode == "produce_share":
        # positive transfer = owner pays farmer (farmer covered costs the owner agreed to bear)
        transfer = owner_owes - owner_paid
        owner_cash = (1 - s) * revenue - transfer
        farmer_cash = s * revenue + transfer
        out |= {
            "allocated_costs": {"owner_rs": round(owner_owes), "farmer_rs": round(farmer_owes)},
            "gross_share": {"owner_rs": round((1 - s) * revenue), "farmer_rs": round(s * revenue)},
            "balancing_transfer_owner_to_farmer_rs": round(transfer),
            "final_payout_from_sale": {"owner_rs": round(owner_cash), "farmer_rs": round(farmer_cash)},
            "net_profit": {"owner_rs": round((1 - s) * revenue - owner_owes), "farmer_rs": round(s * revenue - farmer_owes)},
        }
    else:
        net = revenue - total
        out |= {
            "net_distributable_profit_rs": round(net),
            "final_payout_from_sale": {"owner_rs": round(owner_paid + (1 - s) * net),
                                       "farmer_rs": round(farmer_paid + s * net)},
            "net_profit": {"owner_rs": round((1 - s) * net), "farmer_rs": round(s * net)},
        }
    out["check"] = "owner + farmer payout = revenue"
    return out
