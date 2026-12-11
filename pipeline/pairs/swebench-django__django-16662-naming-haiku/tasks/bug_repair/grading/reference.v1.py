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
            if _arg_name in self.operation.serialization_expand_args and isinstance(
                _arg_value, (list, tuple, dict)
            ):
                if isinstance(_arg_value, dict):
                    self.feed("%s={" % _arg_name)
                    self.indent()
                    for k, w in _arg_value.items():
                        p, q = MigrationWriter.serialize(k)
                        r, m = MigrationWriter.serialize(w)
                        b = r.splitlines()
                        if len(b) > 1:
                            self.feed("%s: %s" % (p, b[0]))
                            for c in b[1:-1]:
                                self.feed(c)
                            self.feed("%s," % b[-1])
                        else:
                            self.feed("%s: %s," % (p, r))
                        out.update(q)
                        out.update(m)
                    self.unindent()
                    self.feed("},")
                else:
                    self.feed("%s=[" % _arg_name)
                    self.indent()
                    for z in _arg_value:
                        r, m = MigrationWriter.serialize(z)
                        b = r.splitlines()
                        if len(b) > 1:
                            for c in b[:-1]:
                                self.feed(c)
                            self.feed("%s," % b[-1])
                        else:
                            self.feed("%s," % r)
                        out.update(m)
                    self.unindent()
                    self.feed("],")
            else:
                r, m = MigrationWriter.serialize(_arg_value)
                b = r.splitlines()
                if len(b) > 1:
                    self.feed("%s=%s" % (_arg_name, b[0]))
                    for c in b[1:-1]:
                        self.feed(c)
                    self.feed("%s," % b[-1])
                else:
                    self.feed("%s=%s," % (_arg_name, r))
                out.update(m)

        out = set()
        n, a, d = self.operation.deconstruct()
        t1 = get_func_args(self.operation.__init__)

        # See if this operation is in django.db.migrations. If it is,
        # We can just use the fact we already have that imported,
        # otherwise, we need to add an import for the operation class.
        if getattr(migrations, n, None) == self.operation.__class__:
            self.feed("migrations.%s(" % n)
        else:
            out.add("import %s" % (self.operation.__class__.__module__))
            self.feed("%s.%s(" % (self.operation.__class__.__module__, n))

        self.indent()

        for j, v in enumerate(a):
            val = v
            s = t1[j]
            _write(s, val)

        j = len(a)
        # Only iterate over remaining arguments
        for s in t1[j:]:
            if s in d:  # Don't sort to maintain signature order
                val = d[s]
                _write(s, val)

        self.unindent()
        self.feed("),")
        return self.render(), out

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
        items = {
            "replaces_str": "",
            "initial_str": "",
        }

        imports = set()

        # Deconstruct operations
        operations = []
        for operation in self.migration.operations:
            operation_string, operation_imports = OperationWriter(operation).serialize()
            imports.update(operation_imports)
            operations.append(operation_string)
        items["operations"] = "\n".join(operations) + "\n" if operations else ""

        # Format dependencies and write out swappable dependencies right
        dependencies = []
        for dependency in self.migration.dependencies:
            if dependency[0] == "__setting__":
                dependencies.append(
                    "        migrations.swappable_dependency(settings.%s),"
                    % dependency[1]
                )
                imports.add("from django.conf import settings")
            else:
                dependencies.append("        %s," % self.serialize(dependency)[0])
        items["dependencies"] = "\n".join(dependencies) + "\n" if dependencies else ""

        # Format imports nicely, swapping imports of functions from migration files
        # for comments
        migration_imports = set()
        for line in list(imports):
            if re.match(r"^import (.*)\.\d+[^\s]*$", line):
                migration_imports.add(line.split("import")[1].strip())
                imports.remove(line)
                self.needs_manual_porting = True

        # django.db.migrations is always used, but models import may not be.
        # If models import exists, merge it with migrations import.
        if "from django.db import models" in imports:
            imports.discard("from django.db import models")
            imports.add("from django.db import migrations, models")
        else:
            imports.add("from django.db import migrations")

        # Sort imports by the package / module to be imported (the part after
        # "from" in "from ... import ..." or after "import" in "import ...").
        # First group the "import" statements, then "from ... import ...".
        sorted_imports = sorted(
            imports, key=lambda i: (i.split()[0] == "from", i.split()[1])
        )
        items["imports"] = "\n".join(sorted_imports) + "\n" if imports else ""
        if migration_imports:
            items["imports"] += (
                "\n\n# Functions from the following migrations need manual "
                "copying.\n# Move them and any dependencies into this file, "
                "then update the\n# RunPython operations to refer to the local "
                "versions:\n# %s"
            ) % "\n# ".join(sorted(migration_imports))
        # If there's a replaces, make a string for it
        if self.migration.replaces:
            items["replaces_str"] = (
                "\n    replaces = %s\n" % self.serialize(self.migration.replaces)[0]
            )
        # Hinting that goes into comment
        if self.include_header:
            items["migration_header"] = MIGRATION_HEADER_TEMPLATE % {
                "version": get_version(),
                "timestamp": now().strftime("%Y-%m-%d %H:%M"),
            }
        else:
            items["migration_header"] = ""

        if self.migration.initial:
            items["initial_str"] = "\n    initial = True\n"

        return MIGRATION_TEMPLATE % items

    @property
    def basedir(self):
        pkg, u = MigrationLoader.migrations_module(
            self.migration.app_label
        )

        if pkg is None:
            raise ValueError(
                "Django can't create migrations for app '%s' because "
                "migrations have been disabled via the MIGRATION_MODULES "
                "setting." % self.migration.app_label
            )

        # See if we can import the migrations module directly
        try:
            mod = import_module(pkg)
        except ImportError:
            pass
        else:
            try:
                return module_dir(mod)
            except ValueError:
                pass

        # Alright, see if it's a direct submodule of the app
        cfg = apps.get_app_config(self.migration.app_label)
        (
            ap,
            u,
            bn,
        ) = pkg.rpartition(".")
        if cfg.name == ap:
            return os.path.join(cfg.path, bn)

        # In case of using MIGRATION_MODULES setting and the custom package
        # doesn't exist, create one, starting from an existing package
        xs, ys = pkg.split("."), []
        while xs:
            ys.insert(0, xs.pop(-1))
            try:
                m = import_module(".".join(xs))
            except (ImportError, ValueError):
                continue
            else:
                try:
                    b = module_dir(m)
                except ValueError:
                    continue
                else:
                    break
        else:
            raise ValueError(
                "Could not locate an appropriate location to create "
                "migrations package %s. Make sure the toplevel "
                "package exists and can be imported." % pkg
            )

        f = os.path.join(b, *ys)
        os.makedirs(f, exist_ok=True)
        for e in ys:
            b = os.path.join(b, e)
            with open(os.path.join(b, "__init__.py"), "w"):
                pass

        return f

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
