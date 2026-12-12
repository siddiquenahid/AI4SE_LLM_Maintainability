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
        deps = set()
        parts = []
        for elem in self.value:
            obj = elem
            if isinstance(obj, Promise):
                obj = str(obj)
            else:
                if isinstance(obj, LazyObject):
                    # The unwrapped value is returned as the first item of the arguments
                    # tuple.
                    obj = obj.__reduce__()[1][0]
            if isinstance(obj, models.Field):
                ser = ModelFieldSerializer(obj)
            elif isinstance(obj, models.manager.BaseManager):
                ser = ModelManagerSerializer(obj)
            elif isinstance(obj, Operation):
                ser = OperationSerializer(obj)
            elif isinstance(obj, type):
                ser = TypeSerializer(obj)
            # Anything that knows how to deconstruct itself.
            elif hasattr(obj, "deconstruct"):
                ser = DeconstructableSerializer(obj)
            else:
                for t, c in Serializer._registry.items():
                    if isinstance(obj, t):
                        ser = c(obj)
                        break
                else:
                    raise ValueError(
                        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                        "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                    )
            txt, imp = ser.serialize()
            deps.update(imp)
            parts.append(txt)
        fmt = self._format()
        return fmt % (", ".join(parts)), deps


class BaseUnorderedSequenceSerializer(BaseSequenceSerializer):
    def __init__(self, value):
        super().__init__(sorted(value, key=repr))


class BaseSimpleSerializer(BaseSerializer):
    def serialize(self):
        return repr(self.value), set()


class ChoicesSerializer(BaseSerializer):
    def serialize(self):
        obj = self.value.value
        if isinstance(obj, Promise):
            obj = str(obj)
        else:
            if isinstance(obj, LazyObject):
                # The unwrapped value is returned as the first item of the arguments
                # tuple.
                obj = obj.__reduce__()[1][0]
        if isinstance(obj, models.Field):
            ser = ModelFieldSerializer(obj)
        elif isinstance(obj, models.manager.BaseManager):
            ser = ModelManagerSerializer(obj)
        elif isinstance(obj, Operation):
            ser = OperationSerializer(obj)
        elif isinstance(obj, type):
            ser = TypeSerializer(obj)
        # Anything that knows how to deconstruct itself.
        elif hasattr(obj, "deconstruct"):
            ser = DeconstructableSerializer(obj)
        else:
            for t, c in Serializer._registry.items():
                if isinstance(obj, t):
                    ser = c(obj)
                    break
            else:
                raise ValueError(
                    "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                    "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                    "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                )
        return ser.serialize()


class DateTimeSerializer(BaseSerializer):
    """For datetime.*, except datetime.datetime."""

    def serialize(self):
        return repr(self.value), {"import datetime"}


class DatetimeDatetimeSerializer(BaseSerializer):
    """For datetime.datetime."""

    def serialize(self):
        if self.value.tzinfo is not None and self.value.tzinfo != datetime.timezone.utc:
            self.value = self.value.astimezone(datetime.timezone.utc)
        imports = ["import datetime"]
        return repr(self.value), set(imports)


class DecimalSerializer(BaseSerializer):
    def serialize(self):
        return repr(self.value), {"from decimal import Decimal"}


class DeconstructableSerializer(BaseSerializer):
    @staticmethod
    def serialize_deconstructed(path, args, kwargs):
        nm, deps = DeconstructableSerializer._serialize_path(path)
        parts = []
        for a in args:
            obj = a
            if isinstance(obj, Promise):
                obj = str(obj)
            else:
                if isinstance(obj, LazyObject):
                    # The unwrapped value is returned as the first item of the arguments
                    # tuple.
                    obj = obj.__reduce__()[1][0]
            if isinstance(obj, models.Field):
                ser = ModelFieldSerializer(obj)
            elif isinstance(obj, models.manager.BaseManager):
                ser = ModelManagerSerializer(obj)
            elif isinstance(obj, Operation):
                ser = OperationSerializer(obj)
            elif isinstance(obj, type):
                ser = TypeSerializer(obj)
            # Anything that knows how to deconstruct itself.
            elif hasattr(obj, "deconstruct"):
                ser = DeconstructableSerializer(obj)
            else:
                for t, c in Serializer._registry.items():
                    if isinstance(obj, t):
                        ser = c(obj)
                        break
                else:
                    raise ValueError(
                        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                        "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                    )
            s, dep = ser.serialize()
            parts.append(s)
            deps.update(dep)
        for k, a in sorted(kwargs.items()):
            obj = a
            if isinstance(obj, Promise):
                obj = str(obj)
            else:
                if isinstance(obj, LazyObject):
                    # The unwrapped value is returned as the first item of the arguments
                    # tuple.
                    obj = obj.__reduce__()[1][0]
            if isinstance(obj, models.Field):
                ser = ModelFieldSerializer(obj)
            elif isinstance(obj, models.manager.BaseManager):
                ser = ModelManagerSerializer(obj)
            elif isinstance(obj, Operation):
                ser = OperationSerializer(obj)
            elif isinstance(obj, type):
                ser = TypeSerializer(obj)
            # Anything that knows how to deconstruct itself.
            elif hasattr(obj, "deconstruct"):
                ser = DeconstructableSerializer(obj)
            else:
                for t, c in Serializer._registry.items():
                    if isinstance(obj, t):
                        ser = c(obj)
                        break
                else:
                    raise ValueError(
                        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                        "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                    )
            s, dep = ser.serialize()
            deps.update(dep)
            parts.append("%s=%s" % (k, s))
        return "%s(%s)" % (nm, ", ".join(parts)), deps

    @staticmethod
    def _serialize_path(path):
        module, name = path.rsplit(".", 1)
        if module == "django.db.models":
            imports = {"from django.db import models"}
            name = "models.%s" % name
        else:
            imports = {"import %s" % module}
            name = path
        return name, imports

    def serialize(self):
        return self.serialize_deconstructed(*self.value.deconstruct())


class DictionarySerializer(BaseSerializer):
    def serialize(self):
        deps = set()
        parts = []
        for p, q in sorted(self.value.items()):
            obj = p
            if isinstance(obj, Promise):
                obj = str(obj)
            else:
                if isinstance(obj, LazyObject):
                    # The unwrapped value is returned as the first item of the arguments
                    # tuple.
                    obj = obj.__reduce__()[1][0]
            if isinstance(obj, models.Field):
                ser = ModelFieldSerializer(obj)
            elif isinstance(obj, models.manager.BaseManager):
                ser = ModelManagerSerializer(obj)
            elif isinstance(obj, Operation):
                ser = OperationSerializer(obj)
            elif isinstance(obj, type):
                ser = TypeSerializer(obj)
            # Anything that knows how to deconstruct itself.
            elif hasattr(obj, "deconstruct"):
                ser = DeconstructableSerializer(obj)
            else:
                for t, c in Serializer._registry.items():
                    if isinstance(obj, t):
                        ser = c(obj)
                        break
                else:
                    raise ValueError(
                        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                        "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                    )
            ks, ki = ser.serialize()
            obj = q
            if isinstance(obj, Promise):
                obj = str(obj)
            else:
                if isinstance(obj, LazyObject):
                    # The unwrapped value is returned as the first item of the arguments
                    # tuple.
                    obj = obj.__reduce__()[1][0]
            if isinstance(obj, models.Field):
                ser = ModelFieldSerializer(obj)
            elif isinstance(obj, models.manager.BaseManager):
                ser = ModelManagerSerializer(obj)
            elif isinstance(obj, Operation):
                ser = OperationSerializer(obj)
            elif isinstance(obj, type):
                ser = TypeSerializer(obj)
            # Anything that knows how to deconstruct itself.
            elif hasattr(obj, "deconstruct"):
                ser = DeconstructableSerializer(obj)
            else:
                for t, c in Serializer._registry.items():
                    if isinstance(obj, t):
                        ser = c(obj)
                        break
                else:
                    raise ValueError(
                        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                        "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                    )
            vs, vi = ser.serialize()
            deps.update(ki)
            deps.update(vi)
            parts.append((ks, vs))
        return "{%s}" % (", ".join("%s: %s" % (m, n) for m, n in parts)), deps


class EnumSerializer(BaseSerializer):
    def serialize(self):
        enum_class = self.value.__class__
        module = enum_class.__module__
        if issubclass(enum_class, enum.Flag):
            if PY311:
                members = list(self.value)
            else:
                members, _ = enum._decompose(enum_class, self.value)
                members = reversed(members)
        else:
            members = (self.value,)
        return (
            " | ".join(
                [
                    f"{module}.{enum_class.__qualname__}[{item.name!r}]"
                    for item in members
                ]
            ),
            {"import %s" % module},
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
        obj = self.value.func
        if isinstance(obj, Promise):
            obj = str(obj)
        else:
            if isinstance(obj, LazyObject):
                # The unwrapped value is returned as the first item of the arguments
                # tuple.
                obj = obj.__reduce__()[1][0]
        if isinstance(obj, models.Field):
            ser = ModelFieldSerializer(obj)
        elif isinstance(obj, models.manager.BaseManager):
            ser = ModelManagerSerializer(obj)
        elif isinstance(obj, Operation):
            ser = OperationSerializer(obj)
        elif isinstance(obj, type):
            ser = TypeSerializer(obj)
        # Anything that knows how to deconstruct itself.
        elif hasattr(obj, "deconstruct"):
            ser = DeconstructableSerializer(obj)
        else:
            for t, c in Serializer._registry.items():
                if isinstance(obj, t):
                    ser = c(obj)
                    break
            else:
                raise ValueError(
                    "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                    "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                    "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                )
        fs, fd = ser.serialize()
        obj = self.value.args
        if isinstance(obj, Promise):
            obj = str(obj)
        else:
            if isinstance(obj, LazyObject):
                # The unwrapped value is returned as the first item of the arguments
                # tuple.
                obj = obj.__reduce__()[1][0]
        if isinstance(obj, models.Field):
            ser = ModelFieldSerializer(obj)
        elif isinstance(obj, models.manager.BaseManager):
            ser = ModelManagerSerializer(obj)
        elif isinstance(obj, Operation):
            ser = OperationSerializer(obj)
        elif isinstance(obj, type):
            ser = TypeSerializer(obj)
        # Anything that knows how to deconstruct itself.
        elif hasattr(obj, "deconstruct"):
            ser = DeconstructableSerializer(obj)
        else:
            for t, c in Serializer._registry.items():
                if isinstance(obj, t):
                    ser = c(obj)
                    break
            else:
                raise ValueError(
                    "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                    "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                    "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                )
        ag, ad = ser.serialize()
        obj = self.value.keywords
        if isinstance(obj, Promise):
            obj = str(obj)
        else:
            if isinstance(obj, LazyObject):
                # The unwrapped value is returned as the first item of the arguments
                # tuple.
                obj = obj.__reduce__()[1][0]
        if isinstance(obj, models.Field):
            ser = ModelFieldSerializer(obj)
        elif isinstance(obj, models.manager.BaseManager):
            ser = ModelManagerSerializer(obj)
        elif isinstance(obj, Operation):
            ser = OperationSerializer(obj)
        elif isinstance(obj, type):
            ser = TypeSerializer(obj)
        # Anything that knows how to deconstruct itself.
        elif hasattr(obj, "deconstruct"):
            ser = DeconstructableSerializer(obj)
        else:
            for t, c in Serializer._registry.items():
                if isinstance(obj, t):
                    ser = c(obj)
                    break
            else:
                raise ValueError(
                    "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                    "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                    "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                )
        kg, kd = ser.serialize()
        # Add any imports needed by arguments
        deps = {"import functools", *fd, *ad, *kd}
        return (
            "functools.%s(%s, *%s, **%s)"
            % (
                self.value.__class__.__name__,
                fs,
                ag,
                kg,
            ),
            deps,
        )


class IterableSerializer(BaseSerializer):
    def serialize(self):
        deps = set()
        parts = []
        for elem in self.value:
            obj = elem
            if isinstance(obj, Promise):
                obj = str(obj)
            else:
                if isinstance(obj, LazyObject):
                    # The unwrapped value is returned as the first item of the arguments
                    # tuple.
                    obj = obj.__reduce__()[1][0]
            if isinstance(obj, models.Field):
                ser = ModelFieldSerializer(obj)
            elif isinstance(obj, models.manager.BaseManager):
                ser = ModelManagerSerializer(obj)
            elif isinstance(obj, Operation):
                ser = OperationSerializer(obj)
            elif isinstance(obj, type):
                ser = TypeSerializer(obj)
            # Anything that knows how to deconstruct itself.
            elif hasattr(obj, "deconstruct"):
                ser = DeconstructableSerializer(obj)
            else:
                for t, c in Serializer._registry.items():
                    if isinstance(obj, t):
                        ser = c(obj)
                        break
                else:
                    raise ValueError(
                        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                        "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                    )
            txt, imp = ser.serialize()
            deps.update(imp)
            parts.append(txt)
        # When len(strings)==0, the empty iterable should be serialized as
        # "()", not "(,)" because (,) is invalid Python syntax.
        fmt = "(%s)" if len(parts) != 1 else "(%s,)"
        return fmt % (", ".join(parts)), deps


class ModelFieldSerializer(DeconstructableSerializer):
    def serialize(self):
        attr_name, path, args, kwargs = self.value.deconstruct()
        return self.serialize_deconstructed(path, args, kwargs)


class ModelManagerSerializer(DeconstructableSerializer):
    def serialize(self):
        as_manager, manager_path, qs_path, args, kwargs = self.value.deconstruct()
        if as_manager:
            name, imports = self._serialize_path(qs_path)
            return "%s.as_manager()" % name, imports
        else:
            return self.serialize_deconstructed(manager_path, args, kwargs)


class OperationSerializer(BaseSerializer):
    def serialize(self):
        from django.db.migrations.writer import OperationWriter

        string, imports = OperationWriter(self.value, indentation=0).serialize()
        # Nested operation, trailing comma is handled in upper OperationWriter._write()
        return string.rstrip(","), imports


class PathLikeSerializer(BaseSerializer):
    def serialize(self):
        return repr(os.fspath(self.value)), {}


class PathSerializer(BaseSerializer):
    def serialize(self):
        # Convert concrete paths to pure paths to avoid issues with migrations
        # generated on one platform being used on a different platform.
        prefix = "Pure" if isinstance(self.value, pathlib.Path) else ""
        return "pathlib.%s%r" % (prefix, self.value), {"import pathlib"}


class RegexSerializer(BaseSerializer):
    def serialize(self):
        obj = self.value.pattern
        if isinstance(obj, Promise):
            obj = str(obj)
        else:
            if isinstance(obj, LazyObject):
                # The unwrapped value is returned as the first item of the arguments
                # tuple.
                obj = obj.__reduce__()[1][0]
        if isinstance(obj, models.Field):
            ser = ModelFieldSerializer(obj)
        elif isinstance(obj, models.manager.BaseManager):
            ser = ModelManagerSerializer(obj)
        elif isinstance(obj, Operation):
            ser = OperationSerializer(obj)
        elif isinstance(obj, type):
            ser = TypeSerializer(obj)
        # Anything that knows how to deconstruct itself.
        elif hasattr(obj, "deconstruct"):
            ser = DeconstructableSerializer(obj)
        else:
            for t, c in Serializer._registry.items():
                if isinstance(obj, t):
                    ser = c(obj)
                    break
            else:
                raise ValueError(
                    "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                    "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                    "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                )
        rp, rd = ser.serialize()
        # Turn off default implicit flags (e.g. re.U) because regexes with the
        # same implicit and explicit flags aren't equal.
        fl = self.value.flags ^ re.compile("").flags
        obj = fl
        if isinstance(obj, Promise):
            obj = str(obj)
        else:
            if isinstance(obj, LazyObject):
                # The unwrapped value is returned as the first item of the arguments
                # tuple.
                obj = obj.__reduce__()[1][0]
        if isinstance(obj, models.Field):
            ser = ModelFieldSerializer(obj)
        elif isinstance(obj, models.manager.BaseManager):
            ser = ModelManagerSerializer(obj)
        elif isinstance(obj, Operation):
            ser = OperationSerializer(obj)
        elif isinstance(obj, type):
            ser = TypeSerializer(obj)
        # Anything that knows how to deconstruct itself.
        elif hasattr(obj, "deconstruct"):
            ser = DeconstructableSerializer(obj)
        else:
            for t, c in Serializer._registry.items():
                if isinstance(obj, t):
                    ser = c(obj)
                    break
            else:
                raise ValueError(
                    "Cannot serialize: %r\nThere are some values Django cannot serialize into "
                    "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
                    "topics/migrations/#migration-serializing" % (obj, get_docs_version())
                )
        rf, fd = ser.serialize()
        deps = {"import re", *rd, *fd}
        parts = [rp]
        if fl:
            parts.append(rf)
        return "re.compile(%s)" % ", ".join(parts), deps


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
        special_cases = [
            (models.Model, "models.Model", ["from django.db import models"]),
            (types.NoneType, "types.NoneType", ["import types"]),
        ]
        for case, string, imports in special_cases:
            if case is self.value:
                return string, set(imports)
        if hasattr(self.value, "__module__"):
            module = self.value.__module__
            if module == builtins.__name__:
                return self.value.__name__, set()
            else:
                return "%s.%s" % (module, self.value.__qualname__), {
                    "import %s" % module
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
    else:
        if isinstance(value, LazyObject):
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
    for k, v in Serializer._registry.items():
        if isinstance(value, k):
            return v(value)
    raise ValueError(
        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
        "topics/migrations/#migration-serializing" % (value, get_docs_version())
    )
