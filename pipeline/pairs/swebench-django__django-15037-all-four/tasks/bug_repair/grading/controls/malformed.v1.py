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
            for v1 in self.handle_inspection(options):
                self.stdout.write(v1)
        except NotImplementedError:
            raise CommandError("Database inspection isn't supported for the currently selected database backend.")

    def handle_inspection(self, options):
        v2 = connections[options['database']]
        # 'table_name_filter' is a stealth option
        v3 = options.get('table_name_filter')

        def table2model(table_name):
            return re.sub(r'[^a-zA-Z0-9]', '', table_name.title())

        with v2.cursor() as v4:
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
            v5 = []
            v6 = v2.introspection.get_table_list(v4)

            # Determine types of tables and/or views to be introspected.
            v7 = {'t'}
            if options['include_partitions']:
                v7.add('p')
            if options['include_views']:
                v7.add('v')

            for v8 in (options['table'] or sorted(v32.name for v32 in v6 if v32.type in v7)):
                if v3 is not None:
                    if callable(v3):
                        if not v3(v8):
                            continue
                try:
                    try:
                        v9 = v2.introspection.get_relations(v4, v8)
                    except NotImplementedError:
                        v9 = {}
                    try:
                        v10 = v2.introspection.get_constraints(v4, v8)
                    except NotImplementedError:
                        v10 = {}
                    v11 = v2.introspection.get_primary_key_column(v4, v8)
                    v12 = [
                        c['columns'][0] for c in v10.values()
                        if c['unique'] and len(c['columns']) == 1
                    ]
                    v13 = v2.introspection.get_table_description(v4, v8)
                except Exception as e:
                    yield "# Unable to inspect table '%s'" % v8
                    yield "# The error was: %s" % e
                    continue

                yield ''
                yield ''
                yield 'class %s(models.Model):' % table2model(v8)
                v5.append(table2model(v8))
                v14 = []  # Holds column names used in the table so far
                v15 = {}  # Maps column names to names of model fields
                for v16 in v13:
                    v17 = []  # Holds Field notes, to be displayed in a Python comment.
                    v18 = {}  # Holds Field parameters such as 'db_column'.
                    v19 = v16.name
                    v20 = v19 in v9

                    v21, v22, v23 = self.normalize_col_name(
                        v19, v14, v20)
                    v18.update(v22)
                    v17.extend(v23)

                    v14.append(v21)
                    v15[v19] = v21

                    # Add primary_key and unique, if necessary.
                    if v19 == v11:
                        v18['primary_key'] = True
                    else:
                        if v19 in v12:
                            v18['unique'] = True

                    if not v20:
                        # Calling `get_field_type` to get the field type string and any
                        # additional parameters and notes.
                        v24, v25, v26 = self.get_field_type(v2, v8, v16)
                        v18.update(v25)
                        v17.extend(v26)

                        v24 += '('
                    else:
                        if not v18.pop('unique', False) and not v18.get('primary_key'):
                            v27 = 'ForeignKey'
                        else:
                            v27 = 'OneToOneField'
                        if v9[v19][1] == v8:
                            v28 = "self"
                        else:
                            v28 = table2model(v9[v19][1])
                        if not (v28 in v5):
                            v24 = "%s('%s'" % (v27, v28)
                        else:
                            v24 = '%s(%s' % (v27, v28)

                    # Don't output 'id = meta.AutoField(primary_key=True)', because
                    # that's assumed if it doesn't exist.
                    if v21 == 'id':
                        if v18 == {'primary_key': True}:
                            if v24 == 'AutoField(':
                                continue
                            else:
                                if v24 == v2.features.introspected_field_types['AutoField'] + '(':
                                    v17.append('AutoField?')

                    # Add 'null' and 'blank', if the 'null_ok' flag was present in the
                    # table description.
                    if v16.null_ok:  # If it's NULL...
                        v18['blank'] = True
                        v18['null'] = True

                    v29 = '%s = %s%s' % (
                        v21,
                        # Custom fields will have a dotted path
                        '' if '.' in v24 else 'models.',
                        v24,
                    )
                    if v24.startswith(('ForeignKey(', 'OneToOneField(')):
                        v29 += ', models.DO_NOTHING'

                    if v18:
                        if not v29.endswith('('):
                            v29 += ', '
                        v29 += ', '.join('%s=%r' % (k, v) for k, v in v18.items())
                    v29 += ')'
                    if v17:
                        v29 += '  # ' + ' '.join(v17)
                    yield '    %s' % v29
                v30 = any(v33.name == v8 and v33.type == 'v' for v33 in v6)
                v31 = any(v34.name == v8 and v34.type == 'p' for v34 in v6)
                yield from self.get_meta(v8, v10, v15, v30, v31)

    def normalize_col_name(self, col_name, used_column_names, is_relation):
        """
        Modify the column name to make it Python-compatible as a field name
        """
        v35 = {}
        v36 = []

        v37 = col_name.lower()
        if v37 != col_name:
            v36.append('Field name made lowercase.')

        if is_relation:
            if not v37.endswith('_id'):
                v35['db_column'] = col_name
            else:
                v37 = v37[:-3]

        v37, v38 = re.subn(r'\W', '_', v37)
        if v38 > 0:
            v36.append('Field renamed to remove unsuitable characters.')

        if v37.find(LOOKUP_SEP) >= 0:
            while v37.find(LOOKUP_SEP) >= 0:
                v37 = v37.replace(LOOKUP_SEP, '_')
            if col_name.lower().find(LOOKUP_SEP) >= 0:
                # Only add the comment if the double underscore was in the original name
                v36.append("Field renamed because it contained more than one '_' in a row.")

        if v37.startswith('_'):
            v37 = 'field%s' % v37
            v36.append("Field renamed because it started with '_'.")

        if v37.endswith('_'):
            v37 = '%sfield' % v37
            v36.append("Field renamed because it ended with '_'.")

        if keyword.iskeyword(v37):
            v37 += '_field'
            v36.append('Field renamed because it was a Python reserved word.')

        if v37[0].isdigit():
            v37 = 'number_%s' % v37
            v36.append("Field renamed because it wasn't a valid Python identifier.")

        if v37 in used_column_names:
            v39 = 0
            while '%s_%d' % (v37, v39) in used_column_names:
                v39 += 1
            v37 = '%s_%d' % (v37, v39)
            v36.append('Field renamed because of name conflict.')

        if col_name != v37:
            if v36:
                v35['db_column'] = col_name

        return v37, v35, v36

    def get_field_type(self, connection, table_name, row):
        """
        Given the database connection, the table name, and the cursor row
        description, this routine will return the given field type name, as
        well as any additional keyword parameters and notes for the field.
        """
        v40 = {}
        v41 = []

        try:
            v42 = connection.introspection.get_field_type(row.type_code, row)
        except KeyError:
            v42 = 'TextField'
            v41.append('This field type is a guess.')

        # Add max_length for all CharFields.
        if v42 == 'CharField':
            if row.internal_size:
                v40['max_length'] = int(row.internal_size)

        if v42 in {'CharField', 'TextField'}:
            if row.collation:
                v40['db_collation'] = row.collation

        if v42 == 'DecimalField':
            if not row.precision is None and not row.scale is None:
                v40['max_digits'] = row.precision
                v40['decimal_places'] = row.scale
            else:
                v41.append(
                    'max_digits and decimal_places have been guessed, as this '
                    'database handles decimal fields as float')
                v40['max_digits'] = row.precision if row.precision is not None else 10
                v40['decimal_places'] = row.scale if row.scale is not None else 5

        return v42, v40, v41

    def get_meta(self, table_name, constraints, column_to_field_name, is_view, is_partition):
        """
        Return a sequence comprising the lines of code necessary
        to construct the inner Meta class for the model corresponding
        to the given database table name.
        """
        v43 = []
        v44 = False
        for v45 in constraints.values():
            if v45['unique']:
                v46 = v45['columns']
                if None in v46:
                    v44 = True
                v46 = [x for x in v46 if x is not None]
                if len(v46) > 1:
                    v43.append(str(tuple(column_to_field_name[c] for c in v46)))
        if is_view:
            v47 = "  # Created from a view. Don't remove."
        else:
            if not is_partition:
                v47 = ''
            else:
                v47 = "  # Created from a partition. Don't remove."
        v48 = ['']
        if v44:
            v48.append('    # A unique constraint could not be introspected.')
        v48 += [
            '    class Meta:',
            '        managed = False%s' % v47,
            '        db_table = %r' % table_name
        ]
        if v43:
            v49 = '(' + ', '.join(v43) + ',)'
            v48 += ["        unique_together = %s" % v49]
        return v48

)
