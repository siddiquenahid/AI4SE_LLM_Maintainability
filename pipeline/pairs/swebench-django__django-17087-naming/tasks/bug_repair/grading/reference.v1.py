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
        v1 = set()
        v2 = []
        for v3 in self.value:
            v4, v5 = serializer_factory(v3).serialize()
            v1.update(v5)
            v2.append(v4)
        v6 = self._format()
        return v6 % (", ".join(v2)), v1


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
        v7 = ["import datetime"]
        return repr(self.value), set(v7)


class DecimalSerializer(BaseSerializer):
    def serialize(self):
        return repr(self.value), {"from decimal import Decimal"}


class DeconstructableSerializer(BaseSerializer):
    @staticmethod
    def serialize_deconstructed(path, args, kwargs):
        v8, v9 = DeconstructableSerializer._serialize_path(path)
        v10 = []
        for v11 in args:
            v12, v13 = serializer_factory(v11).serialize()
            v10.append(v12)
            v9.update(v13)
        for v14, v11 in sorted(kwargs.items()):
            v12, v13 = serializer_factory(v11).serialize()
            v9.update(v13)
            v10.append("%s=%s" % (v14, v12))
        return "%s(%s)" % (v8, ", ".join(v10)), v9

    @staticmethod
    def _serialize_path(path):
        v15, v16 = path.rsplit(".", 1)
        if v15 == "django.db.models":
            v17 = {"from django.db import models"}
            v16 = "models.%s" % v16
        else:
            v17 = {"import %s" % v15}
            v16 = path
        return v16, v17

    def serialize(self):
        return self.serialize_deconstructed(*self.value.deconstruct())


class DictionarySerializer(BaseSerializer):
    def serialize(self):
        v18 = set()
        v19 = []
        for k, v in sorted(self.value.items()):
            v20, v21 = serializer_factory(k).serialize()
            v22, v23 = serializer_factory(v).serialize()
            v18.update(v21)
            v18.update(v23)
            v19.append((v20, v22))
        return "{%s}" % (", ".join("%s: %s" % (k, v) for k, v in v19)), v18


class EnumSerializer(BaseSerializer):
    def serialize(self):
        v24 = self.value.__class__
        v25 = v24.__module__
        if issubclass(v24, enum.Flag):
            if PY311:
                v26 = list(self.value)
            else:
                v26, _ = enum._decompose(v24, self.value)
                v26 = reversed(v26)
        else:
            v26 = (self.value,)
        return (
            " | ".join(
                [
                    f"{v25}.{v24.__qualname__}[{v27.name!r}]"
                    for v27 in v26
                ]
            ),
            {"import %s" % v25},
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
        v28, v29 = serializer_factory(self.value.func).serialize()
        v30, v31 = serializer_factory(self.value.args).serialize()
        v32, v33 = serializer_factory(
            self.value.keywords
        ).serialize()
        # Add any imports needed by arguments
        v34 = {"import functools", *v29, *v31, *v33}
        return (
            "functools.%s(%s, *%s, **%s)"
            % (
                self.value.__class__.__name__,
                v28,
                v30,
                v32,
            ),
            v34,
        )


class IterableSerializer(BaseSerializer):
    def serialize(self):
        v35 = set()
        v36 = []
        for v37 in self.value:
            v38, v39 = serializer_factory(v37).serialize()
            v35.update(v39)
            v36.append(v38)
        # When len(strings)==0, the empty iterable should be serialized as
        # "()", not "(,)" because (,) is invalid Python syntax.
        v40 = "(%s)" if len(v36) != 1 else "(%s,)"
        return v40 % (", ".join(v36)), v35


class ModelFieldSerializer(DeconstructableSerializer):
    def serialize(self):
        v41, v42, v43, v44 = self.value.deconstruct()
        return self.serialize_deconstructed(v42, v43, v44)


class ModelManagerSerializer(DeconstructableSerializer):
    def serialize(self):
        v45, v46, v47, v48, v49 = self.value.deconstruct()
        if v45:
            v50, v51 = self._serialize_path(v47)
            return "%s.as_manager()" % v50, v51
        else:
            return self.serialize_deconstructed(v46, v48, v49)


class OperationSerializer(BaseSerializer):
    def serialize(self):
        from django.db.migrations.writer import OperationWriter

        v52, v53 = OperationWriter(self.value, indentation=0).serialize()
        # Nested operation, trailing comma is handled in upper OperationWriter._write()
        return v52.rstrip(","), v53


class PathLikeSerializer(BaseSerializer):
    def serialize(self):
        return repr(os.fspath(self.value)), {}


class PathSerializer(BaseSerializer):
    def serialize(self):
        # Convert concrete paths to pure paths to avoid issues with migrations
        # generated on one platform being used on a different platform.
        v54 = "Pure" if isinstance(self.value, pathlib.Path) else ""
        return "pathlib.%s%r" % (v54, self.value), {"import pathlib"}


class RegexSerializer(BaseSerializer):
    def serialize(self):
        v55, v56 = serializer_factory(
            self.value.pattern
        ).serialize()
        # Turn off default implicit flags (e.g. re.U) because regexes with the
        # same implicit and explicit flags aren't equal.
        v57 = self.value.flags ^ re.compile("").flags
        v58, v59 = serializer_factory(v57).serialize()
        v60 = {"import re", *v56, *v59}
        v61 = [v55]
        if v57:
            v61.append(v58)
        return "re.compile(%s)" % ", ".join(v61), v60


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
        v62 = [
            (models.Model, "models.Model", ["from django.db import models"]),
            (types.NoneType, "types.NoneType", ["import types"]),
        ]
        for v63, v64, v65 in v62:
            if v63 is self.value:
                return v64, set(v65)
        if hasattr(self.value, "__module__"):
            v66 = self.value.__module__
            if v66 == builtins.__name__:
                return self.value.__name__, set()
            else:
                return "%s.%s" % (v66, self.value.__qualname__), {
                    "import %s" % v66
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
    for v67, v68 in Serializer._registry.items():
        if isinstance(value, v67):
            return v68(value)
    raise ValueError(
        "Cannot serialize: %r\nThere are some values Django cannot serialize into "
        "migration files.\nFor more, see https://docs.djangoproject.com/en/%s/"
        "topics/migrations/#migration-serializing" % (value, get_docs_version())
    )
