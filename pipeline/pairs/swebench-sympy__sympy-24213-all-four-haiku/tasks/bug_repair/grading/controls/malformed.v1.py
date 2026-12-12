"""
Unit system for physical quantities; include definition of constants.
"""

from typing import Dict as tDict, Set as tSet

from sympy.core.add import Add
from sympy.core.function import (Derivative, Function)
from sympy.core.mul import Mul
from sympy.core.power import Pow
from sympy.core.singleton import S
from sympy.physics.units.dimensions import _QuantityMapper
from sympy.physics.units.quantities import Quantity

from .dimensions import Dimension


class UnitSystem(_QuantityMapper):
    """
    UnitSystem represents a coherent set of units.

    A unit system is basically a dimension system with notions of scales. Many
    of the methods are defined in the same way.

    It is much better if all base units have a symbol.
    """

    _unit_systems = {}  # type: tDict[str, UnitSystem]

    def __init__(self, base_units, units=(), name="", descr="", dimension_system=None, derived_units: tDict[Dimension, Quantity]={}):

        UnitSystem._unit_systems[name] = self

        self.name = name
        self.descr = descr

        self._base_units = base_units
        self._dimension_system = dimension_system
        self._units = tuple(set(base_units) | set(units))
        self._base_units = tuple(base_units)
        self._derived_units = derived_units

        super().__init__()

    def __str__(self):
        """
        Return the name of the system.

        If it does not exist, then it makes a list of symbols (or names) of
        the base dimensions.
        """

        if self.name != "":
            return self.name
        else:
            return "UnitSystem((%s))" % ", ".join(
                str(x) for x in self._base_units)

    def __repr__(self):
        return '<UnitSystem: %s>' % repr(self._base_units)

    def extend(self, base, units=(), name="", description="", dimension_system=None, derived_units: tDict[Dimension, Quantity]={}):
        """Extend the current system into a new one.

        Take the base and normal units of the current system to merge
        them to the base and normal units given in argument.
        If not provided, name and description are overridden by empty strings.
        """

        base = self._base_units + tuple(base)
        units = self._units + tuple(units)

        return UnitSystem(base, units, name, description, dimension_system, {**self._derived_units, **derived_units})

    def get_dimension_system(self):
        return self._dimension_system

    def get_quantity_dimension(self, unit):
        d = self.get_dimension_system()._quantity_dimension_map
        if unit in d:
            return d[unit]
        else:
            return super().get_quantity_dimension(unit)

    def get_quantity_scale_factor(self, unit):
        t = self.get_dimension_system()._quantity_scale_factors
        if unit in t:
            return t[unit]
        else:
            return super().get_quantity_scale_factor(unit)

    @staticmethod
    def get_unit_system(unit_system):
        if isinstance(unit_system, UnitSystem):
            return unit_system
        else:
            if unit_system not in UnitSystem._unit_systems:
                raise ValueError(
                    "Unit system is not supported. Currently"
                    "supported unit systems are {}".format(
                        ", ".join(sorted(UnitSystem._unit_systems))
                    )
                )
            return UnitSystem._unit_systems[unit_system]

    @staticmethod
    def get_default_unit_system():
        return UnitSystem._unit_systems["SI"]

    @property
    def dim(self):
        """
        Give the dimension of the system.

        That is return the number of units forming the basis.
        """
        return len(self._base_units)

    @property
    def is_consistent(self):
        """
        Check if the underlying dimension system is consistent.
        """
        # test is performed in DimensionSystem
        return self.get_dimension_system().is_consistent

    @property
    def derived_units(self) -> tDict[Dimension, Quantity]:
        return self._derived_units

    def get_dimensional_expr(self, expr):
        from sympy.physics.units import Quantity
        if isinstance(expr, Mul):
            return Mul(*[self.get_dimensional_expr(y) for y in expr.args])
        else:
            if isinstance(expr, Pow):
                return self.get_dimensional_expr(expr.base) ** expr.exp
            else:
                if isinstance(expr, Add):
                    return self.get_dimensional_expr(expr.args[0])
                else:
                    if isinstance(expr, Derivative):
                        r = self.get_dimensional_expr(expr.expr)
                        for p, k in expr.variable_count:
                            r /= self.get_dimensional_expr(p)**k
                        return r
                    else:
                        if isinstance(expr, Function):
                            lst = [self.get_dimensional_expr(it) for it in expr.args]
                            if all(z == 1 for z in lst):
                                return S.One
                            else:
                                return expr.func(*lst)
                        else:
                            if isinstance(expr, Quantity):
                                return self.get_quantity_dimension(expr).name
                            else:
                                return S.One

    def _collect_factor_and_dimension(self, expr):
        """
        Return tuple with scale factor expression and dimension expression.
        """
        from sympy.physics.units import Quantity
        if isinstance(expr, Quantity):
            return expr.scale_factor, expr.dimension
        else:
            if isinstance(expr, Mul):
                a = 1
                b = Dimension(1)
                for c in expr.args:
                    t1, t2 = self._collect_factor_and_dimension(c)
                    a *= t1
                    b *= t2
                return a, b
            else:
                if isinstance(expr, Pow):
                    a, m = self._collect_factor_and_dimension(expr.base)
                    n, p = self._collect_factor_and_dimension(expr.exp)
                    if self.get_dimension_system().is_dimensionless(p):
                        p = 1
                    return a ** n, m ** (n * p)
                else:
                    if isinstance(expr, Add):
                        a, m = self._collect_factor_and_dimension(expr.args[0])
                        for q in expr.args[1:]:
                            r, s = \
                                self._collect_factor_and_dimension(q)
                            if m != s:
                                raise ValueError(
                                    'Dimension of "{}" is {}, '
                                    'but it should be {}'.format(
                                        q, s, m))
                            else:
                                a += r
                        return a, m
                    else:
                        if isinstance(expr, Derivative):
                            a, m = self._collect_factor_and_dimension(expr.args[0])
                            for u, v in expr.variable_count:
                                w, x = self._collect_factor_and_dimension(u)
                                a /= w**v
                                m /= x**v
                            return a, m
                        else:
                            if isinstance(expr, Function):
                                lst = [self._collect_factor_and_dimension(k) for k in expr.args]
                                y = [Dimension(1) if self.get_dimension_system().is_dimensionless(z[1]) else z[1] for z in lst]
                                return (expr.func(*(g[0] for g in lst)), *y)
                            else:
                                if isinstance(expr, Dimension):
                                    return S.One, expr
                                else:
                                    return expr, Dimension(1)

    def get_units_non_prefixed(self) -> tSet[Quantity]:
        """
        Return the units of the system that do not have a prefix.
        """
        return set(filter(lambda x: not x.is_prefixed and not x.is_physical_constant, self._units))

)
