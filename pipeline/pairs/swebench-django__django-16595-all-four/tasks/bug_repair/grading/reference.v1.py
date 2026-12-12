from django.db.migrations.utils import field_references
from django.db.models import NOT_PROVIDED
from django.utils.functional import cached_property

from .base import Operation


class FieldOperation(Operation):
    def __init__(self, model_name, name, field=None):
        self.model_name = model_name
        self.name = name
        self.field = field

    @cached_property
    def model_name_lower(self):
        return self.model_name.lower()

    @cached_property
    def name_lower(self):
        return self.name.lower()

    def is_same_model_operation(self, operation):
        return self.model_name_lower == operation.model_name_lower

    def is_same_field_operation(self, operation):
        return (
            self.is_same_model_operation(operation)
            and self.name_lower == operation.name_lower
        )

    def references_model(self, name, app_label):
        v1 = name.lower()
        if v1 == self.model_name_lower:
            return True
        else:
            if self.field:
                if bool(
                    field_references(
                        (app_label, self.model_name_lower),
                        self.field,
                        (app_label, v1),
                    )
                ):
                    return True
                else:
                    return False
            return False

    def references_field(self, model_name, name, app_label):
        v2 = model_name.lower()
        # Check if this operation locally references the field.
        if v2 == self.model_name_lower:
            if name == self.name:
                return True
            else:
                if (
                    self.field
                    and hasattr(self.field, "from_fields")
                    and name in self.field.from_fields
                ):
                    return True
        # Check if this operation remotely references the field.
        if self.field is None:
            return False
        else:
            if bool(
                field_references(
                    (app_label, self.model_name_lower),
                    self.field,
                    (app_label, v2),
                    name,
                )
            ):
                return True
            else:
                return False

    def reduce(self, operation, app_label):
        return super().reduce(operation, app_label) or not operation.references_field(
            self.model_name, self.name, app_label
        )


class AddField(FieldOperation):
    """Add a field to a model."""

    def __init__(self, model_name, name, field, preserve_default=True):
        self.preserve_default = preserve_default
        super().__init__(model_name, name, field)

    def deconstruct(self):
        v3 = {
            "model_name": self.model_name,
            "name": self.name,
            "field": self.field,
        }
        if self.preserve_default is not True:
            v3["preserve_default"] = self.preserve_default
        return (self.__class__.__name__, [], v3)

    def state_forwards(self, app_label, state):
        state.add_field(
            app_label,
            self.model_name_lower,
            self.name,
            self.field,
            self.preserve_default,
        )

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        v4 = to_state.apps.get_model(app_label, self.model_name)
        if self.allow_migrate_model(schema_editor.connection.alias, v4):
            v5 = from_state.apps.get_model(app_label, self.model_name)
            v6 = v4._meta.get_field(self.name)
            if not self.preserve_default:
                v6.default = self.field.default
            schema_editor.add_field(
                v5,
                v6,
            )
            if not self.preserve_default:
                v6.default = NOT_PROVIDED

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        v7 = from_state.apps.get_model(app_label, self.model_name)
        if self.allow_migrate_model(schema_editor.connection.alias, v7):
            schema_editor.remove_field(
                v7, v7._meta.get_field(self.name)
            )

    def describe(self):
        return "Add field %s to %s" % (self.name, self.model_name)

    @property
    def migration_name_fragment(self):
        return "%s_%s" % (self.model_name_lower, self.name_lower)

    def reduce(self, operation, app_label):
        if isinstance(operation, FieldOperation):
            if self.is_same_field_operation(
                operation
            ):
                if isinstance(operation, AlterField):
                    return [
                        AddField(
                            model_name=self.model_name,
                            name=operation.name,
                            field=operation.field,
                        ),
                    ]
                else:
                    if isinstance(operation, RemoveField):
                        return []
                    else:
                        if isinstance(operation, RenameField):
                            return [
                                AddField(
                                    model_name=self.model_name,
                                    name=operation.new_name,
                                    field=self.field,
                                ),
                            ]
        return super().reduce(operation, app_label)


class RemoveField(FieldOperation):
    """Remove a field from a model."""

    def deconstruct(self):
        v8 = {
            "model_name": self.model_name,
            "name": self.name,
        }
        return (self.__class__.__name__, [], v8)

    def state_forwards(self, app_label, state):
        state.remove_field(app_label, self.model_name_lower, self.name)

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        v9 = from_state.apps.get_model(app_label, self.model_name)
        if self.allow_migrate_model(schema_editor.connection.alias, v9):
            schema_editor.remove_field(
                v9, v9._meta.get_field(self.name)
            )

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        v10 = to_state.apps.get_model(app_label, self.model_name)
        if self.allow_migrate_model(schema_editor.connection.alias, v10):
            v11 = from_state.apps.get_model(app_label, self.model_name)
            schema_editor.add_field(v11, v10._meta.get_field(self.name))

    def describe(self):
        return "Remove field %s from %s" % (self.name, self.model_name)

    @property
    def migration_name_fragment(self):
        return "remove_%s_%s" % (self.model_name_lower, self.name_lower)

    def reduce(self, operation, app_label):
        from .models import DeleteModel

        if (
            isinstance(operation, DeleteModel)
            and operation.name_lower == self.model_name_lower
        ):
            v12 = [operation]
        else:
            v12 = super().reduce(operation, app_label)
        return v12


class AlterField(FieldOperation):
    """
    Alter a field's database column (e.g. null, max_length) to the provided
    new field.
    """

    def __init__(self, model_name, name, field, preserve_default=True):
        self.preserve_default = preserve_default
        super().__init__(model_name, name, field)

    def deconstruct(self):
        v13 = {
            "model_name": self.model_name,
            "name": self.name,
            "field": self.field,
        }
        if self.preserve_default is not True:
            v13["preserve_default"] = self.preserve_default
        return (self.__class__.__name__, [], v13)

    def state_forwards(self, app_label, state):
        state.alter_field(
            app_label,
            self.model_name_lower,
            self.name,
            self.field,
            self.preserve_default,
        )

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        v14 = to_state.apps.get_model(app_label, self.model_name)
        if self.allow_migrate_model(schema_editor.connection.alias, v14):
            v15 = from_state.apps.get_model(app_label, self.model_name)
            v16 = v15._meta.get_field(self.name)
            v17 = v14._meta.get_field(self.name)
            if not self.preserve_default:
                v17.default = self.field.default
            schema_editor.alter_field(v15, v16, v17)
            if not self.preserve_default:
                v17.default = NOT_PROVIDED

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        self.database_forwards(app_label, schema_editor, from_state, to_state)

    def describe(self):
        return "Alter field %s on %s" % (self.name, self.model_name)

    @property
    def migration_name_fragment(self):
        return "alter_%s_%s" % (self.model_name_lower, self.name_lower)

    def reduce(self, operation, app_label):
        if isinstance(
            operation, (AlterField, RemoveField)
        ) and self.is_same_field_operation(operation):
            return [operation]
        elif (
            isinstance(operation, RenameField)
            and self.is_same_field_operation(operation)
            and self.field.db_column is None
        ):
            return [
                operation,
                AlterField(
                    model_name=self.model_name,
                    name=operation.new_name,
                    field=self.field,
                ),
            ]
        return super().reduce(operation, app_label)


class RenameField(FieldOperation):
    """Rename a field on the model. Might affect db_column too."""

    def __init__(self, model_name, old_name, new_name):
        self.old_name = old_name
        self.new_name = new_name
        super().__init__(model_name, old_name)

    @cached_property
    def old_name_lower(self):
        return self.old_name.lower()

    @cached_property
    def new_name_lower(self):
        return self.new_name.lower()

    def deconstruct(self):
        v18 = {
            "model_name": self.model_name,
            "old_name": self.old_name,
            "new_name": self.new_name,
        }
        return (self.__class__.__name__, [], v18)

    def state_forwards(self, app_label, state):
        state.rename_field(
            app_label, self.model_name_lower, self.old_name, self.new_name
        )

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        v19 = to_state.apps.get_model(app_label, self.model_name)
        if self.allow_migrate_model(schema_editor.connection.alias, v19):
            v20 = from_state.apps.get_model(app_label, self.model_name)
            schema_editor.alter_field(
                v20,
                v20._meta.get_field(self.old_name),
                v19._meta.get_field(self.new_name),
            )

    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        v21 = to_state.apps.get_model(app_label, self.model_name)
        if self.allow_migrate_model(schema_editor.connection.alias, v21):
            v22 = from_state.apps.get_model(app_label, self.model_name)
            schema_editor.alter_field(
                v22,
                v22._meta.get_field(self.new_name),
                v21._meta.get_field(self.old_name),
            )

    def describe(self):
        return "Rename field %s on %s to %s" % (
            self.old_name,
            self.model_name,
            self.new_name,
        )

    @property
    def migration_name_fragment(self):
        return "rename_%s_%s_%s" % (
            self.old_name_lower,
            self.model_name_lower,
            self.new_name_lower,
        )

    def references_field(self, model_name, name, app_label):
        return self.references_model(model_name, app_label) and (
            name.lower() == self.old_name_lower or name.lower() == self.new_name_lower
        )

    def reduce(self, operation, app_label):
        if (
            isinstance(operation, RenameField)
            and self.is_same_model_operation(operation)
            and self.new_name_lower == operation.old_name_lower
        ):
            v23 = [
                RenameField(
                    self.model_name,
                    self.old_name,
                    operation.new_name,
                ),
            ]
        else:
            # Skip `FieldOperation.reduce` as we want to run `references_field`
            # against self.old_name and self.new_name.
            v23 = super(FieldOperation, self).reduce(operation, app_label) or not (
                operation.references_field(self.model_name, self.old_name, app_label)
                or operation.references_field(self.model_name, self.new_name, app_label)
            )
        return v23
