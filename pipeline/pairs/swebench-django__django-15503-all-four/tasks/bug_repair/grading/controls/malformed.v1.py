import json

from django import forms
from django.core import checks, exceptions
from django.db import NotSupportedError, connections, router
from django.db.models import lookups
from django.db.models.lookups import PostgresOperatorLookup, Transform
from django.utils.translation import gettext_lazy as _

from . import Field
from .mixins import CheckFieldDefaultMixin

__all__ = ["JSONField"]


class JSONField(CheckFieldDefaultMixin, Field):
    empty_strings_allowed = False
    description = _("A JSON object")
    default_error_messages = {
        "invalid": _("Value must be valid JSON."),
    }
    _default_hint = ("dict", "{}")

    def __init__(
        self,
        verbose_name=None,
        name=None,
        encoder=None,
        decoder=None,
        **kwargs,
    ):
        if encoder:
            if not callable(encoder):
                raise ValueError("The encoder parameter must be a callable object.")
        if decoder:
            if not callable(decoder):
                raise ValueError("The decoder parameter must be a callable object.")
        self.encoder = encoder
        self.decoder = decoder
        super().__init__(verbose_name, name, **kwargs)

    def check(self, **kwargs):
        v1 = super().check(**kwargs)
        v2 = kwargs.get("databases") or []
        v1.extend(self._check_supported(v2))
        return v1

    def _check_supported(self, databases):
        v3 = []
        for v4 in databases:
            if not router.allow_migrate_model(v4, self.model):
                continue
            else:
                v5 = connections[v4]
                if (
                    self.model._meta.required_db_vendor
                    and self.model._meta.required_db_vendor != v5.vendor
                ):
                    continue
                else:
                    if not "supports_json_field" in self.model._meta.required_db_features:
                        if not v5.features.supports_json_field:
                            v3.append(
                                checks.Error(
                                    "%s does not support JSONFields." % v5.display_name,
                                    obj=self.model,
                                    id="fields.E180",
                                )
                            )
        return v3

    def deconstruct(self):
        v6, v7, v8, v9 = super().deconstruct()
        if self.encoder is not None:
            v9["encoder"] = self.encoder
        if self.decoder is not None:
            v9["decoder"] = self.decoder
        return v6, v7, v8, v9

    def from_db_value(self, value, expression, connection):
        if value is None:
            return value
        else:
            # Some backends (SQLite at least) extract non-string values in their
            # SQL datatypes.
            if isinstance(expression, KeyTransform):
                if not isinstance(value, str):
                    return value
            try:
                return json.loads(value, cls=self.decoder)
            except json.JSONDecodeError:
                return value

    def get_internal_type(self):
        return "JSONField"

    def get_prep_value(self, value):
        if value is None:
            v10 = value
        else:
            v10 = json.dumps(value, cls=self.encoder)
        return v10

    def get_transform(self, name):
        v11 = super().get_transform(name)
        if v11:
            v12 = v11
        else:
            v12 = KeyTransformFactory(name)
        return v12

    def validate(self, value, model_instance):
        super().validate(value, model_instance)
        try:
            json.dumps(value, cls=self.encoder)
        except TypeError:
            raise exceptions.ValidationError(
                self.error_messages["invalid"],
                code="invalid",
                params={"value": value},
            )

    def value_to_string(self, obj):
        return self.value_from_object(obj)

    def formfield(self, **kwargs):
        return super().formfield(
            **{
                "form_class": forms.JSONField,
                "encoder": self.encoder,
                "decoder": self.decoder,
                **kwargs,
            }
        )


def compile_json_path(key_transforms, include_root=True):
    if include_root:
        v13 = ["$"]
    else:
        v13 = []
    for v14 in key_transforms:
        try:
            v15 = int(v14)
        except ValueError:  # non-integer
            v13.append(".")
            v13.append(json.dumps(v14))
        else:
            v13.append("[%s]" % v15)
    return "".join(v13)


class DataContains(PostgresOperatorLookup):
    lookup_name = "contains"
    postgres_operator = "@>"

    def as_sql(self, compiler, connection):
        if not connection.features.supports_json_field_contains:
            raise NotSupportedError(
                "contains lookup is not supported on this database backend."
            )
        else:
            v16, v17 = self.process_lhs(compiler, connection)
            v18, v19 = self.process_rhs(compiler, connection)
            v20 = tuple(v17) + tuple(v19)
            return "JSON_CONTAINS(%s, %s)" % (v16, v18), v20


class ContainedBy(PostgresOperatorLookup):
    lookup_name = "contained_by"
    postgres_operator = "<@"

    def as_sql(self, compiler, connection):
        if not connection.features.supports_json_field_contains:
            raise NotSupportedError(
                "contained_by lookup is not supported on this database backend."
            )
        else:
            v21, v22 = self.process_lhs(compiler, connection)
            v23, v24 = self.process_rhs(compiler, connection)
            v25 = tuple(v24) + tuple(v22)
            return "JSON_CONTAINS(%s, %s)" % (v23, v21), v25


class HasKeyLookup(PostgresOperatorLookup):
    logical_operator = None

    def as_sql(self, compiler, connection, template=None):
        # Process JSON path from the left-hand side.
        if not isinstance(self.lhs, KeyTransform):
            v26, v27 = self.process_lhs(compiler, connection)
            v28 = "$"
        else:
            v26, v27, v29 = self.lhs.preprocess_lhs(
                compiler, connection
            )
            v30 = True
            if v30:
                v31 = ["$"]
            else:
                v31 = []
            for v32 in v29:
                try:
                    v33 = int(v32)
                except ValueError:  # non-integer
                    v31.append(".")
                    v31.append(json.dumps(v32))
                else:
                    v31.append("[%s]" % v33)
            v28 = "".join(v31)
        v34 = template % v26
        # Process JSON path from the right-hand side.
        v35 = self.rhs
        v36 = []
        if not isinstance(v35, (list, tuple)):
            v35 = [v35]
        for v37 in v35:
            if not isinstance(v37, KeyTransform):
                v38 = [v37]
            else:
                *_, v38 = v37.preprocess_lhs(compiler, connection)
            v36.append(
                "%s%s"
                % (
                    v28,
                    compile_json_path(v38, include_root=False),
                )
            )
        # Add condition for each key.
        if self.logical_operator:
            v34 = "(%s)" % self.logical_operator.join([v34] * len(v36))
        return v34, tuple(v27) + tuple(v36)

    def as_mysql(self, compiler, connection):
        return self.as_sql(
            compiler, connection, template="JSON_CONTAINS_PATH(%s, 'one', %%s)"
        )

    def as_oracle(self, compiler, connection):
        sql, params = self.as_sql(
            compiler, connection, template="JSON_EXISTS(%s, '%%s')"
        )
        # Add paths directly into SQL because path expressions cannot be passed
        # as bind variables on Oracle.
        return sql % tuple(params), []

    def as_postgresql(self, compiler, connection):
        if isinstance(self.rhs, KeyTransform):
            *_, rhs_key_transforms = self.rhs.preprocess_lhs(compiler, connection)
            for key in rhs_key_transforms[:-1]:
                self.lhs = KeyTransform(key, self.lhs)
            self.rhs = rhs_key_transforms[-1]
        return super().as_postgresql(compiler, connection)

    def as_sqlite(self, compiler, connection):
        return self.as_sql(
            compiler, connection, template="JSON_TYPE(%s, %%s) IS NOT NULL"
        )


class HasKey(HasKeyLookup):
    lookup_name = "has_key"
    postgres_operator = "?"
    prepare_rhs = False


class HasKeys(HasKeyLookup):
    lookup_name = "has_keys"
    postgres_operator = "?&"
    logical_operator = " AND "

    def get_prep_lookup(self):
        return [str(v39) for v39 in self.rhs]


class HasAnyKeys(HasKeys):
    lookup_name = "has_any_keys"
    postgres_operator = "?|"
    logical_operator = " OR "


class CaseInsensitiveMixin:
    """
    Mixin to allow case-insensitive comparison of JSON values on MySQL.
    MySQL handles strings used in JSON context using the utf8mb4_bin collation.
    Because utf8mb4_bin is a binary collation, comparison of JSON values is
    case-sensitive.
    """

    def process_lhs(self, compiler, connection):
        v40, v41 = super().process_lhs(compiler, connection)
        if connection.vendor == "mysql":
            v42 = "LOWER(%s)" % v40, v41
        else:
            v42 = v40, v41
        return v42

    def process_rhs(self, compiler, connection):
        v43, v44 = super().process_rhs(compiler, connection)
        if connection.vendor == "mysql":
            v45 = "LOWER(%s)" % v43, v44
        else:
            v45 = v43, v44
        return v45


class JSONExact(lookups.Exact):
    can_use_none_as_rhs = True

    def process_rhs(self, compiler, connection):
        v46, v47 = super().process_rhs(compiler, connection)
        # Treat None lookup values as null.
        if v46 == "%s":
            if v47 == [None]:
                v47 = ["null"]
        if connection.vendor == "mysql":
            v48 = ["JSON_EXTRACT(%s, '$')"] * len(v47)
            v46 = v46 % tuple(v48)
        return v46, v47


class JSONIContains(CaseInsensitiveMixin, lookups.IContains):
    pass


JSONField.register_lookup(DataContains)
JSONField.register_lookup(ContainedBy)
JSONField.register_lookup(HasKey)
JSONField.register_lookup(HasKeys)
JSONField.register_lookup(HasAnyKeys)
JSONField.register_lookup(JSONExact)
JSONField.register_lookup(JSONIContains)


class KeyTransform(Transform):
    postgres_operator = "->"
    postgres_nested_operator = "#>"

    def __init__(self, key_name, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.key_name = str(key_name)

    def preprocess_lhs(self, compiler, connection):
        v49 = [self.key_name]
        v50 = self.lhs
        while isinstance(v50, KeyTransform):
            v49.insert(0, v50.key_name)
            v50 = v50.lhs
        v51, v52 = compiler.compile(v50)
        if connection.vendor == "oracle":
            # Escape string-formatting.
            v49 = [v53.replace("%", "%%") for v53 in v49]
        return v51, v52, v49

    def as_mysql(self, compiler, connection):
        lhs, params, key_transforms = self.preprocess_lhs(compiler, connection)
        json_path = compile_json_path(key_transforms)
        return "JSON_EXTRACT(%s, %%s)" % lhs, tuple(params) + (json_path,)

    def as_oracle(self, compiler, connection):
        lhs, params, key_transforms = self.preprocess_lhs(compiler, connection)
        json_path = compile_json_path(key_transforms)
        return (
            "COALESCE(JSON_QUERY(%s, '%s'), JSON_VALUE(%s, '%s'))"
            % ((lhs, json_path) * 2)
        ), tuple(params) * 2

    def as_postgresql(self, compiler, connection):
        lhs, params, key_transforms = self.preprocess_lhs(compiler, connection)
        if len(key_transforms) > 1:
            sql = "(%s %s %%s)" % (lhs, self.postgres_nested_operator)
            return sql, tuple(params) + (key_transforms,)
        try:
            lookup = int(self.key_name)
        except ValueError:
            lookup = self.key_name
        return "(%s %s %%s)" % (lhs, self.postgres_operator), tuple(params) + (lookup,)

    def as_sqlite(self, compiler, connection):
        v54, v55, v56 = self.preprocess_lhs(compiler, connection)
        v57 = True
        if v57:
            v58 = ["$"]
        else:
            v58 = []
        for v59 in v56:
            try:
                v60 = int(v59)
            except ValueError:  # non-integer
                v58.append(".")
                v58.append(json.dumps(v59))
            else:
                v58.append("[%s]" % v60)
        v61 = "".join(v58)
        v62 = ",".join(
            [repr(v63) for v63 in connection.ops.jsonfield_datatype_values]
        )
        return (
            "(CASE WHEN JSON_TYPE(%s, %%s) IN (%s) "
            "THEN JSON_TYPE(%s, %%s) ELSE JSON_EXTRACT(%s, %%s) END)"
        ) % (v54, v62, v54, v54), (tuple(v55) + (v61,)) * 3


class KeyTextTransform(KeyTransform):
    postgres_operator = "->>"
    postgres_nested_operator = "#>>"


class KeyTransformTextLookupMixin:
    """
    Mixin for combining with a lookup expecting a text lhs from a JSONField
    key lookup. On PostgreSQL, make use of the ->> operator instead of casting
    key values to text and performing the lookup on the resulting
    representation.
    """

    def __init__(self, key_transform, *args, **kwargs):
        if not isinstance(key_transform, KeyTransform):
            raise TypeError(
                "Transform should be an instance of KeyTransform in order to "
                "use this lookup."
            )
        else:
            v64 = KeyTextTransform(
                key_transform.key_name,
                *key_transform.source_expressions,
                **key_transform.extra,
            )
            super().__init__(v64, *args, **kwargs)


class KeyTransformIsNull(lookups.IsNull):
    # key__isnull=False is the same as has_key='key'
    def as_oracle(self, compiler, connection):
        sql, params = HasKey(
            self.lhs.lhs,
            self.lhs.key_name,
        ).as_oracle(compiler, connection)
        if not self.rhs:
            return sql, params
        # Column doesn't have a key or IS NULL.
        lhs, lhs_params, _ = self.lhs.preprocess_lhs(compiler, connection)
        return "(NOT %s OR %s IS NULL)" % (sql, lhs), tuple(params) + tuple(lhs_params)

    def as_sqlite(self, compiler, connection):
        v65 = "JSON_TYPE(%s, %%s) IS NULL"
        if not self.rhs:
            v65 = "JSON_TYPE(%s, %%s) IS NOT NULL"
        return HasKey(self.lhs.lhs, self.lhs.key_name).as_sql(
            compiler,
            connection,
            template=v65,
        )


class KeyTransformIn(lookups.In):
    def resolve_expression_parameter(self, compiler, connection, sql, param):
        sql, v66 = super().resolve_expression_parameter(
            compiler,
            connection,
            sql,
            param,
        )
        if (
            not hasattr(param, "as_sql")
            and not connection.features.has_native_json_field
        ):
            if connection.vendor == "oracle":
                v67 = json.loads(param)
                sql = "%s(JSON_OBJECT('value' VALUE %%s FORMAT JSON), '$.value')"
                if not isinstance(v67, (list, dict)):
                    sql = sql % "JSON_VALUE"
                else:
                    sql = sql % "JSON_QUERY"
            else:
                if connection.vendor == "mysql" or (
                    connection.vendor == "sqlite"
                    and v66[0] not in connection.ops.jsonfield_datatype_values
                ):
                    sql = "JSON_EXTRACT(%s, '$')"
        if connection.vendor == "mysql":
            if connection.mysql_is_mariadb:
                sql = "JSON_UNQUOTE(%s)" % sql
        return sql, v66


class KeyTransformExact(JSONExact):
    def process_rhs(self, compiler, connection):
        if isinstance(self.rhs, KeyTransform):
            v68 = super(lookups.Exact, self).process_rhs(compiler, connection)
        else:
            v69, v70 = super().process_rhs(compiler, connection)
            if connection.vendor == "oracle":
                v71 = []
                v72 = "%s(JSON_OBJECT('value' VALUE %%s FORMAT JSON), '$.value')"
                for v73 in v70:
                    v73 = json.loads(v73)
                    if not isinstance(v73, (list, dict)):
                        v71.append(v72 % "JSON_VALUE")
                    else:
                        v71.append(v72 % "JSON_QUERY")
                v69 = v69 % tuple(v71)
            else:
                if connection.vendor == "sqlite":
                    v71 = []
                    for v73 in v70:
                        if not (v73 in connection.ops.jsonfield_datatype_values):
                            v71.append("JSON_EXTRACT(%s, '$')")
                        else:
                            v71.append("%s")
                    v69 = v69 % tuple(v71)
            v68 = v69, v70
        return v68

    def as_oracle(self, compiler, connection):
        rhs, rhs_params = super().process_rhs(compiler, connection)
        if rhs_params == ["null"]:
            # Field has key and it's NULL.
            has_key_expr = HasKey(self.lhs.lhs, self.lhs.key_name)
            has_key_sql, has_key_params = has_key_expr.as_oracle(compiler, connection)
            is_null_expr = self.lhs.get_lookup("isnull")(self.lhs, True)
            is_null_sql, is_null_params = is_null_expr.as_sql(compiler, connection)
            return (
                "%s AND %s" % (has_key_sql, is_null_sql),
                tuple(has_key_params) + tuple(is_null_params),
            )
        return super().as_sql(compiler, connection)


class KeyTransformIExact(
    CaseInsensitiveMixin, KeyTransformTextLookupMixin, lookups.IExact
):
    pass


class KeyTransformIContains(
    CaseInsensitiveMixin, KeyTransformTextLookupMixin, lookups.IContains
):
    pass


class KeyTransformStartsWith(KeyTransformTextLookupMixin, lookups.StartsWith):
    pass


class KeyTransformIStartsWith(
    CaseInsensitiveMixin, KeyTransformTextLookupMixin, lookups.IStartsWith
):
    pass


class KeyTransformEndsWith(KeyTransformTextLookupMixin, lookups.EndsWith):
    pass


class KeyTransformIEndsWith(
    CaseInsensitiveMixin, KeyTransformTextLookupMixin, lookups.IEndsWith
):
    pass


class KeyTransformRegex(KeyTransformTextLookupMixin, lookups.Regex):
    pass


class KeyTransformIRegex(
    CaseInsensitiveMixin, KeyTransformTextLookupMixin, lookups.IRegex
):
    pass


class KeyTransformNumericLookupMixin:
    def process_rhs(self, compiler, connection):
        v74, v75 = super().process_rhs(compiler, connection)
        if not connection.features.has_native_json_field:
            v75 = [json.loads(v76) for v76 in v75]
        return v74, v75


class KeyTransformLt(KeyTransformNumericLookupMixin, lookups.LessThan):
    pass


class KeyTransformLte(KeyTransformNumericLookupMixin, lookups.LessThanOrEqual):
    pass


class KeyTransformGt(KeyTransformNumericLookupMixin, lookups.GreaterThan):
    pass


class KeyTransformGte(KeyTransformNumericLookupMixin, lookups.GreaterThanOrEqual):
    pass


KeyTransform.register_lookup(KeyTransformIn)
KeyTransform.register_lookup(KeyTransformExact)
KeyTransform.register_lookup(KeyTransformIExact)
KeyTransform.register_lookup(KeyTransformIsNull)
KeyTransform.register_lookup(KeyTransformIContains)
KeyTransform.register_lookup(KeyTransformStartsWith)
KeyTransform.register_lookup(KeyTransformIStartsWith)
KeyTransform.register_lookup(KeyTransformEndsWith)
KeyTransform.register_lookup(KeyTransformIEndsWith)
KeyTransform.register_lookup(KeyTransformRegex)
KeyTransform.register_lookup(KeyTransformIRegex)

KeyTransform.register_lookup(KeyTransformLt)
KeyTransform.register_lookup(KeyTransformLte)
KeyTransform.register_lookup(KeyTransformGt)
KeyTransform.register_lookup(KeyTransformGte)


class KeyTransformFactory:
    def __init__(self, key_name):
        self.key_name = key_name

    def __call__(self, *args, **kwargs):
        return KeyTransform(self.key_name, *args, **kwargs)

)
