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
        dmap = self.get_dimension_system()._quantity_dimension_map
        if unit in dmap:
            return dmap[unit]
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
            tmp = self.get_dimensional_expr(expr.expr)
            for y, n in expr.variable_count:
                tmp /= self.get_dimensional_expr(y)**n
            return tmp
        elif isinstance(expr, Function):
            lst = [self.get_dimensional_expr(item) for item in expr.args]
            if all(x == 1 for x in lst):
                return S.One
            return expr.func(*lst)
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
            res = 1
            acc = Dimension(1)
            for item in expr.args:
                t1, t2 = self._collect_factor_and_dimension(item)
                res *= t1
                acc *= t2
            return res, acc
        elif isinstance(expr, Pow):
            res, y = self._collect_factor_and_dimension(expr.base)
            s, w = self._collect_factor_and_dimension(expr.exp)
            if self.get_dimension_system().is_dimensionless(w):
                w = 1
            return res ** s, y ** (s * w)
        elif isinstance(expr, Add):
            res, y = self._collect_factor_and_dimension(expr.args[0])
            for v in expr.args[1:]:
                p, q = \
                    self._collect_factor_and_dimension(v)
                if y != q:
                    raise ValueError(
                        'Dimension of "{}" is {}, '
                        'but it should be {}'.format(
                            v, q, y))
                res += p
            return res, y
        elif isinstance(expr, Derivative):
            res, y = self._collect_factor_and_dimension(expr.args[0])
            for k, m in expr.variable_count:
                r, u = self._collect_factor_and_dimension(k)
                res /= r**m
                y /= u**m
            return res, y
        elif isinstance(expr, Function):
            lst = [self._collect_factor_and_dimension(item) for item in expr.args]
            tmp = [Dimension(1) if self.get_dimension_system().is_dimensionless(e[1]) else e[1] for e in lst]
            return (expr.func(*(g[0] for g in lst)), *tmp)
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
