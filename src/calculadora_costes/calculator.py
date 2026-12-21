import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from .models import BudgetLine, BudgetTotals, CostBreakdown, Product

CENT = Decimal("0.01")
ZERO = Decimal("0")
HUNDRED = Decimal("100")


def parse_decimal(value, *, field_name: str = "valor") -> Decimal:
    normalized = str(value).strip().replace("€", "").replace(" ", "").replace("\u00a0", "")
    if not normalized:
        raise ValueError(f"Introduce {field_name}.")
    if "," in normalized and "." in normalized:
        normalized = normalized.replace(".", "").replace(",", ".")
    else:
        normalized = normalized.replace(",", ".")
    try:
        number = Decimal(normalized)
    except InvalidOperation as exc:
        raise ValueError(f"Revisa {field_name}: debe ser un número.") from exc
    if not number.is_finite():
        raise ValueError(f"Revisa {field_name}: debe ser un número finito.")
    return number


def parse_quantity(value: str) -> int:
    text = value.strip()
    if not re.fullmatch(r"\d+|\d{1,3}(?:\.\d{3})+", text):
        raise ValueError("La cantidad debe ser un número entero, por ejemplo 4000.")
    quantity = int(text.replace(".", ""))
    if quantity <= 0:
        raise ValueError("La cantidad debe ser mayor que cero.")
    return quantity


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def format_money(value: Decimal) -> str:
    return f"{money(value):,.2f}".translate(str.maketrans({",": ".", ".": ","})) + " €"


def format_number(value: Decimal, places: int = 2) -> str:
    text = f"{value:.{places}f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") or "0"


def line_cost(line: BudgetLine) -> Decimal:
    return money(line.product.fixed_cost) + money(line.product.unit_cost * line.quantity)


def calculate_budget(lines, benefit_percent: Decimal, mode: str = "markup") -> BudgetTotals:
    if not lines:
        raise ValueError("Añade al menos un servicio al presupuesto.")
    if not benefit_percent.is_finite() or benefit_percent < ZERO:
        raise ValueError("El porcentaje debe ser un número positivo o cero.")
    if mode not in ("markup", "margin"):
        raise ValueError("Elige porcentaje sobre coste o margen sobre venta.")
    if mode == "margin" and benefit_percent >= HUNDRED:
        raise ValueError("El margen sobre venta debe ser menor del 100 %.")
    seen, fixed, variable = set(), ZERO, ZERO
    for line in lines:
        if type(line.quantity) is not int or line.quantity <= 0:
            raise ValueError("Las cantidades deben ser enteros mayores que cero.")
        if line.product.code.casefold() in seen:
            raise ValueError("Agrupa las unidades de un mismo servicio en una sola línea.")
        seen.add(line.product.code.casefold())
        for cost in (line.product.fixed_cost, line.product.unit_cost):
            if not cost.is_finite() or cost < ZERO:
                raise ValueError(f"Revisa los costes de {line.product.name}.")
        fixed += money(line.product.fixed_cost)
        variable += money(line.product.unit_cost * line.quantity)
    base = money(fixed + variable)
    if mode == "margin":
        final = money(base / (Decimal("1") - benefit_percent / HUNDRED))
        benefit = money(final - base)
    else:
        benefit = money(base * benefit_percent / HUNDRED)
        final = money(base + benefit)
    return BudgetTotals(
        fixed_total=money(fixed), variable_total=money(variable), base_cost=base,
        benefit_amount=benefit, final_price=final,
        markup_percent=benefit / base * HUNDRED if base else ZERO,
        margin_percent=benefit / final * HUNDRED if final else ZERO,
    )


def calculate_cost(*, quantity: int, fixed_cost: Decimal, unit_cost: Decimal,
                   benefit_percent: Decimal) -> CostBreakdown:
    """Entrada de una línea conservada para los usos iniciales del proyecto."""
    product = Product("ITEM", "Producto", "", "unidad", fixed_cost, unit_cost)
    result = calculate_budget([BudgetLine(product, quantity)], benefit_percent)
    return CostBreakdown(quantity, money(fixed_cost), unit_cost,
                         money(unit_cost * quantity), result.base_cost,
                         benefit_percent, result.benefit_amount, result.final_price)
