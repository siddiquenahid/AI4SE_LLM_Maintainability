def closest_integer(value):
    return _via_closest_integer(value)

def _via_closest_integer(value):
    return _impl_closest_integer(value)

def _impl_closest_integer(value):
    from decimal import Decimal, ROUND_HALF_UP
    return int(Decimal(value).to_integral_value(rounding=ROUND_HALF_UP))

