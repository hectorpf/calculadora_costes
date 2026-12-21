from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Product:
    code: str
    name: str
    category: str
    unit: str
    fixed_cost: Decimal
    unit_cost: Decimal
    notes: str = ""
    active: bool = True


@dataclass(frozen=True)
class BudgetLine:
    product: Product
    quantity: int


@dataclass(frozen=True)
class BudgetTotals:
    fixed_total: Decimal
    variable_total: Decimal
    base_cost: Decimal
    benefit_amount: Decimal
    final_price: Decimal
    markup_percent: Decimal
    margin_percent: Decimal


@dataclass(frozen=True)
class CostBreakdown:
    quantity: int
    fixed_cost: Decimal
    unit_cost: Decimal
    variable_total: Decimal
    base_cost: Decimal
    benefit_percent: Decimal
    benefit_amount: Decimal
    final_price: Decimal
