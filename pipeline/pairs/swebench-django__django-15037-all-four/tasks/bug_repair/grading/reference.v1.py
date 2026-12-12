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

            for v8 in (options['table'] or sorted(v35.name for v35 in v6 if v35.type in v7)):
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
                        v27, v28 = v9[v19]
                        if not v18.pop('unique', False) and not v18.get('primary_key'):
                            v29 = 'ForeignKey'
                            v30 = v2.introspection.get_primary_key_column(v4, v28)
                            if v30:
                                if v30 != v27:
                                    v18['to_field'] = v27
                        else:
                            v29 = 'OneToOneField'
                        if v28 == v8:
                            v31 = 'self'
                        else:
                            v31 = table2model(v28)
                        if not (v31 in v5):
                            v24 = "%s('%s'" % (v29, v31)
                        else:
                            v24 = '%s(%s' % (v29, v31)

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

                    v32 = '%s = %s%s' % (
                        v21,
                        # Custom fields will have a dotted path
                        '' if '.' in v24 else 'models.',
                        v24,
                    )
                    if v24.startswith(('ForeignKey(', 'OneToOneField(')):
                        v32 += ', models.DO_NOTHING'

                    if v18:
                        if not v32.endswith('('):
                            v32 += ', '
                        v32 += ', '.join('%s=%r' % (k, v) for k, v in v18.items())
                    v32 += ')'
                    if v17:
                        v32 += '  # ' + ' '.join(v17)
                    yield '    %s' % v32
                v33 = any(v36.name == v8 and v36.type == 'v' for v36 in v6)
                v34 = any(v37.name == v8 and v37.type == 'p' for v37 in v6)
                yield from self.get_meta(v8, v10, v15, v33, v34)

    def normalize_col_name(self, col_name, used_column_names, is_relation):
        """
        Modify the column name to make it Python-compatible as a field name
        """
        v38 = {}
        v39 = []

        v40 = col_name.lower()
        if v40 != col_name:
            v39.append('Field name made lowercase.')

        if is_relation:
            if not v40.endswith('_id'):
                v38['db_column'] = col_name
            else:
                v40 = v40[:-3]

        v40, v41 = re.subn(r'\W', '_', v40)
        if v41 > 0:
            v39.append('Field renamed to remove unsuitable characters.')

        if v40.find(LOOKUP_SEP) >= 0:
            while v40.find(LOOKUP_SEP) >= 0:
                v40 = v40.replace(LOOKUP_SEP, '_')
            if col_name.lower().find(LOOKUP_SEP) >= 0:
                # Only add the comment if the double underscore was in the original name
                v39.append("Field renamed because it contained more than one '_' in a row.")

        if v40.startswith('_'):
            v40 = 'field%s' % v40
            v39.append("Field renamed because it started with '_'.")

        if v40.endswith('_'):
            v40 = '%sfield' % v40
            v39.append("Field renamed because it ended with '_'.")

        if keyword.iskeyword(v40):
            v40 += '_field'
            v39.append('Field renamed because it was a Python reserved word.')

        if v40[0].isdigit():
            v40 = 'number_%s' % v40
            v39.append("Field renamed because it wasn't a valid Python identifier.")

        if v40 in used_column_names:
            v42 = 0
            while '%s_%d' % (v40, v42) in used_column_names:
                v42 += 1
            v40 = '%s_%d' % (v40, v42)
            v39.append('Field renamed because of name conflict.')

        if col_name != v40:
            if v39:
                v38['db_column'] = col_name

        return v40, v38, v39

    def get_field_type(self, connection, table_name, row):
        """
        Given the database connection, the table name, and the cursor row
        description, this routine will return the given field type name, as
        well as any additional keyword parameters and notes for the field.
        """
        v43 = {}
        v44 = []

        try:
            v45 = connection.introspection.get_field_type(row.type_code, row)
        except KeyError:
            v45 = 'TextField'
            v44.append('This field type is a guess.')

        # Add max_length for all CharFields.
        if v45 == 'CharField':
            if row.internal_size:
                v43['max_length'] = int(row.internal_size)

        if v45 in {'CharField', 'TextField'}:
            if row.collation:
                v43['db_collation'] = row.collation

        if v45 == 'DecimalField':
            if not row.precision is None and not row.scale is None:
                v43['max_digits'] = row.precision
                v43['decimal_places'] = row.scale
            else:
                v44.append(
                    'max_digits and decimal_places have been guessed, as this '
                    'database handles decimal fields as float')
                v43['max_digits'] = row.precision if row.precision is not None else 10
                v43['decimal_places'] = row.scale if row.scale is not None else 5

        return v45, v43, v44

    def get_meta(self, table_name, constraints, column_to_field_name, is_view, is_partition):
        """
        Return a sequence comprising the lines of code necessary
        to construct the inner Meta class for the model corresponding
        to the given database table name.
        """
        v46 = []
        v47 = False
        for v48 in constraints.values():
            if v48['unique']:
                v49 = v48['columns']
                if None in v49:
                    v47 = True
                v49 = [x for x in v49 if x is not None]
                if len(v49) > 1:
                    v46.append(str(tuple(column_to_field_name[c] for c in v49)))
        if is_view:
            v50 = "  # Created from a view. Don't remove."
        else:
            if not is_partition:
                v50 = ''
            else:
                v50 = "  # Created from a partition. Don't remove."
        v51 = ['']
        if v47:
            v51.append('    # A unique constraint could not be introspected.')
        v51 += [
            '    class Meta:',
            '        managed = False%s' % v50,
            '        db_table = %r' % table_name
        ]
        if v46:
            v52 = '(' + ', '.join(v46) + ',)'
            v51 += ["        unique_together = %s" % v52]
        return v51
