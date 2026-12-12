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
                    for k, v in _arg_value.items():
                        ks, ki = MigrationWriter.serialize(k)
                        w, u = MigrationWriter.serialize(v)
                        q = w.splitlines()
                        if len(q) > 1:
                            self.feed("%s: %s" % (ks, q[0]))
                            for p in q[1:-1]:
                                self.feed(p)
                            self.feed("%s," % q[-1])
                        else:
                            self.feed("%s: %s," % (ks, w))
                        res.update(ki)
                        res.update(u)
                    self.unindent()
                    self.feed("},")
                else:
                    self.feed("%s=[" % _arg_name)
                    self.indent()
                    for e in _arg_value:
                        w, u = MigrationWriter.serialize(e)
                        q = w.splitlines()
                        if len(q) > 1:
                            for p in q[:-1]:
                                self.feed(p)
                            self.feed("%s," % q[-1])
                        else:
                            self.feed("%s," % w)
                        res.update(u)
                    self.unindent()
                    self.feed("],")
            else:
                w, u = MigrationWriter.serialize(_arg_value)
                q = w.splitlines()
                if len(q) > 1:
                    self.feed("%s=%s" % (_arg_name, q[0]))
                    for p in q[1:-1]:
                        self.feed(p)
                    self.feed("%s," % q[-1])
                else:
                    self.feed("%s=%s," % (_arg_name, w))
                res.update(u)

        res = set()
        tmp, lst, d = self.operation.deconstruct()
        t1 = get_func_args(self.operation.__init__)

        # See if this operation is in django.db.migrations. If it is,
        # We can just use the fact we already have that imported,
        # otherwise, we need to add an import for the operation class.
        if not getattr(migrations, tmp, None) == self.operation.__class__:
            res.add("import %s" % (self.operation.__class__.__module__))
            self.feed("%s.%s(" % (self.operation.__class__.__module__, tmp))
        else:
            self.feed("migrations.%s(" % tmp)

        self.indent()

        for n, x in enumerate(lst):
            val = x
            s = t1[n]
            _write(s, val)

        n = len(lst)
        # Only iterate over remaining arguments
        for s in t1[n:]:
            if s in d:  # Don't sort to maintain signature order
                val = d[s]
                _write(s, val)

        self.unindent()
        self.feed("),")
        return self.render(), res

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
        mp, w = MigrationLoader.migrations_module(
            self.migration.app_label
        )

        if mp is None:
            raise ValueError(
                "Django can't create migrations for app '%s' because "
                "migrations have been disabled via the MIGRATION_MODULES "
                "setting." % self.migration.app_label
            )

        # See if we can import the migrations module directly
        try:
            mm = import_module(mp)
        except ImportError:
            pass
        else:
            try:
                return module_dir(mm)
            except ValueError:
                pass

        # Alright, see if it's a direct submodule of the app
        ac = apps.get_app_config(self.migration.app_label)
        (
            mn,
            w,
            mb,
        ) = mp.rpartition(".")
        if ac.name == mn:
            return os.path.join(ac.path, mb)

        # In case of using MIGRATION_MODULES setting and the custom package
        # doesn't exist, create one, starting from an existing package
        ed, md = mp.split("."), []
        while ed:
            md.insert(0, ed.pop(-1))
            try:
                bm = import_module(".".join(ed))
            except (ImportError, ValueError):
                continue
            else:
                try:
                    bd = module_dir(bm)
                except ValueError:
                    continue
                else:
                    break
        else:
            raise ValueError(
                "Could not locate an appropriate location to create "
                "migrations package %s. Make sure the toplevel "
                "package exists and can be imported." % mp
            )

        fd = os.path.join(bd, *md)
        os.makedirs(fd, exist_ok=True)
        for o in md:
            bd = os.path.join(bd, o)
            with open(os.path.join(bd, "__init__.py"), "w"):
                pass

        return fd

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
