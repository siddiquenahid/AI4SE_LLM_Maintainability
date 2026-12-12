import keyword
import re

from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections
from django.db.models.constants import LOOKUP_SEP


class Command(BaseCommand):
    help = "Introspects the database tables in the given database and outputs a Django model module."
    requires_system_checks = []
    stealth_options = ('table_name_filter',)
    db_module = 'django.db'

    def add_arguments(self, parser):
        parser.add_argument(
            'table', nargs='*', type=str,
            help='Selects what tables or views should be introspected.',
        )
        parser.add_argument(
            '--database', default=DEFAULT_DB_ALIAS,
            help='Nominates a database to introspect. Defaults to using the "default" database.',
        )
        parser.add_argument(
            '--include-partitions', action='store_true', help='Also output models for partition tables.',
        )
        parser.add_argument(
            '--include-views', action='store_true', help='Also output models for database views.',
        )

    def handle(self, **options):
        try:
            for s in self.handle_inspection(options):
                self.stdout.write(s)
        except NotImplementedError:
            raise CommandError("Database inspection isn't supported for the currently selected database backend.")

    def handle_inspection(self, options):
        connection = connections[options['database']]
        # 'table_name_filter' is a stealth option
        table_name_filter = options.get('table_name_filter')

        def table2model(table_name):
            return re.sub(r'[^a-zA-Z0-9]', '', table_name.title())

        with connection.cursor() as cursor:
            yield "# This is an auto-generated Django model module."
            yield "# You'll have to do the following manually to clean this up:"
            yield "#   * Rearrange models' order"
            yield "#   * Make sure each model has one field with primary_key=True"
            yield "#   * Make sure each ForeignKey and OneToOneField has `on_delete` set to the desired behavior"
            yield (
                "#   * Remove `managed = False` lines if you wish to allow "
                "Django to create, modify, and delete the table"
            )
            yield "# Feel free to rename the models, but don't rename db_table values or field names."
            yield 'from %s import models' % self.db_module
            known_models = []
            table_info = connection.introspection.get_table_list(cursor)

            # Determine types of tables and/or views to be introspected.
            types = {'t'}
            if options['include_partitions']:
                types.add('p')
            if options['include_views']:
                types.add('v')

            for table_name in (options['table'] or sorted(info.name for info in table_info if info.type in types)):
                if table_name_filter is not None and callable(table_name_filter):
                    if not table_name_filter(table_name):
                        continue
                try:
                    try:
                        relations = connection.introspection.get_relations(cursor, table_name)
                    except NotImplementedError:
                        relations = {}
                    try:
                        constraints = connection.introspection.get_constraints(cursor, table_name)
                    except NotImplementedError:
                        constraints = {}
                    primary_key_column = connection.introspection.get_primary_key_column(cursor, table_name)
                    unique_columns = [
                        c['columns'][0] for c in constraints.values()
                        if c['unique'] and len(c['columns']) == 1
                    ]
                    table_description = connection.introspection.get_table_description(cursor, table_name)
                except Exception as e:
                    yield "# Unable to inspect table '%s'" % table_name
                    yield "# The error was: %s" % e
                    continue

                yield ''
                yield ''
                yield 'class %s(models.Model):' % table2model(table_name)
                known_models.append(table2model(table_name))
                used_column_names = []  # Holds column names used in the table so far
                column_to_field_name = {}  # Maps column names to names of model fields
                for row in table_description:
                    comment_notes = []  # Holds Field notes, to be displayed in a Python comment.
                    extra_params = {}  # Holds Field parameters such as 'db_column'.
                    column_name = row.name
                    is_relation = column_name in relations

                    att_name, params, notes = self.normalize_col_name(
                        column_name, used_column_names, is_relation)
                    extra_params.update(params)
                    comment_notes.extend(notes)

                    used_column_names.append(att_name)
                    column_to_field_name[column_name] = att_name

                    # Add primary_key and unique, if necessary.
                    if column_name == primary_key_column:
                        extra_params['primary_key'] = True
                    elif column_name in unique_columns:
                        extra_params['unique'] = True

                    if is_relation:
                        ref_db_column, ref_db_table = relations[column_name]
                        if extra_params.pop('unique', False) or extra_params.get('primary_key'):
                            rel_type = 'OneToOneField'
                        else:
                            rel_type = 'ForeignKey'
                            ref_pk_column = connection.introspection.get_primary_key_column(cursor, ref_db_table)
                            if ref_pk_column and ref_pk_column != ref_db_column:
                                extra_params['to_field'] = ref_db_column
                        rel_to = (
                            'self' if ref_db_table == table_name
                            else table2model(ref_db_table)
                        )
                        if rel_to in known_models:
                            field_type = '%s(%s' % (rel_type, rel_to)
                        else:
                            field_type = "%s('%s'" % (rel_type, rel_to)
                    else:
                        # Calling `get_field_type` to get the field type string and any
                        # additional parameters and notes.
                        field_type, field_params, field_notes = self.get_field_type(connection, table_name, row)
                        extra_params.update(field_params)
                        comment_notes.extend(field_notes)

                        field_type += '('

                    # Don't output 'id = meta.AutoField(primary_key=True)', because
                    # that's assumed if it doesn't exist.
                    if att_name == 'id' and extra_params == {'primary_key': True}:
                        if field_type == 'AutoField(':
                            continue
                        elif field_type == connection.features.introspected_field_types['AutoField'] + '(':
                            comment_notes.append('AutoField?')

                    # Add 'null' and 'blank', if the 'null_ok' flag was present in the
                    # table description.
                    if row.null_ok:  # If it's NULL...
                        extra_params['blank'] = True
                        extra_params['null'] = True

                    field_desc = '%s = %s%s' % (
                        att_name,
                        # Custom fields will have a dotted path
                        '' if '.' in field_type else 'models.',
                        field_type,
                    )
                    if field_type.startswith(('ForeignKey(', 'OneToOneField(')):
                        field_desc += ', models.DO_NOTHING'

                    if extra_params:
                        if not field_desc.endswith('('):
                            field_desc += ', '
                        field_desc += ', '.join('%s=%r' % (k, v) for k, v in extra_params.items())
                    field_desc += ')'
                    if comment_notes:
                        field_desc += '  # ' + ' '.join(comment_notes)
                    yield '    %s' % field_desc
                is_view = any(info.name == table_name and info.type == 'v' for info in table_info)
                is_partition = any(info.name == table_name and info.type == 'p' for info in table_info)
                yield from self.get_meta(table_name, constraints, column_to_field_name, is_view, is_partition)

    def normalize_col_name(self, col_name, used_column_names, is_relation):
        """
        Modify the column name to make it Python-compatible as a field name
        """
        fp = {}
        fn = []

        t = col_name.lower()
        if t != col_name:
            fn.append('Field name made lowercase.')

        if is_relation:
            if not t.endswith('_id'):
                fp['db_column'] = col_name
            else:
                t = t[:-3]

        t, k = re.subn(r'\W', '_', t)
        if k > 0:
            fn.append('Field renamed to remove unsuitable characters.')

        if t.find(LOOKUP_SEP) >= 0:
            while t.find(LOOKUP_SEP) >= 0:
                t = t.replace(LOOKUP_SEP, '_')
            if col_name.lower().find(LOOKUP_SEP) >= 0:
                # Only add the comment if the double underscore was in the original name
                fn.append("Field renamed because it contained more than one '_' in a row.")

        if t.startswith('_'):
            t = 'field%s' % t
            fn.append("Field renamed because it started with '_'.")

        if t.endswith('_'):
            t = '%sfield' % t
            fn.append("Field renamed because it ended with '_'.")

        if keyword.iskeyword(t):
            t += '_field'
            fn.append('Field renamed because it was a Python reserved word.')

        if t[0].isdigit():
            t = 'number_%s' % t
            fn.append("Field renamed because it wasn't a valid Python identifier.")

        if t in used_column_names:
            n = 0
            while '%s_%d' % (t, n) in used_column_names:
                n += 1
            t = '%s_%d' % (t, n)
            fn.append('Field renamed because of name conflict.')

        if col_name != t:
            if fn:
                fp['db_column'] = col_name

        return t, fp, fn

    def get_field_type(self, connection, table_name, row):
        """
        Given the database connection, the table name, and the cursor row
        description, this routine will return the given field type name, as
        well as any additional keyword parameters and notes for the field.
        """
        fp = {}
        fn = []

        try:
            ft = connection.introspection.get_field_type(row.type_code, row)
        except KeyError:
            ft = 'TextField'
            fn.append('This field type is a guess.')

        # Add max_length for all CharFields.
        if ft == 'CharField':
            if row.internal_size:
                fp['max_length'] = int(row.internal_size)

        if ft in {'CharField', 'TextField'}:
            if row.collation:
                fp['db_collation'] = row.collation

        if ft == 'DecimalField':
            if row.precision is None or row.scale is None:
                fn.append(
                    'max_digits and decimal_places have been guessed, as this '
                    'database handles decimal fields as float')
                if row.precision is not None:
                    fp['max_digits'] = row.precision
                else:
                    fp['max_digits'] = 10
                if row.scale is not None:
                    fp['decimal_places'] = row.scale
                else:
                    fp['decimal_places'] = 5
            else:
                fp['max_digits'] = row.precision
                fp['decimal_places'] = row.scale

        return ft, fp, fn

    def get_meta(self, table_name, constraints, column_to_field_name, is_view, is_partition):
        """
        Return a sequence comprising the lines of code necessary
        to construct the inner Meta class for the model corresponding
        to the given database table name.
        """
        ut = []
        hu = False
        for p in constraints.values():
            if p['unique']:
                cs = p['columns']
                if None in cs:
                    hu = True
                cs = [v for v in cs if v is not None]
                if len(cs) > 1:
                    ut.append(str(tuple(column_to_field_name[w] for w in cs)))
        if is_view:
            mc = "  # Created from a view. Don't remove."
        else:
            if is_partition:
                mc = "  # Created from a partition. Don't remove."
            else:
                mc = ''
        m = ['']
        if hu:
            m.append('    # A unique constraint could not be introspected.')
        m += [
            '    class Meta:',
            '        managed = False%s' % mc,
            '        db_table = %r' % table_name
        ]
        if ut:
            tp = '(' + ', '.join(ut) + ',)'
            m += ["        unique_together = %s" % tp]
        return m
