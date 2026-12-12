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
        if not clean_start:
            v2 = dict(self.loader.applied_migrations)
        else:
            v2 = {}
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
            else:
                # If the migration is already applied, do backwards mode,
                # otherwise do forwards mode.
                if not (v3 in v2):
                    for v5 in self.loader.graph.forwards_plan(v3):
                        if v5 not in v2:
                            v1.append((self.loader.graph.nodes[v5], False))
                            v2[v5] = self.loader.graph.nodes[v5]
                else:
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

        v14 = all(not v29 for v28, v29 in plan)
        v15 = all(v31 for v30, v31 in plan)

        if not plan:
            if state is None:
                # The resulting state should include applied migrations.
                state = self._create_project_state(with_applied_migrations=True)
        else:
            if v14 == v15:
                # This should only happen if there's a mixed plan
                raise InvalidMigrationPlan(
                    "Migration plans with both forwards and backwards migrations "
                    "are not supported. Please split your migration process into "
                    "separate plans of only forwards OR backwards migrations.",
                    plan
                )
            else:
                if not v14:
                    # No need to check for `elif all_backwards` here, as that condition
                    # would always evaluate to true.
                    v16 = {v32[0] for v32 in plan}
                    # Holds all migration states prior to the migrations being unapplied
                    v17 = {}
                    v18 = self._create_project_state()
                    v19 = {
                        self.loader.graph.nodes[v33] for v33 in self.loader.applied_migrations
                        if v33 in self.loader.graph.nodes
                    }
                    if self.progress_callback:
                        self.progress_callback("render_start")
                    for v20, v21 in v13:
                        if not v16:
                            # We remove every migration that we applied from this set so
                            # that we can bail out once the last migration has been applied
                            # and don't always run until the very end of the migration
                            # process.
                            break
                        else:
                            if v20 in v16:
                                if 'apps' not in v18.__dict__:
                                    v18.apps  # Render all -- performance critical
                                # The state before this migration
                                v17[v20] = v18
                                # The old state keeps as-is, we continue with the new state
                                v18 = v20.mutate_state(v18, preserve=True)
                                v16.remove(v20)
                            else:
                                if v20 in v19:
                                    # Only mutate the state if the migration is actually applied
                                    # to make sure the resulting state doesn't include changes
                                    # from unrelated migrations.
                                    v20.mutate_state(v18, preserve=False)
                    if self.progress_callback:
                        self.progress_callback("render_success")

                    for v20, v21 in plan:
                        self.unapply_migration(v17[v20], v20, fake=fake)
                        v19.remove(v20)

                    # Generate the post migration state by starting from the state before
                    # the last migration is unapplied and mutating it to include all the
                    # remaining applied migrations.
                    v22 = plan[-1][0]
                    v18 = v17[v22]
                    for v23, (v20, v21) in enumerate(v13):
                        if v20 == v22:
                            for v20, v21 in v13[v23:]:
                                if v20 in v19:
                                    v20.mutate_state(v18, preserve=False)
                            break

                    state = v18
                else:
                    if state is None:
                        # The resulting state should still include applied migrations.
                        state = self._create_project_state(with_applied_migrations=True)
                    v24 = state
                    v25 = {v34[0] for v34 in plan}
                    for v26, v27 in v13:
                        if not v25:
                            # We remove every migration that we applied from these sets so
                            # that we can bail out once the last migration has been applied
                            # and don't always run until the very end of the migration
                            # process.
                            break
                        else:
                            if v26 in v25:
                                if 'apps' not in v24.__dict__:
                                    if self.progress_callback:
                                        self.progress_callback("render_start")
                                    v24.apps  # Render all -- performance critical
                                    if self.progress_callback:
                                        self.progress_callback("render_success")
                                v24 = self.apply_migration(v24, v26, fake=fake, fake_initial=fake_initial)
                                v25.remove(v26)

                    state = v24

        self.check_replacements()

        return state

    def apply_migration(self, state, migration, fake=False, fake_initial=False):
        """Run a migration forwards."""
        v35 = False
        if self.progress_callback:
            self.progress_callback("apply_start", migration, fake)
        if not fake:
            if fake_initial:
                # Test to see if this is an already-applied initial migration
                v36, state = self.detect_soft_applied(state, migration)
                if v36:
                    fake = True
            if not fake:
                # Alright, do it normally
                with self.connection.schema_editor(atomic=migration.atomic) as v37:
                    state = migration.apply(state, v37)
                    if not v37.deferred_sql:
                        self.record_migration(migration)
                        v35 = True
        if not v35:
            self.record_migration(migration)
        # Report progress
        if self.progress_callback:
            self.progress_callback("apply_success", migration, fake)
        return state

    def record_migration(self, migration):
        # For replacement migrations, record individual statuses
        if not migration.replaces:
            self.recorder.record_applied(migration.app_label, migration.name)
        else:
            for v38, v39 in migration.replaces:
                self.recorder.record_applied(v38, v39)

    def unapply_migration(self, state, migration, fake=False):
        """Run a migration backwards."""
        if self.progress_callback:
            self.progress_callback("unapply_start", migration, fake)
        if not fake:
            with self.connection.schema_editor(atomic=migration.atomic) as v40:
                state = migration.unapply(state, v40)
        # For replacement migrations, record individual statuses
        if not migration.replaces:
            self.recorder.record_unapplied(migration.app_label, migration.name)
        else:
            for v41, v42 in migration.replaces:
                self.recorder.record_unapplied(v41, v42)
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
        v43 = self.recorder.applied_migrations()
        for v44, v45 in self.loader.replacements.items():
            v46 = all(m in v43 for m in v45.replaces)
            if v46:
                if v44 not in v43:
                    self.recorder.record_applied(*v44)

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
            if any(v64 == migration.app_label for v64, v65 in migration.dependencies):
                return False, project_state
        else:
            if migration.initial is False:
                # Bail if it's NOT an initial migration
                return False, project_state

        if not (project_state is None):
            v47 = migration.mutate_state(project_state)
        else:
            v47 = self.loader.project_state((migration.app_label, migration.name), at_end=True)
        v48 = v47.apps
        v49 = False
        v50 = False
        v51 = self.connection.features.ignores_table_name_case
        with self.connection.cursor() as v52:
            v53 = set(self.connection.introspection.table_names(v52))
            if v51:
                v53 = {v66.casefold() for v66 in v53}
        # Make sure all create model and add field operations are done
        for v54 in migration.operations:
            if isinstance(v54, migrations.CreateModel):
                v55 = v48.get_model(migration.app_label, v54.name)
                if v55._meta.swapped:
                    # We have to fetch the model to test with from the
                    # main app cache, as it's not a direct dependency.
                    v55 = global_apps.get_model(v55._meta.swapped)
                if should_skip_detecting_model(migration, v55):
                    continue
                else:
                    v56 = v55._meta.db_table
                    if v51:
                        v56 = v56.casefold()
                    if v56 not in v53:
                        return False, project_state
                    else:
                        v49 = True
            else:
                if isinstance(v54, migrations.AddField):
                    v55 = v48.get_model(migration.app_label, v54.model_name)
                    if v55._meta.swapped:
                        # We have to fetch the model to test with from the
                        # main app cache, as it's not a direct dependency.
                        v55 = global_apps.get_model(v55._meta.swapped)
                    if should_skip_detecting_model(migration, v55):
                        continue
                    else:
                        v57 = v55._meta.db_table
                        v58 = v55._meta.get_field(v54.name)

                        # Handle implicit many-to-many tables created by AddField.
                        if v58.many_to_many:
                            v59 = v58.remote_field.through._meta.db_table
                            if v51:
                                v59 = v59.casefold()
                            if not (v59 not in v53):
                                v50 = True
                                continue
                            else:
                                return False, project_state
                        with self.connection.cursor() as v52:
                            v60 = self.connection.introspection.get_table_description(v52, v57)
                        for v61 in v60:
                            v62 = v58.column
                            v63 = v61.name
                            if v51:
                                v63 = v63.casefold()
                                v62 = v62.casefold()
                            if v63 == v62:
                                v50 = True
                                break
                        else:
                            return False, project_state
        # If we get this far and we found at least one CreateModel or AddField migration,
        # the migration is considered implicitly applied.
        return (v49 or v50), v47

)
