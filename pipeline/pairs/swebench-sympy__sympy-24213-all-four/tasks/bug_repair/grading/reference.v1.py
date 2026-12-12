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

        if not (self.name != ""):
            v1 = "UnitSystem((%s))" % ", ".join(
                str(d) for d in self._base_units)
        else:
            v1 = self.name
        return v1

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
        v2 = self._dimension_system._quantity_dimension_map
        if unit in v2:
            v3 = v2[unit]
        else:
            v3 = super().get_quantity_dimension(unit)
        return v3

    def get_quantity_scale_factor(self, unit):
        v4 = self._dimension_system._quantity_scale_factors
        if unit in v4:
            v5 = v4[unit]
        else:
            v5 = super().get_quantity_scale_factor(unit)
        return v5

    @staticmethod
    def get_unit_system(unit_system):
        if isinstance(unit_system, UnitSystem):
            v6 = unit_system
        else:
            if unit_system not in UnitSystem._unit_systems:
                raise ValueError(
                    "Unit system is not supported. Currently"
                    "supported unit systems are {}".format(
                        ", ".join(sorted(UnitSystem._unit_systems))
                    )
                )
            else:
                v6 = UnitSystem._unit_systems[unit_system]
        return v6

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
        return self._dimension_system.is_consistent

    @property
    def derived_units(self) -> tDict[Dimension, Quantity]:
        return self._derived_units

    def get_dimensional_expr(self, expr):
        from sympy.physics.units import Quantity
        if isinstance(expr, Mul):
            return Mul(*[self.get_dimensional_expr(i) for i in expr.args])
        else:
            if isinstance(expr, Pow):
                return self.get_dimensional_expr(expr.base) ** expr.exp
            else:
                if isinstance(expr, Add):
                    return self.get_dimensional_expr(expr.args[0])
                else:
                    if isinstance(expr, Derivative):
                        v7 = self.get_dimensional_expr(expr.expr)
                        for v8, v9 in expr.variable_count:
                            v7 /= self.get_dimensional_expr(v8)**v9
                        return v7
                    else:
                        if isinstance(expr, Function):
                            v10 = [self.get_dimensional_expr(v11) for v11 in expr.args]
                            if all(i == 1 for i in v10):
                                return S.One
                            else:
                                return expr.func(*v10)
                        else:
                            if isinstance(expr, Quantity):
                                return self.get_quantity_dimension(expr).name
        return S.One

    def _collect_factor_and_dimension(self, expr):
        """
        Return tuple with scale factor expression and dimension expression.
        """
        from sympy.physics.units import Quantity
        if isinstance(expr, Quantity):
            v12 = expr.scale_factor, expr.dimension
        else:
            if isinstance(expr, Mul):
                v13 = 1
                v14 = Dimension(1)
                for v15 in expr.args:
                    v16, v17 = self._collect_factor_and_dimension(v15)
                    v13 *= v16
                    v14 *= v17
                v12 = v13, v14
            else:
                if isinstance(expr, Pow):
                    v13, v18 = self._collect_factor_and_dimension(expr.base)
                    v19, v20 = self._collect_factor_and_dimension(expr.exp)
                    if self._dimension_system.is_dimensionless(v20):
                        v20 = 1
                    v12 = v13 ** v19, v18 ** (v19 * v20)
                else:
                    if isinstance(expr, Add):
                        v13, v18 = self._collect_factor_and_dimension(expr.args[0])
                        for v21 in expr.args[1:]:
                            v22, v23 = \
                    self._collect_factor_and_dimension(v21)
                            if not self._dimension_system.equivalent_dims(v18, v23):
                                raise ValueError(
                                    'Dimension of "{}" is {}, '
                                    'but it should be {}'.format(
                                        v21, v23, v18))
                            else:
                                v13 += v22
                        v12 = v13, v18
                    else:
                        if isinstance(expr, Derivative):
                            v13, v18 = self._collect_factor_and_dimension(expr.args[0])
                            for v24, v25 in expr.variable_count:
                                v26, v27 = self._collect_factor_and_dimension(v24)
                                v13 /= v26**v25
                                v18 /= v27**v25
                            v12 = v13, v18
                        else:
                            if isinstance(expr, Function):
                                v28 = [self._collect_factor_and_dimension(v30) for v30 in expr.args]
                                v29 = [Dimension(1) if self._dimension_system.is_dimensionless(d[1]) else d[1] for d in v28]
                                v12 = (expr.func(*(f[0] for f in v28)), *v29)
                            else:
                                if not isinstance(expr, Dimension):
                                    v12 = expr, Dimension(1)
                                else:
                                    v12 = S.One, expr
        return v12

    def get_units_non_prefixed(self) -> tSet[Quantity]:
        """
        Return the units of the system that do not have a prefix.
        """
        return set(filter(lambda u: not u.is_prefixed and not u.is_physical_constant, self._units))
