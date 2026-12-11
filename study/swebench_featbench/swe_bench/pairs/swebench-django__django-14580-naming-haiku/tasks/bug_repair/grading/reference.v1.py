import builtins
import collections.abc
import datetime
import decimal
import enum
import functools
import math
import os
import pathlib
import re
import types
import uuid

from django.conf import SettingsReference
from django.db import models
from django.db.migrations.operations.base import Operation
from django.db.migrations.utils import COMPILED_REGEX_TYPE, RegexObject
from django.utils.functional import LazyObject, Promise
from django.utils.timezone import utc
from django.utils.version import get_docs_version


class BaseSerializer:
    def __init__(self, value):
        self.value = value

    def serialize(self):
        raise NotImplementedError('Subclasses of BaseSerializer must implement the serialize() method.')


class BaseSequenceSerializer(BaseSerializer):
    def _format(self):
        raise NotImplementedError('Subclasses of BaseSequenceSerializer must implement the _format() method.')

    def serialize(self):
        t1 = set()
        lst = []
        for x in self.value:
            s, t2 = serializer_factory(x).serialize()
            t1.update(t2)
            lst.append(s)
        val = self._format()
        return val % (", ".join(lst)), t1


class BaseSimpleSerializer(BaseSerializer):
    def serialize(self):
        return repr(self.value), set()


class ChoicesSerializer(BaseSerializer):
    def serialize(self):
        return serializer_factory(self.value.value).serialize()


class DateTimeSerializer(BaseSerializer):
    """For datetime.*, except datetime.datetime."""
    def serialize(self):
        return repr(self.value), {'import datetime'}


class DatetimeDatetimeSerializer(BaseSerializer):
    """For datetime.datetime."""
    def serialize(self):
        if self.value.tzinfo is not None and self.value.tzinfo != utc:
            self.value = self.value.astimezone(utc)
        t = ["import datetime"]
        if self.value.tzinfo is not None:
            t.append("from django.utils.timezone import utc")
        return repr(self.value).replace('<UTC>', 'utc'), set(t)


class DecimalSerializer(BaseSerializer):
    def serialize(self):
        return repr(self.value), {"from decimal import Decimal"}


class DeconstructableSerializer(BaseSerializer):
    @staticmethod
    def serialize_deconstructed(path, args, kwargs):
        name, t1 = DeconstructableSerializer._serialize_path(path)
        lst = []
        for x in args:
            s, t2 = serializer_factory(x).serialize()
            lst.append(s)
            t1.update(t2)
        for k, x in sorted(kwargs.items()):
            s, t2 = serializer_factory(x).serialize()
            t1.update(t2)
            lst.append("%s=%s" % (k, s))
        return "%s(%s)" % (name, ", ".join(lst)), t1

    @staticmethod
    def _serialize_path(path):
        m, name = path.rsplit(".", 1)
        if m == "django.db.models":
            t = {"from django.db import models"}
            name = "models.%s" % name
        else:
            t = {"import %s" % m}
            name = path
        return name, t

    def serialize(self):
        return self.serialize_deconstructed(*self.value.deconstruct())


class DictionarySerializer(BaseSerializer):
    def serialize(self):
        t1 = set()
        lst = []
        for x, y in sorted(self.value.items()):
            s1, t2 = serializer_factory(x).serialize()
            s2, t3 = serializer_factory(y).serialize()
            t1.update(t2)
            t1.update(t3)
            lst.append((s1, s2))
        return "{%s}" % (", ".join("%s: %s" % (x, y) for x, y in lst)), t1


class EnumSerializer(BaseSerializer):
    def serialize(self):
        c = self.value.__class__
        m = c.__module__
        return (
            '%s.%s[%r]' % (m, c.__qualname__, self.value.name),
            {'import %s' % m},
        )


class FloatSerializer(BaseSimpleSerializer):
    def serialize(self):
        if math.isnan(self.value) or math.isinf(self.value):
            return 'float("{}")'.format(self.value), set()
        return super().serialize()


class FrozensetSerializer(BaseSequenceSerializer):
    def _format(self):
        return "frozenset([%s])"


class FunctionTypeSerializer(BaseSerializer):
    def serialize(self):
        if getattr(self.value, "__self__", None) and isinstance(self.value.__self__, type):
            k = self.value.__self__
            m = k.__module__
            return "%s.%s.%s" % (m, k.__name__, self.value.__name__), {"import %s" % m}
        # Further error checking
        if self.value.__name__ == '<lambda>':
            raise ValueError("Cannot serialize function: lambda")
        if self.value.__module__ is None:
            raise ValueError("Cannot serialize function %r: No module" % self.value)

        mn = self.value.__module__

        if '<' not in self.value.__qualname__:  # Qualname can include <locals>
            return '%s.%s' % (mn, self.value.__qualname__), {'import %s' % self.value.__module__}

        raise ValueError(
            'Could not find function %s in %s.\n' % (self.value.__name__, mn)
        )


class FunctoolsPartialSerializer(BaseSerializer):
    def serialize(self):
        # Serialize functools.partial() arguments
        s1, t1 = serializer_factory(self.value.func).serialize()
        s2, t2 = serializer_factory(self.value.args).serialize()
        s3, t3 = serializer_factory(self.value.keywords).serialize()
        # Add any imports needed by arguments
        t4 = {'import functools', *t1, *t2, *t3}
        return (
            'functools.%s(%s, *%s, **%s)' % (
                self.value.__class__.__name__,
                s1,
                s2,
                s3,
            ),
            t4,
        )


class IterableSerializer(BaseSerializer):
    def serialize(self):
        t1 = set()
        lst = []
        for x in self.value:
            s, t2 = serializer_factory(x).serialize()
            t1.update(t2)
            lst.append(s)
        # When len(strings)==0, the empty iterable should be serialized as
        # "()", not "(,)" because (,) is invalid Python syntax.
        val = "(%s)" if len(lst) != 1 else "(%s,)"
        return val % (", ".join(lst)), t1


class ModelFieldSerializer(DeconstructableSerializer):
    def serialize(self):
        q, p, a, kw = self.value.deconstruct()
        return self.serialize_deconstructed(p, a, kw)


class ModelManagerSerializer(DeconstructableSerializer):
    def serialize(self):
        f, mp, qp, a, kw = self.value.deconstruct()
        if f:
            name, t = self._serialize_path(qp)
            return "%s.as_manager()" % name, t
        else:
            return self.serialize_deconstructed(mp, a, kw)


class OperationSerializer(BaseSerializer):
    def serialize(self):
        from django.db.migrations.writer import OperationWriter
        s, t = OperationWriter(self.value, indentation=0).serialize()
        # Nested operation, trailing comma is handled in upper OperationWriter._write()
        return s.rstrip(','), t


class PathLikeSerializer(BaseSerializer):
    def serialize(self):
        return repr(os.fspath(self.value)), {}


class PathSerializer(BaseSerializer):
    def serialize(self):
        # Convert concrete paths to pure paths to avoid issues with migrations
        # generated on one platform being used on a different platform.
        p = 'Pure' if isinstance(self.value, pathlib.Path) else ''
        return 'pathlib.%s%r' % (p, self.value), {'import pathlib'}


class RegexSerializer(BaseSerializer):
    def serialize(self):
        s1, t1 = serializer_factory(self.value.pattern).serialize()
        # Turn off default implicit flags (e.g. re.U) because regexes with the
        # same implicit and explicit flags aren't equal.
        f = self.value.flags ^ re.compile('').flags
        s2, t2 = serializer_factory(f).serialize()
        t3 = {'import re', *t1, *t2}
        a = [s1]
        if f:
            a.append(s2)
        return "re.compile(%s)" % ', '.join(a), t3


class SequenceSerializer(BaseSequenceSerializer):
    def _format(self):
        return "[%s]"


class SetSerializer(BaseSequenceSerializer):
    def _format(self):
        # Serialize as a set literal except when value is empty because {}
        # is an empty dict.
        return '{%s}' if self.value else 'set(%s)'


class SettingsReferenceSerializer(BaseSerializer):
    def serialize(self):
        return "settings.%s" % self.value.setting_name, {"from django.conf import settings"}


class TupleSerializer(BaseSequenceSerializer):
    def _format(self):
        # When len(value)==0, the empty tuple should be serialized as "()",
        # not "(,)" because (,) is invalid Python syntax.
        return "(%s)" if len(self.value) != 1 else "(%s,)"


class TypeSerializer(BaseSerializer):
    def serialize(self):
        special_cases = [
            (models.Model, "models.Model", ['from django.db import models']),
            (type(None), 'type(None)', []),
        ]
        for case, string, imports in special_cases:
            if case is self.value:
                return string, set(imports)
        if hasattr(self.value, "__module__"):
            module = self.value.__module__
            if module == builtins.__name__:
                return self.value.__name__, set()
            else:
                return "%s.%s" % (module, self.value.__qualname__), {"import %s" % module}


class UUIDSerializer(BaseSerializer):
    def serialize(self):
        return "uuid.%s" % repr(self.value), {"import uuid"}


class Serializer:
    _registry = {
        # Some of these are order-dependent.
        frozenset: FrozensetSerializer,
        list: SequenceSerializer,
        set: SetSerializer,
        tuple: TupleSerializer,
        dict: DictionarySerializer,
        models.Choices: ChoicesSerializer,
        enum.Enum: EnumSerializer,
        datetime.datetime: DatetimeDatetimeSerializer,
        (datetime.date, datetime.timedelta, datetime.time): DateTimeSerializer,
        SettingsReference: SettingsReferenceSerializer,
        float: FloatSerializer,
        (bool, int, type(None), bytes, str, range): BaseSimpleSerializer,
        decimal.Decimal: DecimalSerializer,
        (functools.partial, functools.partialmethod): FunctoolsPartialSerializer,
        (types.FunctionType, types.BuiltinFunctionType, types.MethodType): FunctionTypeSerializer,
        collections.abc.Iterable: IterableSerializer,
        (COMPILED_REGEX_TYPE, RegexObject): RegexSerializer,
        uuid.UUID: UUIDSerializer,
        pathlib.PurePath: PathSerializer,
        os.PathLike: PathLikeSerializer,
    }

    @classmethod
    def register(cls, type_, serializer):
        if not issubclass(serializer, BaseSerializer):
            raise ValueError("'%s' must inherit from 'BaseSerializer'." % serializer.__name__)
        cls._registry[type_] = serializer

    @classmethod
    def unregister(cls, type_):
        cls._registry.pop(type_)


def serializer_factory(value):
    if isinstance(value, Promise):
        value = str(value)
    elif isinstance(value, LazyObject):
        # The unwrapped value is returned as the first item of the arguments
        # tuple.
        value = value.__reduce__()[1][0]

    if isinstance(value, models.Field):
        return ModelFieldSerializer(value)
    if isinstance(value, models.manager.BaseManager):
        return ModelManagerSerializer(value)
    if isinstance(value, Operation):
        return OperationSerializer(value)
    if isinstance(value, type):
        return TypeSerializer(value)
    # Anything that knows how to deconstruct itself.
    if hasattr(value, 'deconstruct'):
        return DeconstructableSerializer(value)
    for t, c in Serializer._registry.items():
        if isinstance(value, t):
            return c(value)
    raise ValueError(
        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
        "topics/migrations/#migration-serializing" % (value, get_docs_version())
    )
