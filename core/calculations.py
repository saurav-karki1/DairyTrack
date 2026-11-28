"""
DairyTrack – Calculation helpers.

All arithmetic uses Python Decimal with ROUND_HALF_UP to 2 decimal places.

Confirmed formulas:
  SNF  = (CLR / 4) + (0.21 × Fat) + 0.36          → round 2dp half-up
  Rate = (Fat × fat_unit_rate) + (SNF × snf_unit_rate) → round 2dp half-up
  Total = Rate × Quantity                            → round 2dp half-up
"""

from decimal import Decimal, ROUND_HALF_UP

_TWO = Decimal("0.01")


def _d(value) -> Decimal:
    """Convert any numeric value to Decimal."""
    return Decimal(str(value))


def calculate_snf(fat, clr) -> Decimal:
    """
    Calculate SNF from Fat (%) and CLR using the confirmed formula:
        SNF = (CLR / 4) + (0.21 × Fat) + 0.36
    Returns Decimal rounded to 2dp half-up.
    """
    fat = _d(fat)
    clr = _d(clr)
    snf = (clr / _d(4)) + (_d("0.21") * fat) + _d("0.36")
    return snf.quantize(_TWO, rounding=ROUND_HALF_UP)


def calculate_rate_per_litre(fat, snf, fat_unit_rate, snf_unit_rate) -> Decimal:
    """
    Rate per litre = (Fat × fat_unit_rate) + (SNF × snf_unit_rate)
    Returns Decimal rounded to 2dp half-up.
    """
    fat = _d(fat)
    snf = _d(snf)
    fur = _d(fat_unit_rate)
    sur = _d(snf_unit_rate)
    rate = (fat * fur) + (snf * sur)
    return rate.quantize(_TWO, rounding=ROUND_HALF_UP)


def calculate_total_amount(rate_per_litre, quantity) -> Decimal:
    """
    Total = rate_per_litre × quantity
    rate_per_litre must already be rounded to 2dp before calling this.
    Returns Decimal rounded to 2dp half-up.
    """
    total = _d(rate_per_litre) * _d(quantity)
    return total.quantize(_TWO, rounding=ROUND_HALF_UP)

