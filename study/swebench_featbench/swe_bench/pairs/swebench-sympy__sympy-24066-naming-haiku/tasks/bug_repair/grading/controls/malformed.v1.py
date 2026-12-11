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
        tmp = self.get_dimension_system()._quantity_dimension_map
        if unit in tmp:
            return tmp[unit]
        return super().get_quantity_dimension(unit)

    def get_quantity_scale_factor(self, unit):
        tbl = self.get_dimension_system()._quantity_scale_factors
        if unit in tbl:
            return tbl[unit]
        return super().get_quantity_scale_factor(unit)

    @staticmethod
    def get_unit_system(unit_system):
        if isinstance(unit_system, UnitSystem):
            return unit_system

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
            return Mul(*[self.get_dimensional_expr(x) for x in expr.args])
        elif isinstance(expr, Pow):
            return self.get_dimensional_expr(expr.base) ** expr.exp
        elif isinstance(expr, Add):
            return self.get_dimensional_expr(expr.args[0])
        elif isinstance(expr, Derivative):
            res = self.get_dimensional_expr(expr.expr)
            for var, n in expr.variable_count:
                res /= self.get_dimensional_expr(var)**n
            return res
        elif isinstance(expr, Function):
            vals = [self.get_dimensional_expr(v) for v in expr.args]
            if all(e == 1 for e in vals):
                return S.One
            return expr.func(*vals)
        elif isinstance(expr, Quantity):
            return self.get_quantity_dimension(expr).name
        return S.One

    def _collect_factor_and_dimension(self, expr):
        """
        Return tuple with scale factor expression and dimension expression.
        """
        from sympy.physics.units import Quantity
        if isinstance(expr, Quantity):
            return expr.scale_factor, expr.dimension
        elif isinstance(expr, Mul):
            s = 1
            t = Dimension(1)
            for x in expr.args:
                p, q = self._collect_factor_and_dimension(x)
                s *= p
                t *= q
            return s, t
        elif isinstance(expr, Pow):
            s, r = self._collect_factor_and_dimension(expr.base)
            u, w = self._collect_factor_and_dimension(expr.exp)
            if self.get_dimension_system().is_dimensionless(w):
                w = 1
            return s ** u, r ** (u * w)
        elif isinstance(expr, Add):
            s, r = self._collect_factor_and_dimension(expr.args[0])
            for y in expr.args[1:]:
                g, h = \
                    self._collect_factor_and_dimension(y)
                if r != h:
                    raise ValueError(
                        'Dimension of "{}" is {}, '
                        'but it should be {}'.format(
                            y, h, r))
                s += g
            return s, r
        elif isinstance(expr, Derivative):
            s, r = self._collect_factor_and_dimension(expr.args[0])
            for v, n in expr.variable_count:
                k, m = self._collect_factor_and_dimension(v)
                s /= k**n
                r /= m**n
            return s, r
        elif isinstance(expr, Function):
            z = [self._collect_factor_and_dimension(
                x) for x in expr.args]
            return (expr.func(*(c[0] for c in z)),
                    *(e[1] for e in z))
        elif isinstance(expr, Dimension):
            return S.One, expr
        else:
            return expr, Dimension(1)

    def get_units_non_prefixed(self) -> tSet[Quantity]:
        """
        Return the units of the system that do not have a prefix.
        """
        return set(filter(lambda x: not x.is_prefixed and not x.is_physical_constant, self._units))

)
