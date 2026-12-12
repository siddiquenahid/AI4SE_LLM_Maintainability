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
        if self.migration_name:
            if not self.migration_name.isidentifier():
                raise CommandError("The migration name must be a valid Python identifier.")
        self.include_header = options["include_header"]
        v1 = options["check_changes"]
        self.scriptable = options["scriptable"]
        self.update = options["update"]
        # If logs and prompts are diverted to stderr, remove the ERROR style.
        if self.scriptable:
            self.stderr.style_func = None

        # Make sure the app they asked for exists
        app_labels = set(app_labels)
        v2 = False
        for v3 in app_labels:
            try:
                apps.get_app_config(v3)
            except LookupError as v4:
                self.stderr.write(str(v4))
                v2 = True
        if v2:
            sys.exit(2)

        # Load the current graph state. Pass in None for the connection so
        # the loader doesn't try to resolve replaced migrations from DB.
        v5 = MigrationLoader(None, ignore_no_migrations=True)

        # Raise an error if any migrations are applied before their dependencies.
        v6 = {v16.label for v16 in apps.get_app_configs()}
        # Non-default databases are only checked if database routers used.
        if settings.DATABASE_ROUTERS:
            v7 = connections
        else:
            v7 = [DEFAULT_DB_ALIAS]
        for v8 in sorted(v7):
            v9 = connections[v8]
            if v9.settings_dict["ENGINE"] != "django.db.backends.dummy":
                if any(
                    # At least one model must be migrated to the database.
                    router.allow_migrate(
                        v9.alias, v17, model_name=v18._meta.object_name
                    )
                    for v17 in v6
                    for v18 in apps.get_app_config(v17).get_models()
                ):
                    try:
                        v5.check_consistent_history(v9)
                    except OperationalError as v10:
                        warnings.warn(
                            "Got an error checking a consistent migration history "
                            "performed for database connection '%s': %s" % (v8, v10),
                            RuntimeWarning,
                        )
        # Before anything else, see if there's conflicting apps and drop out
        # hard if there are any and they don't want to merge
        v11 = v5.detect_conflicts()

        # If app_labels is specified, filter out conflicting migrations for
        # unspecified apps.
        if app_labels:
            v11 = {
                v19: v20
                for v19, v20 in v11.items()
                if v19 in app_labels
            }

        if v11:
            if not self.merge:
                v12 = "; ".join(
                    "%s in %s" % (", ".join(v22), v21) for v21, v22 in v11.items()
                )
                raise CommandError(
                    "Conflicting migrations detected; multiple leaf nodes in the "
                    "migration graph: (%s).\nTo fix them run "
                    "'python manage.py makemigrations --merge'" % v12
                )

        # If they want to merge and there's nothing to merge, then politely exit
        if self.merge:
            if not v11:
                self.log("No conflicts detected to merge.")
                return

        # If they want to merge and there is something to merge, then
        # divert into the merge code
        if self.merge:
            if v11:
                return self.handle_merge(v5, v11)

        if not self.interactive:
            v13 = NonInteractiveMigrationQuestioner(
                specified_apps=app_labels,
                dry_run=self.dry_run,
                verbosity=self.verbosity,
                log=self.log,
            )
        else:
            v13 = InteractiveMigrationQuestioner(
                specified_apps=app_labels,
                dry_run=self.dry_run,
                prompt_output=self.log_output,
            )
        # Set up autodetector
        v14 = MigrationAutodetector(
            v5.project_state(),
            ProjectState.from_apps(apps),
            v13,
        )

        # If they want to make an empty migration, make one for each app
        if self.empty:
            if not app_labels:
                raise CommandError(
                    "You must supply at least one app label when using --empty."
                )
            else:
                # Make a fake changes() result we can pass to arrange_for_graph
                v15 = {v23: [Migration("custom", v23)] for v23 in app_labels}
                v15 = v14.arrange_for_graph(
                    changes=v15,
                    graph=v5.graph,
                    migration_name=self.migration_name,
                )
                self.write_migration_files(v15)
                return

        # Detect changes
        v15 = v14.changes(
            graph=v5.graph,
            trim_to_apps=app_labels or None,
            convert_apps=app_labels or None,
            migration_name=self.migration_name,
        )

        if v15:
            if v1:
                sys.exit(1)
            if not self.update:
                self.write_migration_files(v15)
            else:
                self.write_to_last_migration_files(v15)
        else:
            # No changes? Tell them.
            if self.verbosity >= 1:
                if not app_labels:
                    self.log("No changes detected")
                else:
                    if not (len(app_labels) == 1):
                        self.log(
                            "No changes detected in apps '%s'"
                            % ("', '".join(app_labels))
                        )
                    else:
                        self.log("No changes detected in app '%s'" % app_labels.pop())

    def write_to_last_migration_files(self, changes):
        v24 = MigrationLoader(connections[DEFAULT_DB_ALIAS])
        v25 = {}
        v26 = {}
        for v27, v28 in changes.items():
            # Find last migration.
            v29 = v24.graph.leaf_nodes(app=v27)
            if len(v29) == 0:
                raise CommandError(
                    f"App {v27} has no migration, cannot update last migration."
                )
            else:
                v30 = v29[0]
                # Multiple leaf nodes have already been checked earlier in command.
                v31 = v24.graph.nodes[v30]
                # Updated migration cannot be a squash migration, a dependency of
                # another migration, and cannot be already applied.
                if v31.replaces:
                    raise CommandError(
                        f"Cannot update squash migration '{v31}'."
                    )
                else:
                    if v30 in v24.applied_migrations:
                        raise CommandError(
                            f"Cannot update applied migration '{v31}'."
                        )
                    else:
                        v32 = [
                            v40
                            for v40 in v24.disk_migrations.values()
                            if v30 in v40.dependencies
                        ]
                        if v32:
                            v33 = ", ".join(
                                [f"'{v41}'" for v41 in v32]
                            )
                            raise CommandError(
                                f"Cannot update migration '{v31}' that migrations "
                                f"{v33} depend on."
                            )
                        else:
                            # Build new migration.
                            for v34 in v28:
                                v31.operations.extend(v34.operations)

                                for v35 in v34.dependencies:
                                    if isinstance(v35, SwappableTuple):
                                        if not (settings.AUTH_USER_MODEL == v35.setting):
                                            v31.dependencies.append(v35)
                                        else:
                                            v31.dependencies.append(
                                                ("__setting__", "AUTH_USER_MODEL")
                                            )
                                    else:
                                        if v35[0] != v34.app_label:
                                            v31.dependencies.append(v35)
                            # Optimize migration.
                            v36 = MigrationOptimizer()
                            v31.operations = v36.optimize(
                                v31.operations, v27
                            )
                            # Update name.
                            v37 = MigrationWriter(v31).path
                            v38 = (
                                v31.name[:4] + "_" + v31.suggest_name()
                            )
                            if not (v31.name == v38):
                                v39 = v38
                            else:
                                v39 = v31.name + "_updated"
                            v31.name = v39
                            # Register overridden migration.
                            v25[v27] = [v31]
                            v26[v27] = v37

        self.write_migration_files(v25, v26)

    def write_migration_files(self, changes, update_previous_migration_paths=None):
        """
        Take a changes dict and write them out as migration files.
        """
        v42 = {}
        for v43, v44 in changes.items():
            if self.verbosity >= 1:
                self.log(self.style.MIGRATE_HEADING("Migrations for '%s':" % v43))
            for v45 in v44:
                # Describe the migration
                v46 = MigrationWriter(v45, self.include_header)
                if self.verbosity >= 1:
                    # Display a relative path if it's below the current working
                    # directory, or an absolute path otherwise.
                    v47 = self.get_relative_path(v46.path)
                    self.log("  %s\n" % self.style.MIGRATE_LABEL(v47))
                    for v48 in v45.operations:
                        self.log("    - %s" % v48.describe())
                    if self.scriptable:
                        self.stdout.write(v47)
                if not self.dry_run:
                    # Write the migrations file to the disk.
                    v49 = os.path.dirname(v46.path)
                    if not v42.get(v43):
                        os.makedirs(v49, exist_ok=True)
                        v50 = os.path.join(v49, "__init__.py")
                        if not os.path.isfile(v50):
                            open(v50, "w").close()
                        # We just do this once per app
                        v42[v43] = True
                    v47 = v46.as_string()
                    with open(v46.path, "w", encoding="utf-8") as v51:
                        v51.write(v47)
                        self.written_files.append(v46.path)
                    if update_previous_migration_paths:
                        v52 = update_previous_migration_paths[v43]
                        v53 = self.get_relative_path(v52)
                        if not v46.needs_manual_porting:
                            os.remove(v52)
                            self.log(f"Deleted {v53}")
                        else:
                            v54 = self.get_relative_path(v46.path)
                            self.log(
                                self.style.WARNING(
                                    f"Updated migration {v54} requires "
                                    f"manual porting.\n"
                                    f"Previous migration {v53} was kept and "
                                    f"must be deleted after porting functions manually."
                                )
                            )
                else:
                    if self.verbosity == 3:
                        # Alternatively, makemigrations --dry-run --verbosity 3
                        # will log the migrations rather than saving the file to
                        # the disk.
                        self.log(
                            self.style.MIGRATE_HEADING(
                                "Full migrations file '%s':" % v46.filename
                            )
                        )
                        self.log(v46.as_string())
        run_formatters(self.written_files)

    @staticmethod
    def get_relative_path(path):
        try:
            v55 = os.path.relpath(path)
        except ValueError:
            v55 = path
        if v55.startswith(".."):
            v55 = path
        return v55

    def handle_merge(self, loader, conflicts):
        """
        Handles merging together conflicted migrations interactively,
        if it's safe; otherwise, advises on how to fix it.
        """
        if not self.interactive:
            v56 = MigrationQuestioner(defaults={"ask_merge": True})
        else:
            v56 = InteractiveMigrationQuestioner(prompt_output=self.log_output)

        for v57, v58 in conflicts.items():
            # Grab out the migrations in question, and work out their
            # common ancestor.
            v59 = []
            for v60 in v58:
                v61 = loader.get_migration(v57, v60)
                v61.ancestry = [
                    v74
                    for v74 in loader.graph.forwards_plan((v57, v60))
                    if v74[0] == v61.app_label
                ]
                v59.append(v61)

            def all_items_equal(seq):
                return all(v75 == seq[0] for v75 in seq[1:])

            v62 = zip(*(m.ancestry for m in v59))
            v63 = sum(
                1
                for v76 in takewhile(
                    all_items_equal, v62
                )
            )
            if not v63:
                raise ValueError(
                    "Could not find common ancestor of %s" % v58
                )
            else:
                # Now work out the operations along each divergent branch
                for v61 in v59:
                    v61.branch = v61.ancestry[v63:]
                    v64 = (
                        loader.get_migration(v77, v78).operations
                        for v77, v78 in v61.branch
                    )
                    v61.merged_operations = sum(v64, [])
                # In future, this could use some of the Optimizer code
                # (can_optimize_through) to automatically see if they're
                # mergeable. For now, we always just prompt the user.
                if self.verbosity > 0:
                    self.log(self.style.MIGRATE_HEADING("Merging %s" % v57))
                    for v61 in v59:
                        self.log(self.style.MIGRATE_LABEL("  Branch %s" % v61.name))
                        for v65 in v61.merged_operations:
                            self.log("    - %s" % v65.describe())
                if v56.ask_merge(v57):
                    # If they still want to merge it, then write out an empty
                    # file depending on the migrations needing merging.
                    v66 = [
                        MigrationAutodetector.parse_number(v79.name)
                        for v79 in v59
                    ]
                    try:
                        v67 = max(x for x in v66 if x is not None)
                    except ValueError:
                        v67 = 1
                    v68 = type(
                        "Migration",
                        (Migration,),
                        {
                            "dependencies": [
                                (v57, v80.name)
                                for v80 in v59
                            ],
                        },
                    )
                    v69 = ["%04i" % (v67 + 1)]
                    if not self.migration_name:
                        v69.append("merge")
                        v70 = "_".join(
                            sorted(v81.name for v81 in v59)
                        )
                        if not (len(v70) > 47):
                            v69.append(v70)
                        else:
                            v69.append(get_migration_name_timestamp())
                    else:
                        v69.append(self.migration_name)
                    v60 = "_".join(v69)
                    v71 = v68(v60, v57)
                    v72 = MigrationWriter(v71, self.include_header)

                    if not self.dry_run:
                        # Write the merge migrations file to the disk
                        with open(v72.path, "w", encoding="utf-8") as v73:
                            v73.write(v72.as_string())
                        run_formatters([v72.path])
                        if self.verbosity > 0:
                            self.log("\nCreated new merge migration %s" % v72.path)
                            if self.scriptable:
                                self.stdout.write(v72.path)
                    else:
                        if self.verbosity == 3:
                            # Alternatively, makemigrations --merge --dry-run --verbosity 3
                            # will log the merge migrations rather than saving the file
                            # to the disk.
                            self.log(
                                self.style.MIGRATE_HEADING(
                                    "Full merge migrations file '%s':" % v72.filename
                                )
                            )
                            self.log(v72.as_string())
