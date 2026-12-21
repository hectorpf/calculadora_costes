from decimal import Decimal
import unittest

from calculadora_costes.calculator import calculate_cost, parse_decimal


class CalculatorTests(unittest.TestCase):
    def test_thousand_book_example_uses_provisional_markup(self):
        # Valores inventados para comprobar la fórmula; no son tarifas de la empresa.
        result = calculate_cost(
            quantity=4000,
            fixed_cost=Decimal("25"),
            unit_cost=Decimal("1.25"),
            benefit_percent=Decimal("20"),
        )
        self.assertEqual(result.base_cost, Decimal("5025.00"))
        self.assertEqual(result.benefit_amount, Decimal("1005.00"))
        self.assertEqual(result.final_price, Decimal("6030.00"))

    def test_spanish_decimal_comma(self):
        self.assertEqual(parse_decimal("1.234,56"), Decimal("1234.56"))
        self.assertEqual(parse_decimal("19,90"), Decimal("19.90"))

    def test_rejects_zero_quantity(self):
        with self.assertRaises(ValueError):
            calculate_cost(
                quantity=0,
                fixed_cost=Decimal("0"),
                unit_cost=Decimal("1"),
                benefit_percent=Decimal("0"),
            )


if __name__ == "__main__":
    unittest.main()
