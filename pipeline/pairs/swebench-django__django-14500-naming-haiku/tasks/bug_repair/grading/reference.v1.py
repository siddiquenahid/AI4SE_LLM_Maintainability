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
        out = []
        if clean_start:
            d = {}
        else:
            d = dict(self.loader.applied_migrations)
        for t1 in targets:
            # If the target is (app_label, None), that means unmigrate everything
            if t1[1] is None:
                for r in self.loader.graph.root_nodes():
                    if r[0] == t1[0]:
                        for x in self.loader.graph.backwards_plan(r):
                            if x in d:
                                out.append((self.loader.graph.nodes[x], True))
                                d.pop(x)
            # If the migration is already applied, do backwards mode,
            # otherwise do forwards mode.
            elif t1 in d:
                # Don't migrate backwards all the way to the target node (that
                # may roll back dependencies in other apps that don't need to
                # be rolled back); instead roll back through target's immediate
                # child(ren) in the same app, and no further.
                lst = sorted(
                    item for item in
                    self.loader.graph.node_map[t1].children
                    if item[0] == t1[0]
                )
                for y in lst:
                    for x in self.loader.graph.backwards_plan(y):
                        if x in d:
                            out.append((self.loader.graph.nodes[x], True))
                            d.pop(x)
            else:
                for x in self.loader.graph.forwards_plan(t1):
                    if x not in d:
                        out.append((self.loader.graph.nodes[x], False))
                        d[x] = self.loader.graph.nodes[x]
        return out

    def _create_project_state(self, with_applied_migrations=False):
        """
        Create a project state including all the applications without
        migrations and applied migrations if with_applied_migrations=True.
        """
        s = ProjectState(real_apps=list(self.loader.unmigrated_apps))
        if with_applied_migrations:
            # Create the forwards plan Django would follow on an empty database
            p = self.migration_plan(self.loader.graph.leaf_nodes(), clean_start=True)
            a = {
                self.loader.graph.nodes[k] for k in self.loader.applied_migrations
                if k in self.loader.graph.nodes
            }
            for m, z in p:
                if m in a:
                    m.mutate_state(s, preserve=False)
        return s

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
        w = self.migration_plan(self.loader.graph.leaf_nodes(), clean_start=True)

        g = all(not j for i, j in plan)
        h = all(j for i, j in plan)

        if not plan:
            if state is None:
                # The resulting state should include applied migrations.
                state = self._create_project_state(with_applied_migrations=True)
        elif g == h:
            # This should only happen if there's a mixed plan
            raise InvalidMigrationPlan(
                "Migration plans with both forwards and backwards migrations "
                "are not supported. Please split your migration process into "
                "separate plans of only forwards OR backwards migrations.",
                plan
            )
        elif g:
            if state is None:
                # The resulting state should still include applied migrations.
                state = self._create_project_state(with_applied_migrations=True)
            state = self._migrate_all_forwards(state, plan, w, fake=fake, fake_initial=fake_initial)
        else:
            # No need to check for `elif all_backwards` here, as that condition
            # would always evaluate to true.
            state = self._migrate_all_backwards(plan, w, fake=fake)

        self.check_replacements()

        return state

    def _migrate_all_forwards(self, state, plan, full_plan, fake, fake_initial):
        """
        Take a list of 2-tuples of the form (migration instance, False) and
        apply them in the order they occur in the full_plan.
        """
        u = {e[0] for e in plan}
        for m, z in full_plan:
            if not u:
                # We remove every migration that we applied from these sets so
                # that we can bail out once the last migration has been applied
                # and don't always run until the very end of the migration
                # process.
                break
            if m in u:
                if 'apps' not in state.__dict__:
                    if self.progress_callback:
                        self.progress_callback("render_start")
                    state.apps  # Render all -- performance critical
                    if self.progress_callback:
                        self.progress_callback("render_success")
                state = self.apply_migration(state, m, fake=fake, fake_initial=fake_initial)
                u.remove(m)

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
        u = {e[0] for e in plan}
        # Holds all migration states prior to the migrations being unapplied
        v = {}
        s = self._create_project_state()
        a = {
            self.loader.graph.nodes[k] for k in self.loader.applied_migrations
            if k in self.loader.graph.nodes
        }
        if self.progress_callback:
            self.progress_callback("render_start")
        for m, z in full_plan:
            if not u:
                # We remove every migration that we applied from this set so
                # that we can bail out once the last migration has been applied
                # and don't always run until the very end of the migration
                # process.
                break
            if m in u:
                if 'apps' not in s.__dict__:
                    s.apps  # Render all -- performance critical
                # The state before this migration
                v[m] = s
                # The old state keeps as-is, we continue with the new state
                s = m.mutate_state(s, preserve=True)
                u.remove(m)
            elif m in a:
                # Only mutate the state if the migration is actually applied
                # to make sure the resulting state doesn't include changes
                # from unrelated migrations.
                m.mutate_state(s, preserve=False)
        if self.progress_callback:
            self.progress_callback("render_success")

        for m, z in plan:
            self.unapply_migration(v[m], m, fake=fake)
            a.remove(m)

        # Generate the post migration state by starting from the state before
        # the last migration is unapplied and mutating it to include all the
        # remaining applied migrations.
        q = plan[-1][0]
        s = v[q]
        for n, (m, z) in enumerate(full_plan):
            if m == q:
                for m, z in full_plan[n:]:
                    if m in a:
                        m.mutate_state(s, preserve=False)
                break

        return s

    def apply_migration(self, state, migration, fake=False, fake_initial=False):
        """Run a migration forwards."""
        r = False
        if self.progress_callback:
            self.progress_callback("apply_start", migration, fake)
        if not fake:
            if fake_initial:
                # Test to see if this is an already-applied initial migration
                k, state = self.detect_soft_applied(state, migration)
                if k:
                    fake = True
            if not fake:
                # Alright, do it normally
                with self.connection.schema_editor(atomic=migration.atomic) as w:
                    state = migration.apply(state, w)
                    if not w.deferred_sql:
                        self.record_migration(migration)
                        r = True
        if not r:
            self.record_migration(migration)
        # Report progress
        if self.progress_callback:
            self.progress_callback("apply_success", migration, fake)
        return state

    def record_migration(self, migration):
        # For replacement migrations, record individual statuses
        if migration.replaces:
            for a, b in migration.replaces:
                self.recorder.record_applied(a, b)
        else:
            self.recorder.record_applied(migration.app_label, migration.name)

    def unapply_migration(self, state, migration, fake=False):
        """Run a migration backwards."""
        if self.progress_callback:
            self.progress_callback("unapply_start", migration, fake)
        if not fake:
            with self.connection.schema_editor(atomic=migration.atomic) as schema_editor:
                state = migration.unapply(state, schema_editor)
        # For replacement migrations, also record individual statuses.
        if migration.replaces:
            for app_label, name in migration.replaces:
                self.recorder.record_unapplied(app_label, name)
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
        p = self.recorder.applied_migrations()
        for k, m in self.loader.replacements.items():
            q = all(e in p for e in m.replaces)
            if q and k not in p:
                self.recorder.record_applied(*k)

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
            if any(a == migration.app_label for a, b in migration.dependencies):
                return False, project_state
        elif migration.initial is False:
            # Bail if it's NOT an initial migration
            return False, project_state

        if project_state is None:
            g = self.loader.project_state((migration.app_label, migration.name), at_end=True)
        else:
            g = migration.mutate_state(project_state)
        q = g.apps
        t1 = False
        t2 = False
        c = self.connection.features.ignores_table_name_case
        with self.connection.cursor() as k:
            x = set(self.connection.introspection.table_names(k))
            if c:
                x = {b.casefold() for b in x}
        # Make sure all create model and add field operations are done
        for o in migration.operations:
            if isinstance(o, migrations.CreateModel):
                y = q.get_model(migration.app_label, o.name)
                if y._meta.swapped:
                    # We have to fetch the model to test with from the
                    # main app cache, as it's not a direct dependency.
                    y = global_apps.get_model(y._meta.swapped)
                if should_skip_detecting_model(migration, y):
                    continue
                z = y._meta.db_table
                if c:
                    z = z.casefold()
                if z not in x:
                    return False, project_state
                t1 = True
            elif isinstance(o, migrations.AddField):
                y = q.get_model(migration.app_label, o.model_name)
                if y._meta.swapped:
                    # We have to fetch the model to test with from the
                    # main app cache, as it's not a direct dependency.
                    y = global_apps.get_model(y._meta.swapped)
                if should_skip_detecting_model(migration, y):
                    continue

                u = y._meta.db_table
                f = y._meta.get_field(o.name)

                # Handle implicit many-to-many tables created by AddField.
                if f.many_to_many:
                    w = f.remote_field.through._meta.db_table
                    if c:
                        w = w.casefold()
                    if w not in x:
                        return False, project_state
                    else:
                        t2 = True
                        continue
                with self.connection.cursor() as k:
                    v = self.connection.introspection.get_table_description(k, u)
                for r in v:
                    p = f.column
                    n = r.name
                    if c:
                        n = n.casefold()
                        p = p.casefold()
                    if n == p:
                        t2 = True
                        break
                else:
                    return False, project_state
        # If we get this far and we found at least one CreateModel or AddField migration,
        # the migration is considered implicitly applied.
        return (t1 or t2), g
