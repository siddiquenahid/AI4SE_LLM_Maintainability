import math


def poly(xs: list, x: float):
    """
    Evaluates polynomial with coefficients xs at point x.
    return xs[0] + xs[1] * x + xs[1] * x^2 + .... xs[n] * x^n
    """
    return sum([v1 * math.pow(x, i) for i, v1 in enumerate(xs)])


def find_zero(xs: list):
    v2, v3 = -1., 1.
    while poly(xs, v2) * poly(xs, v3) > 0:
        v2 *= 2.0
        v3 *= 2.0
    while v2 - v3 > 1e-10:
        v4 = (v2 + v3) / 2.0
        if poly(xs, v4) * poly(xs, v2) > 0:
            v2 = v4
        else:
            v3 = v4
    return v2
