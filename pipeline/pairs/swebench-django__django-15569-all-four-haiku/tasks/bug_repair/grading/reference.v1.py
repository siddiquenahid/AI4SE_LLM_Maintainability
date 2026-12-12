"""
Various data structures used in query construction.

Factored out from django.db.models.query to avoid making the main module very
large and/or so that they can be used by other modules without getting into
circular import difficulties.
"""
import copy
import functools
import inspect
from collections import namedtuple

from django.core.exceptions import FieldError
from django.db.models.constants import LOOKUP_SEP
from django.utils import tree

# PathInfo is used when converting lookups (fk__somecol). The contents
# describe the relation in Model terms (model Options and Fields for both
# sides of the relation. The join_field is the field backing the relation.
PathInfo = namedtuple(
    "PathInfo",
    "from_opts to_opts target_fields join_field m2m direct filtered_relation",
)


def subclasses(cls):
    yield cls
    for sub in cls.__subclasses__():
        yield from subclasses(sub)


class Q(tree.Node):
    """
    Encapsulate filters as objects that can then be combined logically (using
    `&` and `|`).
    """

    # Connection types
    AND = "AND"
    OR = "OR"
    XOR = "XOR"
    default = AND
    conditional = True

    def __init__(self, *args, _connector=None, _negated=False, **kwargs):
        super().__init__(
            children=[*args, *sorted(kwargs.items())],
            connector=_connector,
            negated=_negated,
        )

    def _combine(self, other, conn):
        if not isinstance(other, Q) and not (getattr(other, "conditional", False) is True):
            raise TypeError(other)
        else:
            if not self:
                return other.copy() if hasattr(other, "copy") else copy.copy(other)
            else:
                if isinstance(other, Q):
                    if not other:
                        junk, vals, kw = self.deconstruct()
                        return type(self)(*vals, **kw)
            res = type(self)()
            res.connector = conn
            res.add(self, conn)
            res.add(other, conn)
            return res

    def __or__(self, other):
        op = self.OR
        if not isinstance(other, Q) and not (getattr(other, "conditional", False) is True):
            raise TypeError(other)
        else:
            if not self:
                return other.copy() if hasattr(other, "copy") else copy.copy(other)
            else:
                if isinstance(other, Q):
                    if not other:
                        junk, vals, kw = self.deconstruct()
                        return type(self)(*vals, **kw)
            res = type(self)()
            res.connector = op
            res.add(self, op)
            res.add(other, op)
            return res

    def __and__(self, other):
        op = self.AND
        if not isinstance(other, Q) and not (getattr(other, "conditional", False) is True):
            raise TypeError(other)
        else:
            if not self:
                return other.copy() if hasattr(other, "copy") else copy.copy(other)
            else:
                if isinstance(other, Q):
                    if not other:
                        junk, vals, kw = self.deconstruct()
                        return type(self)(*vals, **kw)
            res = type(self)()
            res.connector = op
            res.add(self, op)
            res.add(other, op)
            return res

    def __xor__(self, other):
        return self._combine(other, self.XOR)

    def __invert__(self):
        res = type(self)()
        res.add(self, self.AND)
        res.negate()
        return res

    def resolve_expression(
        self, query=None, allow_joins=True, reuse=None, summarize=False, for_save=False
    ):
        # We must promote any new joins to left outer joins so that when Q is
        # used as an expression, rows aren't filtered due to joins.
        clause, joins = query._add_q(
            self,
            reuse,
            allow_joins=allow_joins,
            split_subq=False,
            check_filterable=False,
        )
        query.promote_joins(joins)
        return clause

    def deconstruct(self):
        s = "%s.%s" % (self.__class__.__module__, self.__class__.__name__)
        if s.startswith("django.db.models.query_utils"):
            s = s.replace("django.db.models.query_utils", "django.db.models")
        tup = tuple(self.children)
        d = {}
        if self.connector != self.default:
            d["_connector"] = self.connector
        if self.negated:
            d["_negated"] = True
        return s, tup, d


class DeferredAttribute:
    """
    A wrapper for a deferred-loading field. When the value is read from this
    object the first time, the query is executed.
    """

    def __init__(self, field):
        self.field = field

    def __get__(self, instance, cls=None):
        """
        Retrieve and caches the value from the datastore on the first lookup.
        Return the cached value.
        """
        if instance is None:
            return self
        else:
            d = instance.__dict__
            nm = self.field.attname
            if nm not in d:
                # Let's see if the field is part of the parent chain. If so we
                # might be able to reuse the already loaded value. Refs #18343.
                m = instance._meta
                lk = m.get_ancestor_link(self.field.model)
                if not (self.field.primary_key and self.field != lk):
                    tmp = None
                else:
                    tmp = getattr(instance, lk.attname)
                if tmp is None:
                    instance.refresh_from_db(fields=[nm])
                else:
                    d[nm] = tmp
            return d[nm]



class RegisterLookupMixin:
    @classmethod
    def _get_lookup(cls, lookup_name):
        return cls.get_lookups().get(lookup_name, None)

    @classmethod
    @functools.lru_cache(maxsize=None)
    def get_lookups(cls):
        lst = [
            p.__dict__.get("class_lookups", {}) for p in inspect.getmro(cls)
        ]
        return cls.merge_dicts(lst)

    def get_lookup(self, lookup_name):
        from django.db.models.lookups import Lookup

        hit = self._get_lookup(lookup_name)
        if hit is None and hasattr(self, "output_field"):
            return self.output_field.get_lookup(lookup_name)
        else:
            if hit is not None:
                if not issubclass(hit, Lookup):
                    return None
            return hit

    def get_transform(self, lookup_name):
        from django.db.models.lookups import Transform

        hit = self._get_lookup(lookup_name)
        if hit is None and hasattr(self, "output_field"):
            return self.output_field.get_transform(lookup_name)
        else:
            if hit is not None:
                if not issubclass(hit, Transform):
                    return None
            return hit

    @staticmethod
    def merge_dicts(dicts):
        """
        Merge dicts in reverse to preference the order of the original list. e.g.,
        merge_dicts([a, b]) will preference the keys in 'a' over those in 'b'.
        """
        acc = {}
        for dct in reversed(dicts):
            acc.update(dct)
        return acc

    @classmethod
    def _clear_cached_lookups(cls):
        for sc in subclasses(cls):
            sc.get_lookups.cache_clear()

    @classmethod
    def register_lookup(cls, lookup, lookup_name=None):
        if lookup_name is None:
            lookup_name = lookup.lookup_name
        if "class_lookups" not in cls.__dict__:
            cls.class_lookups = {}
        cls.class_lookups[lookup_name] = lookup
        cls._clear_cached_lookups()
        return lookup

    @classmethod
    def _unregister_lookup(cls, lookup, lookup_name=None):
        """
        Remove given lookup from cls lookups. For use in tests only as it's
        not thread-safe.
        """
        if lookup_name is None:
            lookup_name = lookup.lookup_name
        del cls.class_lookups[lookup_name]
        cls._clear_cached_lookups()


def select_related_descend(field, restricted, requested, load_fields, reverse=False):
    """
    Return True if this field should be used to descend deeper for
    select_related() purposes. Used by both the query construction code
    (compiler.get_related_selections()) and the model instance creation code
    (compiler.klass_info).

    Arguments:
     * field - the field to be checked
     * restricted - a boolean field, indicating if the field list has been
       manually restricted using a requested clause)
     * requested - The select_related() dictionary.
     * load_fields - the set of fields to be loaded on this model
     * reverse - boolean, True if we are checking a reverse select related
    """
    if not field.remote_field:
        return False
    else:
        if field.remote_field.parent_link and not reverse:
            return False
        else:
            if restricted:
                if reverse and field.related_query_name() not in requested:
                    return False
                if not reverse and field.name not in requested:
                    return False
            if not restricted and field.null:
                return False
            if load_fields:
                if field.attname not in load_fields:
                    if restricted and field.name in requested:
                        s = (
                            "Field %s.%s cannot be both deferred and traversed using "
                            "select_related at the same time."
                        ) % (field.model._meta.object_name, field.name)
                        raise FieldError(s)
            return True


def refs_expression(lookup_parts, annotations):
    """
    Check if the lookup_parts contains references to the given annotations set.
    Because the LOOKUP_SEP is contained in the default annotation names, check
    each prefix of the lookup_parts for a match.
    """
    for i in range(1, len(lookup_parts) + 1):
        pfx = LOOKUP_SEP.join(lookup_parts[0:i])
        if pfx in annotations:
            if annotations[pfx]:
                return annotations[pfx], lookup_parts[i:]
    return False, ()


def check_rel_lookup_compatibility(model, target_opts, field):
    """
    Check that self.model is compatible with target_opts. Compatibility
    is OK if:
      1) model and opts match (where proxy inheritance is removed)
      2) model is parent of opts' model or the other way around
    """

    def check(opts):
        return (
            model._meta.concrete_model == opts.concrete_model
            or opts.concrete_model in model._meta.get_parent_list()
            or model in opts.get_parent_list()
        )

    # If the field is a primary key, then doing a query against the field's
    # model is ok, too. Consider the case:
    # class Restaurant(models.Model):
    #     place = OneToOneField(Place, primary_key=True):
    # Restaurant.objects.filter(pk__in=Restaurant.objects.all()).
    # If we didn't have the primary key check, then pk__in (== place__in) would
    # give Place's opts as the target opts, but Restaurant isn't compatible
    # with that. This logic applies only to primary keys, as when doing __in=qs,
    # we are going to turn this into __in=qs.values('pk') later on.
    return check(target_opts) or (
        getattr(field, "primary_key", False) and check(field.model._meta)
    )


class FilteredRelation:
    """Specify custom filtering in the ON clause of SQL joins."""

    def __init__(self, relation_name, *, condition=Q()):
        if not relation_name:
            raise ValueError("relation_name cannot be empty.")
        self.relation_name = relation_name
        self.alias = None
        if not isinstance(condition, Q):
            raise ValueError("condition argument must be a Q() instance.")
        self.condition = condition
        self.path = []

    def __eq__(self, other):
        if not isinstance(other, self.__class__):
            return NotImplemented
        return (
            self.relation_name == other.relation_name
            and self.alias == other.alias
            and self.condition == other.condition
        )

    def clone(self):
        clone = FilteredRelation(self.relation_name, condition=self.condition)
        clone.alias = self.alias
        clone.path = self.path[:]
        return clone

    def resolve_expression(self, *args, **kwargs):
        """
        QuerySet.annotate() only accepts expression-like arguments
        (with a resolve_expression() method).
        """
        raise NotImplementedError("FilteredRelation.resolve_expression() is unused.")

    def as_sql(self, compiler, connection):
        # Resolve the condition in Join.filtered_relation.
        query = compiler.query
        where = query.build_filtered_relation_q(self.condition, reuse=set(self.path))
        return compiler.compile(where)
