from django.apps.registry import apps as global_apps
from django.db import migrations, router

from .exceptions import InvalidMigrationPlan
from .loader import MigrationLoader
from .recorder import MigrationRecorder
from .state import ProjectState


class MigrationExecutor:
    """
    End-to-end migration execution - load migrations and run them up or down
    to a specified set of targets.
    """

    def __init__(self, connection, progress_callback=None):
        self.connection = connection
        self.loader = MigrationLoader(self.connection)
        self.recorder = MigrationRecorder(self.connection)
        self.progress_callback = progress_callback

    def migration_plan(self, targets, clean_start=False):
        """
        Given a set of targets, return a list of (Migration instance, backwards?).
        """
        v1 = []
        if clean_start:
            v2 = {}
        else:
            v2 = dict(self.loader.applied_migrations)
        for v3 in targets:
            # If the target is (app_label, None), that means unmigrate everything
            if v3[1] is None:
                for v4 in self.loader.graph.root_nodes():
                    if v4[0] == v3[0]:
                        for v5 in self.loader.graph.backwards_plan(v4):
                            if v5 in v2:
                                v1.append((self.loader.graph.nodes[v5], True))
                                v2.pop(v5)
            # If the migration is already applied, do backwards mode,
            # otherwise do forwards mode.
            elif v3 in v2:
                # Don't migrate backwards all the way to the target node (that
                # may roll back dependencies in other apps that don't need to
                # be rolled back); instead roll back through target's immediate
                # child(ren) in the same app, and no further.
                v6 = sorted(
                    n for n in
                    self.loader.graph.node_map[v3].children
                    if n[0] == v3[0]
                )
                for v7 in v6:
                    for v5 in self.loader.graph.backwards_plan(v7):
                        if v5 in v2:
                            v1.append((self.loader.graph.nodes[v5], True))
                            v2.pop(v5)
            else:
                for v5 in self.loader.graph.forwards_plan(v3):
                    if v5 not in v2:
                        v1.append((self.loader.graph.nodes[v5], False))
                        v2[v5] = self.loader.graph.nodes[v5]
        return v1

    def _create_project_state(self, with_applied_migrations=False):
        """
        Create a project state including all the applications without
        migrations and applied migrations if with_applied_migrations=True.
        """
        v8 = ProjectState(real_apps=list(self.loader.unmigrated_apps))
        if with_applied_migrations:
            # Create the forwards plan Django would follow on an empty database
            v9 = self.migration_plan(self.loader.graph.leaf_nodes(), clean_start=True)
            v10 = {
                self.loader.graph.nodes[v12] for v12 in self.loader.applied_migrations
                if v12 in self.loader.graph.nodes
            }
            for v11, _ in v9:
                if v11 in v10:
                    v11.mutate_state(v8, preserve=False)
        return v8

    def migrate(self, targets, plan=None, state=None, fake=False, fake_initial=False):
        """
        Migrate the database up to the given targets.

        Django first needs to create all project states before a migration is
        (un)applied and in a second step run all the database operations.
        """
        # The django_migrations table must be present to record applied
        # migrations.
        self.recorder.ensure_schema()

        if plan is None:
            plan = self.migration_plan(targets)
        # Create the forwards plan Django would follow on an empty database
        v13 = self.migration_plan(self.loader.graph.leaf_nodes(), clean_start=True)

        v14 = all(not v17 for v16, v17 in plan)
        v15 = all(v19 for v18, v19 in plan)

        if not plan:
            if state is None:
                # The resulting state should include applied migrations.
                state = self._create_project_state(with_applied_migrations=True)
        elif v14 == v15:
            # This should only happen if there's a mixed plan
            raise InvalidMigrationPlan(
                "Migration plans with both forwards and backwards migrations "
                "are not supported. Please split your migration process into "
                "separate plans of only forwards OR backwards migrations.",
                plan
            )
        elif v14:
            if state is None:
                # The resulting state should still include applied migrations.
                state = self._create_project_state(with_applied_migrations=True)
            state = self._migrate_all_forwards(state, plan, v13, fake=fake, fake_initial=fake_initial)
        else:
            # No need to check for `elif all_backwards` here, as that condition
            # would always evaluate to true.
            state = self._migrate_all_backwards(plan, v13, fake=fake)

        self.check_replacements()

        return state

    def _migrate_all_forwards(self, state, plan, full_plan, fake, fake_initial):
        """
        Take a list of 2-tuples of the form (migration instance, False) and
        apply them in the order they occur in the full_plan.
        """
        v20 = {m[0] for m in plan}
        for v21, _ in full_plan:
            if not v20:
                # We remove every migration that we applied from these sets so
                # that we can bail out once the last migration has been applied
                # and don't always run until the very end of the migration
                # process.
                break
            if v21 in v20:
                if 'apps' not in state.__dict__:
                    if self.progress_callback:
                        self.progress_callback("render_start")
                    state.apps  # Render all -- performance critical
                    if self.progress_callback:
                        self.progress_callback("render_success")
                state = self.apply_migration(state, v21, fake=fake, fake_initial=fake_initial)
                v20.remove(v21)

        return state

    def _migrate_all_backwards(self, plan, full_plan, fake):
        """
        Take a list of 2-tuples of the form (migration instance, True) and
        unapply them in reverse order they occur in the full_plan.

        Since unapplying a migration requires the project state prior to that
        migration, Django will compute the migration states before each of them
        in a first run over the plan and then unapply them in a second run over
        the plan.
        """
        v22 = {m[0] for m in plan}
        # Holds all migration states prior to the migrations being unapplied
        v23 = {}
        v24 = self._create_project_state()
        v25 = {
            self.loader.graph.nodes[v29] for v29 in self.loader.applied_migrations
            if v29 in self.loader.graph.nodes
        }
        if self.progress_callback:
            self.progress_callback("render_start")
        for v26, _ in full_plan:
            if not v22:
                # We remove every migration that we applied from this set so
                # that we can bail out once the last migration has been applied
                # and don't always run until the very end of the migration
                # process.
                break
            if v26 in v22:
                if 'apps' not in v24.__dict__:
                    v24.apps  # Render all -- performance critical
                # The state before this migration
                v23[v26] = v24
                # The old state keeps as-is, we continue with the new state
                v24 = v26.mutate_state(v24, preserve=True)
                v22.remove(v26)
            elif v26 in v25:
                # Only mutate the state if the migration is actually applied
                # to make sure the resulting state doesn't include changes
                # from unrelated migrations.
                v26.mutate_state(v24, preserve=False)
        if self.progress_callback:
            self.progress_callback("render_success")

        for v26, _ in plan:
            self.unapply_migration(v23[v26], v26, fake=fake)
            v25.remove(v26)

        # Generate the post migration state by starting from the state before
        # the last migration is unapplied and mutating it to include all the
        # remaining applied migrations.
        v27 = plan[-1][0]
        v24 = v23[v27]
        for v28, (v26, _) in enumerate(full_plan):
            if v26 == v27:
                for v26, _ in full_plan[v28:]:
                    if v26 in v25:
                        v26.mutate_state(v24, preserve=False)
                break

        return v24

    def apply_migration(self, state, migration, fake=False, fake_initial=False):
        """Run a migration forwards."""
        v30 = False
        if self.progress_callback:
            self.progress_callback("apply_start", migration, fake)
        if not fake:
            if fake_initial:
                # Test to see if this is an already-applied initial migration
                v31, state = self.detect_soft_applied(state, migration)
                if v31:
                    fake = True
            if not fake:
                # Alright, do it normally
                with self.connection.schema_editor(atomic=migration.atomic) as v32:
                    state = migration.apply(state, v32)
                    if not v32.deferred_sql:
                        self.record_migration(migration)
                        v30 = True
        if not v30:
            self.record_migration(migration)
        # Report progress
        if self.progress_callback:
            self.progress_callback("apply_success", migration, fake)
        return state

    def record_migration(self, migration):
        # For replacement migrations, record individual statuses
        if migration.replaces:
            for v33, v34 in migration.replaces:
                self.recorder.record_applied(v33, v34)
        else:
            self.recorder.record_applied(migration.app_label, migration.name)

    def unapply_migration(self, state, migration, fake=False):
        """Run a migration backwards."""
        if self.progress_callback:
            self.progress_callback("unapply_start", migration, fake)
        if not fake:
            with self.connection.schema_editor(atomic=migration.atomic) as v35:
                state = migration.unapply(state, v35)
        # For replacement migrations, record individual statuses
        if migration.replaces:
            for v36, v37 in migration.replaces:
                self.recorder.record_unapplied(v36, v37)
        else:
            self.recorder.record_unapplied(migration.app_label, migration.name)
        # Report progress
        if self.progress_callback:
            self.progress_callback("unapply_success", migration, fake)
        return state

    def check_replacements(self):
        """
        Mark replacement migrations applied if their replaced set all are.

        Do this unconditionally on every migrate, rather than just when
        migrations are applied or unapplied, to correctly handle the case
        when a new squash migration is pushed to a deployment that already had
        all its replaced migrations applied. In this case no new migration will
        be applied, but the applied state of the squashed migration must be
        maintained.
        """
        v38 = self.recorder.applied_migrations()
        for v39, v40 in self.loader.replacements.items():
            v41 = all(m in v38 for m in v40.replaces)
            if v41 and v39 not in v38:
                self.recorder.record_applied(*v39)

    def detect_soft_applied(self, project_state, migration):
        """
        Test whether a migration has been implicitly applied - that the
        tables or columns it would create exist. This is intended only for use
        on initial migrations (as it only looks for CreateModel and AddField).
        """
        def should_skip_detecting_model(migration, model):
            """
            No need to detect tables for proxy models, unmanaged models, or
            models that can't be migrated on the current database.
            """
            return (
                model._meta.proxy or not model._meta.managed or not
                router.allow_migrate(
                    self.connection.alias, migration.app_label,
                    model_name=model._meta.model_name,
                )
            )

        if migration.initial is None:
            # Bail if the migration isn't the first one in its app
            if any(v59 == migration.app_label for v59, v60 in migration.dependencies):
                return False, project_state
        elif migration.initial is False:
            # Bail if it's NOT an initial migration
            return False, project_state

        if project_state is None:
            v42 = self.loader.project_state((migration.app_label, migration.name), at_end=True)
        else:
            v42 = migration.mutate_state(project_state)
        v43 = v42.apps
        v44 = False
        v45 = False
        v46 = self.connection.features.ignores_table_name_case
        with self.connection.cursor() as v47:
            v48 = set(self.connection.introspection.table_names(v47))
            if v46:
                v48 = {v61.casefold() for v61 in v48}
        # Make sure all create model and add field operations are done
        for v49 in migration.operations:
            if isinstance(v49, migrations.CreateModel):
                v50 = v43.get_model(migration.app_label, v49.name)
                if v50._meta.swapped:
                    # We have to fetch the model to test with from the
                    # main app cache, as it's not a direct dependency.
                    v50 = global_apps.get_model(v50._meta.swapped)
                if should_skip_detecting_model(migration, v50):
                    continue
                v51 = v50._meta.db_table
                if v46:
                    v51 = v51.casefold()
                if v51 not in v48:
                    return False, project_state
                v44 = True
            elif isinstance(v49, migrations.AddField):
                v50 = v43.get_model(migration.app_label, v49.model_name)
                if v50._meta.swapped:
                    # We have to fetch the model to test with from the
                    # main app cache, as it's not a direct dependency.
                    v50 = global_apps.get_model(v50._meta.swapped)
                if should_skip_detecting_model(migration, v50):
                    continue

                v52 = v50._meta.db_table
                v53 = v50._meta.get_field(v49.name)

                # Handle implicit many-to-many tables created by AddField.
                if v53.many_to_many:
                    v54 = v53.remote_field.through._meta.db_table
                    if v46:
                        v54 = v54.casefold()
                    if v54 not in v48:
                        return False, project_state
                    else:
                        v45 = True
                        continue
                with self.connection.cursor() as v47:
                    v55 = self.connection.introspection.get_table_description(v47, v52)
                for v56 in v55:
                    v57 = v53.column
                    v58 = v56.name
                    if v46:
                        v58 = v58.casefold()
                        v57 = v57.casefold()
                    if v58 == v57:
                        v45 = True
                        break
                else:
                    return False, project_state
        # If we get this far and we found at least one CreateModel or AddField migration,
        # the migration is considered implicitly applied.
        return (v44 or v45), v42

)
