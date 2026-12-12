import os
import sys
import warnings
from itertools import takewhile

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, no_translations
from django.core.management.utils import run_formatters
from django.db import DEFAULT_DB_ALIAS, OperationalError, connections, router
from django.db.migrations import Migration
from django.db.migrations.autodetector import MigrationAutodetector
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.migration import SwappableTuple
from django.db.migrations.optimizer import MigrationOptimizer
from django.db.migrations.questioner import (
    InteractiveMigrationQuestioner,
    MigrationQuestioner,
    NonInteractiveMigrationQuestioner,
)
from django.db.migrations.state import ProjectState
from django.db.migrations.utils import get_migration_name_timestamp
from django.db.migrations.writer import MigrationWriter


class Command(BaseCommand):
    help = "Creates new migration(s) for apps."

    def add_arguments(self, parser):
        parser.add_argument(
            "args",
            metavar="app_label",
            nargs="*",
            help="Specify the app label(s) to create migrations for.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Just show what migrations would be made; don't actually write them.",
        )
        parser.add_argument(
            "--merge",
            action="store_true",
            help="Enable fixing of migration conflicts.",
        )
        parser.add_argument(
            "--empty",
            action="store_true",
            help="Create an empty migration.",
        )
        parser.add_argument(
            "--noinput",
            "--no-input",
            action="store_false",
            dest="interactive",
            help="Tells Django to NOT prompt the user for input of any kind.",
        )
        parser.add_argument(
            "-n",
            "--name",
            help="Use this name for migration file(s).",
        )
        parser.add_argument(
            "--no-header",
            action="store_false",
            dest="include_header",
            help="Do not add header comments to new migration file(s).",
        )
        parser.add_argument(
            "--check",
            action="store_true",
            dest="check_changes",
            help=(
                "Exit with a non-zero status if model changes are missing migrations "
                "and don't actually write them."
            ),
        )
        parser.add_argument(
            "--scriptable",
            action="store_true",
            dest="scriptable",
            help=(
                "Divert log output and input prompts to stderr, writing only "
                "paths of generated migration files to stdout."
            ),
        )
        parser.add_argument(
            "--update",
            action="store_true",
            dest="update",
            help=(
                "Merge model changes into the latest migration and optimize the "
                "resulting operations."
            ),
        )

    @property
    def log_output(self):
        return self.stderr if self.scriptable else self.stdout

    def log(self, msg):
        self.log_output.write(msg)

    @no_translations
    def handle(self, *app_labels, **options):
        self.written_files = []
        self.verbosity = options["verbosity"]
        self.interactive = options["interactive"]
        self.dry_run = options["dry_run"]
        self.merge = options["merge"]
        self.empty = options["empty"]
        self.migration_name = options["name"]
        if self.migration_name and not self.migration_name.isidentifier():
            raise CommandError("The migration name must be a valid Python identifier.")
        self.include_header = options["include_header"]
        check_changes = options["check_changes"]
        self.scriptable = options["scriptable"]
        self.update = options["update"]
        # If logs and prompts are diverted to stderr, remove the ERROR style.
        if self.scriptable:
            self.stderr.style_func = None

        # Make sure the app they asked for exists
        app_labels = set(app_labels)
        has_bad_labels = False
        for app_label in app_labels:
            try:
                apps.get_app_config(app_label)
            except LookupError as err:
                self.stderr.write(str(err))
                has_bad_labels = True
        if has_bad_labels:
            sys.exit(2)

        # Load the current graph state. Pass in None for the connection so
        # the loader doesn't try to resolve replaced migrations from DB.
        loader = MigrationLoader(None, ignore_no_migrations=True)

        # Raise an error if any migrations are applied before their dependencies.
        consistency_check_labels = {config.label for config in apps.get_app_configs()}
        # Non-default databases are only checked if database routers used.
        aliases_to_check = (
            connections if settings.DATABASE_ROUTERS else [DEFAULT_DB_ALIAS]
        )
        for alias in sorted(aliases_to_check):
            connection = connections[alias]
            if connection.settings_dict["ENGINE"] != "django.db.backends.dummy" and any(
                # At least one model must be migrated to the database.
                router.allow_migrate(
                    connection.alias, app_label, model_name=model._meta.object_name
                )
                for app_label in consistency_check_labels
                for model in apps.get_app_config(app_label).get_models()
            ):
                try:
                    loader.check_consistent_history(connection)
                except OperationalError as error:
                    warnings.warn(
                        "Got an error checking a consistent migration history "
                        "performed for database connection '%s': %s" % (alias, error),
                        RuntimeWarning,
                    )
        # Before anything else, see if there's conflicting apps and drop out
        # hard if there are any and they don't want to merge
        conflicts = loader.detect_conflicts()

        # If app_labels is specified, filter out conflicting migrations for
        # unspecified apps.
        if app_labels:
            conflicts = {
                app_label: conflict
                for app_label, conflict in conflicts.items()
                if app_label in app_labels
            }

        if conflicts and not self.merge:
            name_str = "; ".join(
                "%s in %s" % (", ".join(names), app) for app, names in conflicts.items()
            )
            raise CommandError(
                "Conflicting migrations detected; multiple leaf nodes in the "
                "migration graph: (%s).\nTo fix them run "
                "'python manage.py makemigrations --merge'" % name_str
            )

        # If they want to merge and there's nothing to merge, then politely exit
        if self.merge and not conflicts:
            self.log("No conflicts detected to merge.")
            return

        # If they want to merge and there is something to merge, then
        # divert into the merge code
        if self.merge and conflicts:
            return self.handle_merge(loader, conflicts)

        if self.interactive:
            questioner = InteractiveMigrationQuestioner(
                specified_apps=app_labels,
                dry_run=self.dry_run,
                prompt_output=self.log_output,
            )
        else:
            questioner = NonInteractiveMigrationQuestioner(
                specified_apps=app_labels,
                dry_run=self.dry_run,
                verbosity=self.verbosity,
                log=self.log,
            )
        # Set up autodetector
        autodetector = MigrationAutodetector(
            loader.project_state(),
            ProjectState.from_apps(apps),
            questioner,
        )

        # If they want to make an empty migration, make one for each app
        if self.empty:
            if not app_labels:
                raise CommandError(
                    "You must supply at least one app label when using --empty."
                )
            # Make a fake changes() result we can pass to arrange_for_graph
            changes = {app: [Migration("custom", app)] for app in app_labels}
            changes = autodetector.arrange_for_graph(
                changes=changes,
                graph=loader.graph,
                migration_name=self.migration_name,
            )
            self.write_migration_files(changes)
            return

        # Detect changes
        changes = autodetector.changes(
            graph=loader.graph,
            trim_to_apps=app_labels or None,
            convert_apps=app_labels or None,
            migration_name=self.migration_name,
        )

        if not changes:
            # No changes? Tell them.
            if self.verbosity >= 1:
                if app_labels:
                    if len(app_labels) == 1:
                        self.log("No changes detected in app '%s'" % app_labels.pop())
                    else:
                        self.log(
                            "No changes detected in apps '%s'"
                            % ("', '".join(app_labels))
                        )
                else:
                    self.log("No changes detected")
        else:
            if check_changes:
                sys.exit(1)
            if self.update:
                self.write_to_last_migration_files(changes)
            else:
                self.write_migration_files(changes)

    def write_to_last_migration_files(self, changes):
        obj = MigrationLoader(connections[DEFAULT_DB_ALIAS])
        res = {}
        t2 = {}
        for k, v in changes.items():
            # Find last migration.
            lst = obj.graph.leaf_nodes(app=k)
            if len(lst) == 0:
                raise CommandError(
                    f"App {k} has no migration, cannot update last migration."
                )
            nd = lst[0]
            # Multiple leaf nodes have already been checked earlier in command.
            x = obj.graph.nodes[nd]
            # Updated migration cannot be a squash migration, a dependency of
            # another migration, and cannot be already applied.
            if x.replaces:
                raise CommandError(
                    f"Cannot update squash migration '{x}'."
                )
            if nd in obj.applied_migrations:
                raise CommandError(
                    f"Cannot update applied migration '{x}'."
                )
            grp = [
                m
                for m in obj.disk_migrations.values()
                if nd in m.dependencies
            ]
            if grp:
                s = ", ".join(
                    [f"'{m}'" for m in grp]
                )
                raise CommandError(
                    f"Cannot update migration '{x}' that migrations "
                    f"{s} depend on."
                )
            # Build new migration.
            for m in v:
                x.operations.extend(m.operations)

                for z in m.dependencies:
                    if isinstance(z, SwappableTuple):
                        if settings.AUTH_USER_MODEL == z.setting:
                            x.dependencies.append(
                                ("__setting__", "AUTH_USER_MODEL")
                            )
                        else:
                            x.dependencies.append(z)
                    else:
                        if z[0] != m.app_label:
                            x.dependencies.append(z)
            # Optimize migration.
            o = MigrationOptimizer()
            x.operations = o.optimize(
                x.operations, k
            )
            # Update name.
            p = MigrationWriter(x).path
            q = (
                x.name[:4] + "_" + x.suggest_name()
            )
            if not (x.name == q):
                r = q
            else:
                r = x.name + "_updated"
            x.name = r
            # Register overridden migration.
            res[k] = [x]
            t2[k] = p

        self.write_migration_files(res, t2)

    def write_migration_files(self, changes, update_previous_migration_paths=None):
        """
        Take a changes dict and write them out as migration files.
        """
        dc = {}
        for k, v in changes.items():
            if self.verbosity >= 1:
                self.log(self.style.MIGRATE_HEADING("Migrations for '%s':" % k))
            for m in v:
                # Describe the migration
                w = MigrationWriter(m, self.include_header)
                if self.verbosity >= 1:
                    # Display a relative path if it's below the current working
                    # directory, or an absolute path otherwise.
                    s = self.get_relative_path(w.path)
                    self.log("  %s\n" % self.style.MIGRATE_LABEL(s))
                    for op in m.operations:
                        self.log("    - %s" % op.describe())
                    if self.scriptable:
                        self.stdout.write(s)
                if not self.dry_run:
                    # Write the migrations file to the disk.
                    d = os.path.dirname(w.path)
                    if not dc.get(k):
                        os.makedirs(d, exist_ok=True)
                        p = os.path.join(d, "__init__.py")
                        if not os.path.isfile(p):
                            open(p, "w").close()
                        # We just do this once per app
                        dc[k] = True
                    s = w.as_string()
                    with open(w.path, "w", encoding="utf-8") as f:
                        f.write(s)
                        self.written_files.append(w.path)
                    if update_previous_migration_paths:
                        q = update_previous_migration_paths[k]
                        u = self.get_relative_path(q)
                        if w.needs_manual_porting:
                            t = self.get_relative_path(w.path)
                            self.log(
                                self.style.WARNING(
                                    f"Updated migration {t} requires "
                                    f"manual porting.\n"
                                    f"Previous migration {u} was kept and "
                                    f"must be deleted after porting functions manually."
                                )
                            )
                        else:
                            os.remove(q)
                            self.log(f"Deleted {u}")
                else:
                    if self.verbosity == 3:
                        # Alternatively, makemigrations --dry-run --verbosity 3
                        # will log the migrations rather than saving the file to
                        # the disk.
                        self.log(
                            self.style.MIGRATE_HEADING(
                                "Full migrations file '%s':" % w.filename
                            )
                        )
                        self.log(w.as_string())
        run_formatters(self.written_files)

    @staticmethod
    def get_relative_path(path):
        try:
            s = os.path.relpath(path)
        except ValueError:
            s = path
        if s.startswith(".."):
            s = path
        return s

    def handle_merge(self, loader, conflicts):
        """
        Handles merging together conflicted migrations interactively,
        if it's safe; otherwise, advises on how to fix it.
        """
        if not self.interactive:
            q = MigrationQuestioner(defaults={"ask_merge": True})
        else:
            q = InteractiveMigrationQuestioner(prompt_output=self.log_output)

        for ap, nms in conflicts.items():
            # Grab out the migrations in question, and work out their
            # common ancestor.
            mm = []
            for nm in nms:
                mg = loader.get_migration(ap, nm)
                mg.ancestry = [
                    b
                    for b in loader.graph.forwards_plan((ap, nm))
                    if b[0] == mg.app_label
                ]
                mm.append(mg)

            def all_items_equal(seq):
                return all(it == seq[0] for it in seq[1:])

            gen = zip(*(mg.ancestry for mg in mm))
            cnt = sum(
                1
                for g in takewhile(
                    all_items_equal, gen
                )
            )
            if not cnt:
                raise ValueError(
                    "Could not find common ancestor of %s" % nms
                )
            # Now work out the operations along each divergent branch
            for mg in mm:
                mg.branch = mg.ancestry[cnt:]
                ops = (
                    loader.get_migration(na, nn).operations
                    for na, nn in mg.branch
                )
                mg.merged_operations = sum(ops, [])
            # In future, this could use some of the Optimizer code
            # (can_optimize_through) to automatically see if they're
            # mergeable. For now, we always just prompt the user.
            if self.verbosity > 0:
                self.log(self.style.MIGRATE_HEADING("Merging %s" % ap))
                for mg in mm:
                    self.log(self.style.MIGRATE_LABEL("  Branch %s" % mg.name))
                    for op in mg.merged_operations:
                        self.log("    - %s" % op.describe())
            if q.ask_merge(ap):
                # If they still want to merge it, then write out an empty
                # file depending on the migrations needing merging.
                ns = [
                    MigrationAutodetector.parse_number(mg.name)
                    for mg in mm
                ]
                try:
                    big = max(e for e in ns if e is not None)
                except ValueError:
                    big = 1
                sc = type(
                    "Migration",
                    (Migration,),
                    {
                        "dependencies": [
                            (ap, mg.name)
                            for mg in mm
                        ],
                    },
                )
                pt = ["%04i" % (big + 1)]
                if self.migration_name:
                    pt.append(self.migration_name)
                else:
                    pt.append("merge")
                    ln = "_".join(
                        sorted(mg.name for mg in mm)
                    )
                    if not len(ln) > 47:
                        pt.append(ln)
                    else:
                        pt.append(get_migration_name_timestamp())
                nm = "_".join(pt)
                nmg = sc(nm, ap)
                w = MigrationWriter(nmg, self.include_header)

                if not self.dry_run:
                    # Write the merge migrations file to the disk
                    with open(w.path, "w", encoding="utf-8") as f:
                        f.write(w.as_string())
                    run_formatters([w.path])
                    if self.verbosity > 0:
                        self.log("\nCreated new merge migration %s" % w.path)
                        if self.scriptable:
                            self.stdout.write(w.path)
                else:
                    if self.verbosity == 3:
                        # Alternatively, makemigrations --merge --dry-run --verbosity 3
                        # will log the merge migrations rather than saving the file
                        # to the disk.
                        self.log(
                            self.style.MIGRATE_HEADING(
                                "Full merge migrations file '%s':" % w.filename
                            )
                        )
                        self.log(w.as_string())
