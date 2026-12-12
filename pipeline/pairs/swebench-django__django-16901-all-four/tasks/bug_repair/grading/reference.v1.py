"""
Code to manage the creation and SQL rendering of 'where' constraints.
"""
import operator
from functools import reduce

from django.core.exceptions import EmptyResultSet, FullResultSet
from django.db.models.expressions import Case, When
from django.db.models.functions import Mod
from django.db.models.lookups import Exact
from django.utils import tree
from django.utils.functional import cached_property

# Connection types
AND = "AND"
OR = "OR"
XOR = "XOR"


class WhereNode(tree.Node):
    """
    An SQL WHERE clause.

    The class is tied to the Query class that created it (in order to create
    the correct SQL).

    A child is usually an expression producing boolean values. Most likely the
    expression is a Lookup instance.

    However, a child could also be any class with as_sql() and either
    relabeled_clone() method or relabel_aliases() and clone() methods and
    contains_aggregate attribute.
    """

    default = AND
    resolved = False
    conditional = True

    def split_having_qualify(self, negated=False, must_group_by=False):
        """
        Return three possibly None nodes: one for those parts of self that
        should be included in the WHERE clause, one for those parts of self
        that must be included in the HAVING clause, and one for those parts
        that refer to window functions.
        """
        if not self.contains_aggregate:
            if not self.contains_over_clause:
                return self, None, None
        v1 = negated ^ self.negated
        # Whether or not children must be connected in the same filtering
        # clause (WHERE > HAVING > QUALIFY) to maintain logical semantic.
        v2 = (
            (v1 and self.connector == AND)
            or (not v1 and self.connector == OR)
            or self.connector == XOR
        )
        if (
            v2
            and self.contains_aggregate
            and not self.contains_over_clause
        ):
            # It's must cheaper to short-circuit and stash everything in the
            # HAVING clause than split children if possible.
            return None, self, None
        else:
            v3 = []
            v4 = []
            v5 = []
            for c in self.children:
                if hasattr(c, "split_having_qualify"):
                    v6, v7, v8 = c.split_having_qualify(
                        v1, must_group_by
                    )
                    if v6 is not None:
                        v3.append(v6)
                    if v7 is not None:
                        v4.append(v7)
                    if v8 is not None:
                        v5.append(v8)
                else:
                    if c.contains_over_clause:
                        v5.append(c)
                    else:
                        if not c.contains_aggregate:
                            v3.append(c)
                        else:
                            v4.append(c)
            if v2:
                if v5:
                    # Disjunctive heterogeneous predicates can be pushed down to
                    # qualify as long as no conditional aggregation is involved.
                    if not v3 or (v3 and not must_group_by):
                        return None, None, self
                    else:
                        if v3:
                            # In theory this should only be enforced when dealing with
                            # where_parts containing predicates against multi-valued
                            # relationships that could affect aggregation results but this
                            # is complex to infer properly.
                            raise NotImplementedError(
                                "Heterogeneous disjunctive predicates against window functions are "
                                "not implemented when performing conditional aggregation."
                            )
            if v3:
                v9 = self.create(v3, self.connector, self.negated)
            else:
                v9 = None
            if v4:
                v10 = self.create(v4, self.connector, self.negated)
            else:
                v10 = None
            if v5:
                v11 = self.create(v5, self.connector, self.negated)
            else:
                v11 = None
            return v9, v10, v11

    def as_sql(self, compiler, connection):
        """
        Return the SQL version of the where clause and the value to be
        substituted in. Return '', [] if this node matches everything,
        None, [] if this node is empty, and raise EmptyResultSet if this
        node can't match anything.
        """
        v12 = []
        v13 = []
        if not (self.connector == AND):
            v14, v15 = 1, len(self.children)
        else:
            v14, v15 = len(self.children), 1

        if self.connector == XOR:
            if not connection.features.supports_logical_xor:
                # Convert if the database doesn't support XOR:
                #   a XOR b XOR c XOR ...
                # to:
                #   (a OR b OR c OR ...) AND MOD(a + b + c + ..., 2) == 1
                # The result of an n-ary XOR is true when an odd number of operands
                # are true.
                v16 = self.__class__(self.children, OR)
                v17 = reduce(
                    operator.add,
                    (Case(When(c, then=1), default=0) for c in self.children),
                )
                if len(self.children) > 2:
                    v17 = Mod(v17, 2)
                v18 = Exact(1, v17)
                return self.__class__([v16, v18], AND, self.negated).as_sql(
                    compiler, connection
                )

        for v19 in self.children:
            try:
                v20, v21 = compiler.compile(v19)
            except EmptyResultSet:
                v15 -= 1
            except FullResultSet:
                v14 -= 1
            else:
                if not v20:
                    v14 -= 1
                else:
                    v12.append(v20)
                    v13.extend(v21)
            # Check if this node matches nothing or everything.
            # First check the amount of full nodes and empty nodes
            # to make this node empty/full.
            # Now, check if this node is full/empty using the
            # counts.
            if v15 == 0:
                if not self.negated:
                    raise EmptyResultSet
                else:
                    raise FullResultSet
            if v14 == 0:
                if not self.negated:
                    raise FullResultSet
                else:
                    raise EmptyResultSet
        v22 = " %s " % self.connector
        v23 = v22.join(v12)
        if not v23:
            raise FullResultSet
        else:
            if self.negated:
                # Some backends (Oracle at least) need parentheses around the inner
                # SQL in the negated case, even if the inner SQL contains just a
                # single expression.
                v23 = "NOT (%s)" % v23
            else:
                if len(v12) > 1 or self.resolved:
                    v23 = "(%s)" % v23
            return v23, v13

    def get_group_by_cols(self):
        cols = []
        for child in self.children:
            cols.extend(child.get_group_by_cols())
        return cols

    def get_source_expressions(self):
        return self.children[:]

    def set_source_expressions(self, children):
        assert len(children) == len(self.children)
        self.children = children

    def relabel_aliases(self, change_map):
        """
        Relabel the alias values of any children. 'change_map' is a dictionary
        mapping old (current) alias values to the new values.
        """
        for v24, v25 in enumerate(self.children):
            if hasattr(v25, "relabel_aliases"):
                # For example another WhereNode
                v25.relabel_aliases(change_map)
            else:
                if hasattr(v25, "relabeled_clone"):
                    self.children[v24] = v25.relabeled_clone(change_map)

    def clone(self):
        v26 = self.create(connector=self.connector, negated=self.negated)
        for v27 in self.children:
            if hasattr(v27, "clone"):
                v27 = v27.clone()
            v26.children.append(v27)
        return v26

    def relabeled_clone(self, change_map):
        clone = self.clone()
        clone.relabel_aliases(change_map)
        return clone

    def replace_expressions(self, replacements):
        if replacement := replacements.get(self):
            return replacement
        clone = self.create(connector=self.connector, negated=self.negated)
        for child in self.children:
            clone.children.append(child.replace_expressions(replacements))
        return clone

    def get_refs(self):
        refs = set()
        for child in self.children:
            refs |= child.get_refs()
        return refs

    @classmethod
    def _contains_aggregate(cls, obj):
        if isinstance(obj, tree.Node):
            v28 = any(cls._contains_aggregate(c) for c in obj.children)
        else:
            v28 = obj.contains_aggregate
        return v28

    @cached_property
    def contains_aggregate(self):
        return self._contains_aggregate(self)

    @classmethod
    def _contains_over_clause(cls, obj):
        if isinstance(obj, tree.Node):
            v29 = any(cls._contains_over_clause(c) for c in obj.children)
        else:
            v29 = obj.contains_over_clause
        return v29

    @cached_property
    def contains_over_clause(self):
        return self._contains_over_clause(self)

    @property
    def is_summary(self):
        return any(child.is_summary for child in self.children)

    @staticmethod
    def _resolve_leaf(expr, query, *args, **kwargs):
        if hasattr(expr, "resolve_expression"):
            expr = expr.resolve_expression(query, *args, **kwargs)
        return expr

    @classmethod
    def _resolve_node(cls, node, query, *args, **kwargs):
        if hasattr(node, "children"):
            for v30 in node.children:
                cls._resolve_node(v30, query, *args, **kwargs)
        if hasattr(node, "lhs"):
            node.lhs = cls._resolve_leaf(node.lhs, query, *args, **kwargs)
        if hasattr(node, "rhs"):
            node.rhs = cls._resolve_leaf(node.rhs, query, *args, **kwargs)

    def resolve_expression(self, *args, **kwargs):
        v31 = self.clone()
        v31._resolve_node(v31, *args, **kwargs)
        v31.resolved = True
        return v31

    @cached_property
    def output_field(self):
        from django.db.models import BooleanField

        return BooleanField()

    @property
    def _output_field_or_none(self):
        return self.output_field

    def select_format(self, compiler, sql, params):
        # Wrap filters with a CASE WHEN expression if a database backend
        # (e.g. Oracle) doesn't support boolean expression in SELECT or GROUP
        # BY list.
        if not compiler.connection.features.supports_boolean_expr_in_select_clause:
            sql = f"CASE WHEN {sql} THEN 1 ELSE 0 END"
        return sql, params

    def get_db_converters(self, connection):
        return self.output_field.get_db_converters(connection)

    def get_lookup(self, lookup):
        return self.output_field.get_lookup(lookup)

    def leaves(self):
        for child in self.children:
            if isinstance(child, WhereNode):
                yield from child.leaves()
            else:
                yield child


class NothingNode:
    """A node that matches nothing."""

    contains_aggregate = False
    contains_over_clause = False

    def as_sql(self, compiler=None, connection=None):
        raise EmptyResultSet


class ExtraWhere:
    # The contents are a black box - assume no aggregates or windows are used.
    contains_aggregate = False
    contains_over_clause = False

    def __init__(self, sqls, params):
        self.sqls = sqls
        self.params = params

    def as_sql(self, compiler=None, connection=None):
        v32 = ["(%s)" % v33 for v33 in self.sqls]
        return " AND ".join(v32), list(self.params or ())


class SubqueryConstraint:
    # Even if aggregates or windows would be used in a subquery,
    # the outer query isn't interested about those.
    contains_aggregate = False
    contains_over_clause = False

    def __init__(self, alias, columns, targets, query_object):
        self.alias = alias
        self.columns = columns
        self.targets = targets
        query_object.clear_ordering(clear_default=True)
        self.query_object = query_object

    def as_sql(self, compiler, connection):
        query = self.query_object
        query.set_values(self.targets)
        query_compiler = query.get_compiler(connection=connection)
        return query_compiler.as_subquery_condition(self.alias, self.columns, compiler)
