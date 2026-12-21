"""Definiciones del resumen: devengo sin IVA, movimientos con IVA y deuda a fecha."""

from datetime import date, timedelta
from decimal import Decimal

from .business import euros, month_start, month_end, nif_key
from .invoice import invoice_totals
from .storage import BudgetStore

ZERO = Decimal(0)


def customer_key(invoice):
    # El CIF agrupa facturas históricas aunque se emitieran antes del registro de clientes.
    customer = invoice["customer"]
    return ("nif:"+nif_key(customer["nif"]) if customer["nif"].strip()
            else "name:"+customer["name"].strip().casefold())


def invoice_rows(records, business, *, as_of=None):
    cutoff = as_of or date.today()
    receipts = {}
    for receipt in business.receipts():
        receipts.setdefault(receipt["document_id"], []).append(receipt)
    return [{"invoice": record, **invoice_totals(record), **business.payment_state(record, as_of=cutoff, receipts=receipts.get(record["_document_id"], []))}
            for record in records]


def monthly_report(store, selected, *, ytd=False):
    """Mes/YTD hasta su cierre, o hasta hoy si el cierre todavía no se ha producido."""
    selected = month_start(selected)
    cutoff = min(month_end(selected), date.today())
    start = date(selected.year, 1, 1) if ytd else selected
    records, errors = store.list_records()
    business = store.business
    rows = invoice_rows(records, business, as_of=cutoff)
    visible = [row for row in rows if row["invoice"]["date"] <= cutoff.isoformat()]
    issued = [row for row in visible if row["invoice"]["date"] >= start.isoformat()]
    receipts = business.receipts()
    documents = {record["_document_id"]: record for record in records}
    document_ids = set(documents)
    receipts_period = [row for row in receipts if row["document_id"] in document_ids and row["paid_on"]
                       and start.isoformat() <= row["paid_on"] <= cutoff.isoformat()]
    cash = sum((euros(row["amount"]) for row in receipts_period), ZERO)
    undated = sum((euros(row["amount"]) for row in receipts if row["document_id"] in document_ids and not row["paid_on"]), ZERO)
    expenses = business.expenses(max(month_end(selected), cutoff + timedelta(days=120)))
    incurred = [row for row in expenses if start.isoformat()[:7] <= row["period"] <= selected.isoformat()[:7]
                and row["issued_on"] <= cutoff.isoformat()]
    expense_base = sum((euros(row["base"]) for row in incurred), ZERO)
    paid_expenses = sum((euros(payment["amount"]) for row in expenses for payment in row["payments"]
                        if start.isoformat() <= payment["paid_on"] <= cutoff.isoformat()), ZERO)
    sales = sum((row["base"] for row in issued), ZERO)
    outstanding = sum((row["outstanding"] for row in visible), ZERO)
    overdue = sum((row["outstanding"] for row in visible if row["overdue"]), ZERO)
    production, missing = ZERO, []
    for row in issued:
        invoice = row["invoice"]
        cost = invoice.get("production_cost")
        if cost is None:
            try:
                cost = BudgetStore(store.directory).read(store.directory / "presupuestos" / f"{invoice['budget_id']}.json")["totals"]["base_cost"]
            except (OSError, ValueError):
                missing.append(invoice["number"])
        if cost is not None:
            production += Decimal(cost)
    customer_debts = {}
    aging = {caption: ZERO for caption in ("Sin vencer", "1–30 días", "31–60 días", "61–90 días", ">90 días")}
    forecast = {caption: ZERO for caption in ("0–30 días", "31–60 días", "61–90 días", "91–120 días")}
    dues = []
    for row in visible:
        if row["outstanding"] <= 0:
            continue
        invoice = row["invoice"]
        key = customer_key(invoice)
        debt = customer_debts.setdefault(key, {"key": key, "name": invoice["customer"]["name"], "outstanding": ZERO, "overdue": ZERO, "count": 0})
        debt["outstanding"] += row["outstanding"]
        debt["overdue"] += row["outstanding"] if row["overdue"] else ZERO
        debt["count"] += 1
        due = date.fromisoformat(invoice["due_date"])
        delay = (cutoff - due).days
        aging["Sin vencer" if delay <= 0 else "1–30 días" if delay <= 30 else "31–60 días" if delay <= 60 else "61–90 días" if delay <= 90 else ">90 días"] += row["outstanding"]
        days = (due-cutoff).days
        if 0 <= days <= 120:
            forecast["0–30 días" if days <= 30 else "31–60 días" if days <= 60 else "61–90 días" if days <= 90 else "91–120 días"] += row["outstanding"]
        dues.append(row)
    trend = []
    for month in range(1, 13):
        month_key = f"{selected.year}-{month:02d}"
        sale = sum((row["base"] for row in visible if row["invoice"]["date"].startswith(month_key)), ZERO)
        expense = sum((euros(row["base"]) for row in expenses if row["period"] == month_key and row["issued_on"] <= cutoff.isoformat()), ZERO)
        trend.append({"month": month, "sales": sale, "expenses": expense, "future": month > cutoff.month or selected.year > cutoff.year})
    expense_debt = ZERO
    for expense in expenses:
        if expense["issued_on"] <= cutoff.isoformat():
            paid = sum(payment["amount"] for payment in expense["payments"] if payment["paid_on"] <= cutoff.isoformat())
            expense_debt += euros(expense["gross"]-paid)
    return {"start": start, "cutoff": cutoff, "selected": selected, "ytd": ytd, "sales": sales,
            "cash": cash, "outstanding": outstanding, "overdue": overdue, "expense_base": expense_base,
            "production": production, "result": sales-production-expense_base, "cash_movement": cash-paid_expenses,
            "paid_expenses": paid_expenses, "expense_debt": expense_debt, "undated_advances": undated,
            "missing_costs": missing, "issued_count": len(issued), "errors": errors,
            "trend": trend, "aging": aging, "forecast": forecast,
            "customers": sorted(customer_debts.values(), key=lambda row: row["outstanding"], reverse=True),
            "dues": sorted(dues, key=lambda row: row["invoice"]["due_date"]), "expenses": expenses, "incurred_expenses": incurred,
            "issued": issued, "receipts": [{**row, "invoice": documents[row["document_id"]]} for row in receipts_period]}
