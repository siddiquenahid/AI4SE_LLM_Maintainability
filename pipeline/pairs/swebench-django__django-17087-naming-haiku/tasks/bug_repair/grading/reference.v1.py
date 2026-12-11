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
from django.utils.version import PY311, get_docs_version


class BaseSerializer:
    def __init__(self, value):
        self.value = value

    def serialize(self):
        raise NotImplementedError(
            "Subclasses of BaseSerializer must implement the serialize() method."
        )


class BaseSequenceSerializer(BaseSerializer):
    def _format(self):
        raise NotImplementedError(
            "Subclasses of BaseSequenceSerializer must implement the _format() method."
        )

    def serialize(self):
        res = set()
        lst = []
        for x in self.value:
            s, d = serializer_factory(x).serialize()
            res.update(d)
            lst.append(s)
        tmp = self._format()
        return tmp % (", ".join(lst)), res


class BaseUnorderedSequenceSerializer(BaseSequenceSerializer):
    def __init__(self, value):
        super().__init__(sorted(value, key=repr))


class BaseSimpleSerializer(BaseSerializer):
    def serialize(self):
        return repr(self.value), set()


class ChoicesSerializer(BaseSerializer):
    def serialize(self):
        return serializer_factory(self.value.value).serialize()


class DateTimeSerializer(BaseSerializer):
    """For datetime.*, except datetime.datetime."""

    def serialize(self):
        return repr(self.value), {"import datetime"}


class DatetimeDatetimeSerializer(BaseSerializer):
    """For datetime.datetime."""

    def serialize(self):
        if self.value.tzinfo is not None and self.value.tzinfo != datetime.timezone.utc:
            self.value = self.value.astimezone(datetime.timezone.utc)
        d = ["import datetime"]
        return repr(self.value), set(d)


class DecimalSerializer(BaseSerializer):
    def serialize(self):
        return repr(self.value), {"from decimal import Decimal"}


class DeconstructableSerializer(BaseSerializer):
    @staticmethod
    def serialize_deconstructed(path, args, kwargs):
        n, d = DeconstructableSerializer._serialize_path(path)
        lst = []
        for x in args:
            s, t = serializer_factory(x).serialize()
            lst.append(s)
            d.update(t)
        for k, x in sorted(kwargs.items()):
            s, t = serializer_factory(x).serialize()
            d.update(t)
            lst.append("%s=%s" % (k, s))
        return "%s(%s)" % (n, ", ".join(lst)), d

    @staticmethod
    def _serialize_path(path):
        m, n = path.rsplit(".", 1)
        if m == "django.db.models":
            d = {"from django.db import models"}
            n = "models.%s" % n
        else:
            d = {"import %s" % m}
            n = path
        return n, d

    def serialize(self):
        return self.serialize_deconstructed(*self.value.deconstruct())


class DictionarySerializer(BaseSerializer):
    def serialize(self):
        d = set()
        lst = []
        for x, y in sorted(self.value.items()):
            s, t = serializer_factory(x).serialize()
            u, w = serializer_factory(y).serialize()
            d.update(t)
            d.update(w)
            lst.append((s, u))
        return "{%s}" % (", ".join("%s: %s" % (x, y) for x, y in lst)), d


class EnumSerializer(BaseSerializer):
    def serialize(self):
        c = self.value.__class__
        m = c.__module__
        if issubclass(c, enum.Flag):
            if PY311:
                lst = list(self.value)
            else:
                lst, t = enum._decompose(c, self.value)
                lst = reversed(lst)
        else:
            lst = (self.value,)
        return (
            " | ".join(
                [
                    f"{m}.{c.__qualname__}[{x.name!r}]"
                    for x in lst
                ]
            ),
            {"import %s" % m},
        )


class FloatSerializer(BaseSimpleSerializer):
    def serialize(self):
        if math.isnan(self.value) or math.isinf(self.value):
            return 'float("{}")'.format(self.value), set()
        return super().serialize()


class FrozensetSerializer(BaseUnorderedSequenceSerializer):
    def _format(self):
        return "frozenset([%s])"


class FunctionTypeSerializer(BaseSerializer):
    def serialize(self):
        if getattr(self.value, "__self__", None) and isinstance(
            self.value.__self__, type
        ):
            klass = self.value.__self__
            module = klass.__module__
            return "%s.%s.%s" % (module, klass.__qualname__, self.value.__name__), {
                "import %s" % module
            }
        # Further error checking
        if self.value.__name__ == "<lambda>":
            raise ValueError("Cannot serialize function: lambda")
        if self.value.__module__ is None:
            raise ValueError("Cannot serialize function %r: No module" % self.value)

        module_name = self.value.__module__

        if "<" not in self.value.__qualname__:  # Qualname can include <locals>
            return "%s.%s" % (module_name, self.value.__qualname__), {
                "import %s" % self.value.__module__
            }

        raise ValueError(
            "Could not find function %s in %s.\n" % (self.value.__name__, module_name)
        )


class FunctoolsPartialSerializer(BaseSerializer):
    def serialize(self):
        # Serialize functools.partial() arguments
        s, t = serializer_factory(self.value.func).serialize()
        u, w = serializer_factory(self.value.args).serialize()
        p, q = serializer_factory(
            self.value.keywords
        ).serialize()
        # Add any imports needed by arguments
        d = {"import functools", *t, *w, *q}
        return (
            "functools.%s(%s, *%s, **%s)"
            % (
                self.value.__class__.__name__,
                s,
                u,
                p,
            ),
            d,
        )


class IterableSerializer(BaseSerializer):
    def serialize(self):
        d = set()
        lst = []
        for x in self.value:
            s, t = serializer_factory(x).serialize()
            d.update(t)
            lst.append(s)
        # When len(strings)==0, the empty iterable should be serialized as
        # "()", not "(,)" because (,) is invalid Python syntax.
        tmp = "(%s)" if len(lst) != 1 else "(%s,)"
        return tmp % (", ".join(lst)), d


class ModelFieldSerializer(DeconstructableSerializer):
    def serialize(self):
        n, p, a, k = self.value.deconstruct()
        return self.serialize_deconstructed(p, a, k)


class ModelManagerSerializer(DeconstructableSerializer):
    def serialize(self):
        f, m, q, a, k = self.value.deconstruct()
        if f:
            n, d = self._serialize_path(q)
            return "%s.as_manager()" % n, d
        else:
            return self.serialize_deconstructed(m, a, k)


class OperationSerializer(BaseSerializer):
    def serialize(self):
        from django.db.migrations.writer import OperationWriter

        s, d = OperationWriter(self.value, indentation=0).serialize()
        # Nested operation, trailing comma is handled in upper OperationWriter._write()
        return s.rstrip(","), d


class PathLikeSerializer(BaseSerializer):
    def serialize(self):
        return repr(os.fspath(self.value)), {}


class PathSerializer(BaseSerializer):
    def serialize(self):
        # Convert concrete paths to pure paths to avoid issues with migrations
        # generated on one platform being used on a different platform.
        p = "Pure" if isinstance(self.value, pathlib.Path) else ""
        return "pathlib.%s%r" % (p, self.value), {"import pathlib"}


class RegexSerializer(BaseSerializer):
    def serialize(self):
        s, t = serializer_factory(
            self.value.pattern
        ).serialize()
        # Turn off default implicit flags (e.g. re.U) because regexes with the
        # same implicit and explicit flags aren't equal.
        f = self.value.flags ^ re.compile("").flags
        u, w = serializer_factory(f).serialize()
        d = {"import re", *t, *w}
        a = [s]
        if f:
            a.append(u)
        return "re.compile(%s)" % ", ".join(a), d


class SequenceSerializer(BaseSequenceSerializer):
    def _format(self):
        return "[%s]"


class SetSerializer(BaseUnorderedSequenceSerializer):
    def _format(self):
        # Serialize as a set literal except when value is empty because {}
        # is an empty dict.
        return "{%s}" if self.value else "set(%s)"


class SettingsReferenceSerializer(BaseSerializer):
    def serialize(self):
        return "settings.%s" % self.value.setting_name, {
            "from django.conf import settings"
        }


class TupleSerializer(BaseSequenceSerializer):
    def _format(self):
        # When len(value)==0, the empty tuple should be serialized as "()",
        # not "(,)" because (,) is invalid Python syntax.
        return "(%s)" if len(self.value) != 1 else "(%s,)"


class TypeSerializer(BaseSerializer):
    def serialize(self):
        a = [
            (models.Model, "models.Model", ["from django.db import models"]),
            (types.NoneType, "types.NoneType", ["import types"]),
        ]
        for c, s, d in a:
            if c is self.value:
                return s, set(d)
        if hasattr(self.value, "__module__"):
            m = self.value.__module__
            if m == builtins.__name__:
                return self.value.__name__, set()
            else:
                return "%s.%s" % (m, self.value.__qualname__), {
                    "import %s" % m
                }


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
        (bool, int, types.NoneType, bytes, str, range): BaseSimpleSerializer,
        decimal.Decimal: DecimalSerializer,
        (functools.partial, functools.partialmethod): FunctoolsPartialSerializer,
        (
            types.FunctionType,
            types.BuiltinFunctionType,
            types.MethodType,
        ): FunctionTypeSerializer,
        collections.abc.Iterable: IterableSerializer,
        (COMPILED_REGEX_TYPE, RegexObject): RegexSerializer,
        uuid.UUID: UUIDSerializer,
        pathlib.PurePath: PathSerializer,
        os.PathLike: PathLikeSerializer,
    }

    @classmethod
    def register(cls, type_, serializer):
        if not issubclass(serializer, BaseSerializer):
            raise ValueError(
                "'%s' must inherit from 'BaseSerializer'." % serializer.__name__
            )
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
    if hasattr(value, "deconstruct"):
        return DeconstructableSerializer(value)
    for t, c in Serializer._registry.items():
        if isinstance(value, t):
            return c(value)
    raise ValueError(
        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
        "topics/migrations/#migration-serializing" % (value, get_docs_version())
    )
