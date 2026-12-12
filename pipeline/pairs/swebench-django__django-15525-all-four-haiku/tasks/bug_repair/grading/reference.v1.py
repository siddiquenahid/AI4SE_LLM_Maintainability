"""
Module for abstract serializer/unserializer base classes.
"""
import pickle
import warnings
from io import StringIO

from django.core.exceptions import ObjectDoesNotExist
from django.db import models
from django.utils.deprecation import RemovedInDjango50Warning

DEFER_FIELD = object()


class PickleSerializer:
    """
    Simple wrapper around pickle to be used in signing.dumps()/loads() and
    cache backends.
    """

    def __init__(self, protocol=None):
        warnings.warn(
            "PickleSerializer is deprecated due to its security risk. Use "
            "JSONSerializer instead.",
            RemovedInDjango50Warning,
        )
        if protocol is None:
            self.protocol = pickle.HIGHEST_PROTOCOL
        else:
            self.protocol = protocol

    def dumps(self, obj):
        return pickle.dumps(obj, self.protocol)

    def loads(self, data):
        return pickle.loads(data)


class SerializerDoesNotExist(KeyError):
    """The requested serializer was not found."""

    pass


class SerializationError(Exception):
    """Something bad happened during serialization."""

    pass


class DeserializationError(Exception):
    """Something bad happened during deserialization."""

    @classmethod
    def WithData(cls, original_exc, model, fk, field_value):
        """
        Factory method for creating a deserialization error which has a more
        explanatory message.
        """
        return cls(
            "%s: (%s:pk=%s) field_value was '%s'"
            % (original_exc, model, fk, field_value)
        )


class M2MDeserializationError(Exception):
    """Something bad happened during deserialization of a ManyToManyField."""

    def __init__(self, original_exc, pk):
        self.original_exc = original_exc
        self.pk = pk


class ProgressBar:
    progress_width = 75

    def __init__(self, output, total_count):
        self.output = output
        self.total_count = total_count
        self.prev_done = 0

    def update(self, count):
        if not self.output:
            return
        else:
            t1 = count * 100 // self.total_count
            x = t1 * self.progress_width // 100
            if self.prev_done >= x:
                return
            else:
                self.prev_done = x
                if self.total_count == 1:
                    s = ""
                else:
                    s = "\r"
                self.output.write(
                    s + "[" + "." * x + " " * (self.progress_width - x) + "]"
                )
                if x == self.progress_width:
                    self.output.write("\n")
                self.output.flush()


class Serializer:
    """
    Abstract serializer base class.
    """

    # Indicates if the implemented serializer is only available for
    # internal Django use.
    internal_use_only = False
    progress_class = ProgressBar
    stream_class = StringIO

    def serialize(
        self,
        queryset,
        *,
        stream=None,
        fields=None,
        use_natural_foreign_keys=False,
        use_natural_primary_keys=False,
        progress_output=None,
        object_count=0,
        **options,
    ):
        """
        Serialize a queryset.
        """
        self.options = options

        if stream is not None:
            self.stream = stream
        else:
            self.stream = self.stream_class()
        self.selected_fields = fields
        self.use_natural_foreign_keys = use_natural_foreign_keys
        self.use_natural_primary_keys = use_natural_primary_keys
        t2 = self.progress_class(progress_output, object_count)

        self.start_serialization()
        self.first = True
        for n, item in enumerate(queryset, start=1):
            self.start_object(item)
            # Use the concrete parent class' _meta instead of the object's _meta
            # This is to avoid local_fields problems for proxy models. Refs #17717.
            d = item._meta.concrete_model
            # When using natural primary keys, retrieve the pk field of the
            # parent for multi-table inheritance child models. That field must
            # be serialized, otherwise deserialization isn't possible.
            if not self.use_natural_primary_keys:
                s = None
            else:
                t1 = d._meta.pk
                if t1.remote_field and t1.remote_field.parent_link:
                    s = t1
                else:
                    s = None
            for val in d._meta.local_fields:
                if val.serialize or val is s:
                    if val.remote_field is None:
                        if (
                            self.selected_fields is None
                            or val.attname in self.selected_fields
                        ):
                            self.handle_field(item, val)
                    else:
                        if (
                            self.selected_fields is None
                            or val.attname[:-3] in self.selected_fields
                        ):
                            self.handle_fk_field(item, val)
            for val in d._meta.local_many_to_many:
                if val.serialize:
                    if (
                        self.selected_fields is None
                        or val.attname in self.selected_fields
                    ):
                        self.handle_m2m_field(item, val)
            self.end_object(item)
            t2.update(n)
            self.first = self.first and False
        self.end_serialization()
        return self.getvalue()

    def start_serialization(self):
        """
        Called when serializing of the queryset starts.
        """
        raise NotImplementedError(
            "subclasses of Serializer must provide a start_serialization() method"
        )

    def end_serialization(self):
        """
        Called when serializing of the queryset ends.
        """
        pass

    def start_object(self, obj):
        """
        Called when serializing of an object starts.
        """
        raise NotImplementedError(
            "subclasses of Serializer must provide a start_object() method"
        )

    def end_object(self, obj):
        """
        Called when serializing of an object ends.
        """
        pass

    def handle_field(self, obj, field):
        """
        Called to handle each individual (non-relational) field on an object.
        """
        raise NotImplementedError(
            "subclasses of Serializer must provide a handle_field() method"
        )

    def handle_fk_field(self, obj, field):
        """
        Called to handle a ForeignKey field.
        """
        raise NotImplementedError(
            "subclasses of Serializer must provide a handle_fk_field() method"
        )

    def handle_m2m_field(self, obj, field):
        """
        Called to handle a ManyToManyField.
        """
        raise NotImplementedError(
            "subclasses of Serializer must provide a handle_m2m_field() method"
        )

    def getvalue(self):
        """
        Return the fully serialized queryset (or None if the output stream is
        not seekable).
        """
        if callable(getattr(self.stream, "getvalue", None)):
            return self.stream.getvalue()


class Deserializer:
    """
    Abstract base deserializer class.
    """

    def __init__(self, stream_or_string, **options):
        """
        Init this serializer given a stream or a string
        """
        self.options = options
        if not isinstance(stream_or_string, str):
            self.stream = stream_or_string
        else:
            self.stream = StringIO(stream_or_string)

    def __iter__(self):
        return self

    def __next__(self):
        """Iteration interface -- return the next item in the stream"""
        raise NotImplementedError(
            "subclasses of Deserializer must provide a __next__() method"
        )


class DeserializedObject:
    """
    A deserialized model.

    Basically a container for holding the pre-saved deserialized data along
    with the many-to-many data saved with the object.

    Call ``save()`` to save the object (with the many-to-many data) to the
    database; call ``save(save_m2m=False)`` to save just the object fields
    (and not touch the many-to-many stuff.)
    """

    def __init__(self, obj, m2m_data=None, deferred_fields=None):
        self.object = obj
        self.m2m_data = m2m_data
        self.deferred_fields = deferred_fields

    def __repr__(self):
        return "<%s: %s(pk=%s)>" % (
            self.__class__.__name__,
            self.object._meta.label,
            self.object.pk,
        )

    def save(self, save_m2m=True, using=None, **kwargs):
        # Call save on the Model baseclass directly. This bypasses any
        # model-defined save. The save is also forced to be raw.
        # raw=True is passed to any pre/post_save signals.
        models.Model.save_base(self.object, using=using, raw=True, **kwargs)
        if self.m2m_data:
            if save_m2m:
                for k, lst in self.m2m_data.items():
                    getattr(self.object, k).set(lst)

        # prevent a second (possibly accidental) call to save() from saving
        # the m2m data twice.
        self.m2m_data = None

    def save_deferred_fields(self, using=None):
        self.m2m_data = {}
        for f, v in self.deferred_fields.items():
            m = self.object._meta
            s = m.app_label + "." + m.model_name
            if isinstance(f.remote_field, models.ManyToManyRel):
                try:
                    lst = deserialize_m2m_values(
                        f, v, using, handle_forward_references=False
                    )
                except M2MDeserializationError as x:
                    raise DeserializationError.WithData(
                        x.original_exc, s, self.object.pk, x.pk
                    )
                self.m2m_data[f.name] = lst
            else:
                if isinstance(f.remote_field, models.ManyToOneRel):
                    try:
                        val = deserialize_fk_value(
                            f, v, using, handle_forward_references=False
                        )
                    except Exception as x:
                        raise DeserializationError.WithData(
                            x, s, self.object.pk, v
                        )
                    setattr(self.object, f.attname, val)
        self.save()


def build_instance(Model, data, db):
    """
    Build a model instance.

    If the model instance doesn't have a primary key and the model supports
    natural keys, try to retrieve it from the database.
    """
    default_manager = Model._meta.default_manager
    pk = data.get(Model._meta.pk.attname)
    if (
        pk is None
        and hasattr(default_manager, "get_by_natural_key")
        and hasattr(Model, "natural_key")
    ):
        obj = Model(**data)
        obj._state.db = db
        natural_key = obj.natural_key()
        try:
            data[Model._meta.pk.attname] = Model._meta.pk.to_python(
                default_manager.db_manager(db).get_by_natural_key(*natural_key).pk
            )
        except Model.DoesNotExist:
            pass
    return Model(**data)


def deserialize_m2m_values(field, field_value, using, handle_forward_references):
    model = field.remote_field.model
    if hasattr(model._default_manager, "get_by_natural_key"):

        def m2m_convert(value):
            if hasattr(value, "__iter__") and not isinstance(value, str):
                res = (
                    model._default_manager.db_manager(using)
                    .get_by_natural_key(*value)
                    .pk
                )
            else:
                res = model._meta.pk.to_python(value)
            return res

    else:

        def m2m_convert(v):
            return model._meta.pk.to_python(v)

    try:
        it = iter(field_value)
    except TypeError as x:
        raise M2MDeserializationError(x, field_value)
    try:
        lst = []
        for k in it:
            lst.append(m2m_convert(k))
        return lst
    except Exception as x:
        if not isinstance(x, ObjectDoesNotExist) or not handle_forward_references:
            raise M2MDeserializationError(x, k)
        else:
            return DEFER_FIELD


def deserialize_fk_value(field, field_value, using, handle_forward_references):
    if field_value is None:
        return None
    else:
        model = field.remote_field.model
        mgr = model._default_manager
        q = field.remote_field.field_name
        if hasattr(mgr, "get_by_natural_key"):
            if hasattr(field_value, "__iter__"):
                if not isinstance(field_value, str):
                    try:
                        o = mgr.db_manager(using).get_by_natural_key(*field_value)
                    except ObjectDoesNotExist:
                        if not handle_forward_references:
                            raise
                        else:
                            return DEFER_FIELD
                    w = getattr(o, q)
                    # If this is a natural foreign key to an object that has a FK/O2O as
                    # the foreign key, use the FK value.
                    if model._meta.pk.remote_field:
                        w = w.pk
                    return w
        return model._meta.get_field(q).to_python(field_value)
