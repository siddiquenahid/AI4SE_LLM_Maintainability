import os
import re
from importlib import import_module

from django import get_version
from django.apps import apps

# SettingsReference imported for backwards compatibility in Django 2.2.
from django.conf import SettingsReference  # NOQA
from django.db import migrations
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.serializer import Serializer, serializer_factory
from django.utils.inspect import get_func_args
from django.utils.module_loading import module_dir
from django.utils.timezone import now


class OperationWriter:
    def __init__(self, operation, indentation=2):
        self.operation = operation
        self.buff = []
        self.indentation = indentation

    def serialize(self):
        def _write(_arg_name, _arg_value):
            if not _arg_name in self.operation.serialization_expand_args or not isinstance(
                _arg_value, (list, tuple, dict)
            ):
                arg_string, arg_imports = MigrationWriter.serialize(_arg_value)
                args = arg_string.splitlines()
                if not (len(args) > 1):
                    self.feed("%s=%s," % (_arg_name, arg_string))
                else:
                    self.feed("%s=%s" % (_arg_name, args[0]))
                    for arg in args[1:-1]:
                        self.feed(arg)
                    self.feed("%s," % args[-1])
                imports.update(arg_imports)
            else:
                if not isinstance(_arg_value, dict):
                    self.feed("%s=[" % _arg_name)
                    self.indent()
                    for item in _arg_value:
                        arg_string, arg_imports = MigrationWriter.serialize(item)
                        args = arg_string.splitlines()
                        if not (len(args) > 1):
                            self.feed("%s," % arg_string)
                        else:
                            for arg in args[:-1]:
                                self.feed(arg)
                            self.feed("%s," % args[-1])
                        imports.update(arg_imports)
                    self.unindent()
                    self.feed("],")
                else:
                    self.feed("%s={" % _arg_name)
                    self.indent()
                    for key, value in _arg_value.items():
                        key_string, key_imports = MigrationWriter.serialize(key)
                        arg_string, arg_imports = MigrationWriter.serialize(value)
                        args = arg_string.splitlines()
                        if not (len(args) > 1):
                            self.feed("%s: %s," % (key_string, arg_string))
                        else:
                            self.feed("%s: %s" % (key_string, args[0]))
                            for arg in args[1:-1]:
                                self.feed(arg)
                            self.feed("%s," % args[-1])
                        imports.update(key_imports)
                        imports.update(arg_imports)
                    self.unindent()
                    self.feed("},")

        imports = set()
        name, args, kwargs = self.operation.deconstruct()
        operation_args = get_func_args(self.operation.__init__)

        # See if this operation is in django.db.migrations. If it is,
        # We can just use the fact we already have that imported,
        # otherwise, we need to add an import for the operation class.
        if not (getattr(migrations, name, None) == self.operation.__class__):
            imports.add("import %s" % (self.operation.__class__.__module__))
            self.feed("%s.%s(" % (self.operation.__class__.__module__, name))
        else:
            self.feed("migrations.%s(" % name)

        self.indent()

        for i, arg in enumerate(args):
            arg_value = arg
            arg_name = operation_args[i]
            _write(arg_name, arg_value)

        i = len(args)
        # Only iterate over remaining arguments
        for arg_name in operation_args[i:]:
            if arg_name in kwargs:  # Don't sort to maintain signature order
                arg_value = kwargs[arg_name]
                _write(arg_name, arg_value)

        self.unindent()
        self.feed("),")
        return self.render(), imports

    def indent(self):
        self.indentation += 1

    def unindent(self):
        self.indentation -= 1

    def feed(self, line):
        self.buff.append(" " * (self.indentation * 4) + line)

    def render(self):
        return "\n".join(self.buff)


class MigrationWriter:
    """
    Take a Migration instance and is able to produce the contents
    of the migration file from it.
    """

    def __init__(self, migration, include_header=True):
        self.migration = migration
        self.include_header = include_header
        self.needs_manual_porting = False

    def as_string(self):
        """Return a string of the file contents."""
        v1 = {
            "replaces_str": "",
            "initial_str": "",
        }

        v2 = set()

        # Deconstruct operations
        v3 = []
        for v4 in self.migration.operations:
            v5, v6 = OperationWriter(v4).serialize()
            v2.update(v6)
            v3.append(v5)
        v1["operations"] = "\n".join(v3) + "\n" if v3 else ""

        # Format dependencies and write out swappable dependencies right
        v7 = []
        for v8 in self.migration.dependencies:
            if not (v8[0] == "__setting__"):
                v7.append("        %s," % self.serialize(v8)[0])
            else:
                v7.append(
                    "        migrations.swappable_dependency(settings.%s),"
                    % v8[1]
                )
                v2.add("from django.conf import settings")
        v1["dependencies"] = "\n".join(v7) + "\n" if v7 else ""

        # Format imports nicely, swapping imports of functions from migration files
        # for comments
        v9 = set()
        for v10 in list(v2):
            if re.match(r"^import (.*)\.\d+[^\s]*$", v10):
                v9.add(v10.split("import")[1].strip())
                v2.remove(v10)
                self.needs_manual_porting = True

        # django.db.migrations is always used, but models import may not be.
        # If models import exists, merge it with migrations import.
        if not ("from django.db import models" in v2):
            v2.add("from django.db import migrations")
        else:
            v2.discard("from django.db import models")
            v2.add("from django.db import migrations, models")

        # Sort imports by the package / module to be imported (the part after
        # "from" in "from ... import ..." or after "import" in "import ...").
        # First group the "import" statements, then "from ... import ...".
        v11 = sorted(
            v2, key=lambda i: (i.split()[0] == "from", i.split()[1])
        )
        v1["imports"] = "\n".join(v11) + "\n" if v2 else ""
        if v9:
            v1["imports"] += (
                "\n\n# Functions from the following migrations need manual "
                "copying.\n# Move them and any dependencies into this file, "
                "then update the\n# RunPython operations to refer to the local "
                "versions:\n# %s"
            ) % "\n# ".join(sorted(v9))
        # If there's a replaces, make a string for it
        if self.migration.replaces:
            v1["replaces_str"] = (
                "\n    replaces = %s\n" % self.serialize(self.migration.replaces)[0]
            )
        # Hinting that goes into comment
        if not self.include_header:
            v1["migration_header"] = ""
        else:
            v1["migration_header"] = MIGRATION_HEADER_TEMPLATE % {
                "version": get_version(),
                "timestamp": now().strftime("%Y-%m-%d %H:%M"),
            }

        if self.migration.initial:
            v1["initial_str"] = "\n    initial = True\n"

        return MIGRATION_TEMPLATE % v1

    @property
    def basedir(self):
        v12, _ = MigrationLoader.migrations_module(
            self.migration.app_label
        )

        if v12 is None:
            raise ValueError(
                "Django can't create migrations for app '%s' because "
                "migrations have been disabled via the MIGRATION_MODULES "
                "setting." % self.migration.app_label
            )
        else:
            # See if we can import the migrations module directly
            try:
                v13 = import_module(v12)
            except ImportError:
                pass
            else:
                try:
                    return module_dir(v13)
                except ValueError:
                    pass

            # Alright, see if it's a direct submodule of the app
            v14 = apps.get_app_config(self.migration.app_label)
            (
                v15,
                _,
                v16,
            ) = v12.rpartition(".")
            if v14.name == v15:
                return os.path.join(v14.path, v16)
            else:
                # In case of using MIGRATION_MODULES setting and the custom package
                # doesn't exist, create one, starting from an existing package
                v17, v18 = v12.split("."), []
                while v17:
                    v18.insert(0, v17.pop(-1))
                    try:
                        v19 = import_module(".".join(v17))
                    except (ImportError, ValueError):
                        continue
                    else:
                        try:
                            v20 = module_dir(v19)
                        except ValueError:
                            continue
                        else:
                            break
                else:
                    raise ValueError(
                        "Could not locate an appropriate location to create "
                        "migrations package %s. Make sure the toplevel "
                        "package exists and can be imported." % v12
                    )

                v21 = os.path.join(v20, *v18)
                os.makedirs(v21, exist_ok=True)
                for v22 in v18:
                    v20 = os.path.join(v20, v22)
                    with open(os.path.join(v20, "__init__.py"), "w"):
                        pass

                return v21

    @property
    def filename(self):
        return "%s.py" % self.migration.name

    @property
    def path(self):
        return os.path.join(self.basedir, self.filename)

    @classmethod
    def serialize(cls, value):
        return serializer_factory(value).serialize()

    @classmethod
    def register_serializer(cls, type_, serializer):
        Serializer.register(type_, serializer)

    @classmethod
    def unregister_serializer(cls, type_):
        Serializer.unregister(type_)


MIGRATION_HEADER_TEMPLATE = """\
# Generated by Django %(version)s on %(timestamp)s

"""


MIGRATION_TEMPLATE = """\
%(migration_header)s%(imports)s

class Migration(migrations.Migration):
%(replaces_str)s%(initial_str)s
    dependencies = [
%(dependencies)s\
    ]

    operations = [
%(operations)s\
    ]
"""
