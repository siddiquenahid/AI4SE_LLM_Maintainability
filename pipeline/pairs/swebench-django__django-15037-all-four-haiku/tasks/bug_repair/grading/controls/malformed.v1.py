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
        conn = connections[options['database']]
        # 'table_name_filter' is a stealth option
        flt = options.get('table_name_filter')

        def table2model(table_name):
            return re.sub(r'[^a-zA-Z0-9]', '', table_name.title())

        with conn.cursor() as cur:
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
            seen = []
            tl = conn.introspection.get_table_list(cur)

            # Determine types of tables and/or views to be introspected.
            tp = {'t'}
            if options['include_partitions']:
                tp.add('p')
            if options['include_views']:
                tp.add('v')

            for tn in (options['table'] or sorted(i.name for i in tl if i.type in tp)):
                if flt is not None:
                    if callable(flt):
                        if not flt(tn):
                            continue
                try:
                    try:
                        rel = conn.introspection.get_relations(cur, tn)
                    except NotImplementedError:
                        rel = {}
                    try:
                        cons = conn.introspection.get_constraints(cur, tn)
                    except NotImplementedError:
                        cons = {}
                    pk = conn.introspection.get_primary_key_column(cur, tn)
                    uq = [
                        x['columns'][0] for x in cons.values()
                        if x['unique'] and len(x['columns']) == 1
                    ]
                    dsc = conn.introspection.get_table_description(cur, tn)
                except Exception as err:
                    yield "# Unable to inspect table '%s'" % tn
                    yield "# The error was: %s" % err
                    continue

                yield ''
                yield ''
                yield 'class %s(models.Model):' % table2model(tn)
                seen.append(table2model(tn))
                used = []  # Holds column names used in the table so far
                cmap = {}  # Maps column names to names of model fields
                for r in dsc:
                    cn = []  # Holds Field notes, to be displayed in a Python comment.
                    ep = {}  # Holds Field parameters such as 'db_column'.
                    col = r.name
                    flag = col in rel

                    nm, p, nt = self.normalize_col_name(
                        col, used, flag)
                    ep.update(p)
                    cn.extend(nt)

                    used.append(nm)
                    cmap[col] = nm

                    # Add primary_key and unique, if necessary.
                    if col == pk:
                        ep['primary_key'] = True
                    else:
                        if col in uq:
                            ep['unique'] = True

                    if flag:
                        if ep.pop('unique', False) or ep.get('primary_key'):
                            rt = 'OneToOneField'
                        else:
                            rt = 'ForeignKey'
                        if rel[col][1] == tn:
                            rto = "self"
                        else:
                            rto = table2model(rel[col][1])
                        if rto not in seen:
                            ft = "%s('%s'" % (rt, rto)
                        else:
                            ft = '%s(%s' % (rt, rto)
                    else:
                        # Calling `get_field_type` to get the field type string and any
                        # additional parameters and notes.
                        ft, fp, fn = self.get_field_type(conn, tn, r)
                        ep.update(fp)
                        cn.extend(fn)

                        ft += '('

                    # Don't output 'id = meta.AutoField(primary_key=True)', because
                    # that's assumed if it doesn't exist.
                    if nm == 'id':
                        if ep == {'primary_key': True}:
                            if ft == 'AutoField(':
                                continue
                            else:
                                if ft == conn.features.introspected_field_types['AutoField'] + '(':
                                    cn.append('AutoField?')

                    # Add 'null' and 'blank', if the 'null_ok' flag was present in the
                    # table description.
                    if r.null_ok:  # If it's NULL...
                        ep['blank'] = True
                        ep['null'] = True

                    fd = '%s = %s%s' % (
                        nm,
                        # Custom fields will have a dotted path
                        '' if '.' in ft else 'models.',
                        ft,
                    )
                    if ft.startswith(('ForeignKey(', 'OneToOneField(')):
                        fd += ', models.DO_NOTHING'

                    if ep:
                        if not fd.endswith('('):
                            fd += ', '
                        fd += ', '.join('%s=%r' % (a, b) for a, b in ep.items())
                    fd += ')'
                    if cn:
                        fd += '  # ' + ' '.join(cn)
                    yield '    %s' % fd
                iv = any(i.name == tn and i.type == 'v' for i in tl)
                ip = any(i.name == tn and i.type == 'p' for i in tl)
                yield from self.get_meta(tn, cons, cmap, iv, ip)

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

)
