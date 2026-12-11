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
        obj = connections[options['database']]
        # 'table_name_filter' is a stealth option
        val = options.get('table_name_filter')

        def table2model(table_name):
            return re.sub(r'[^a-zA-Z0-9]', '', table_name.title())

        with obj.cursor() as x:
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
            lst = []
            data = obj.introspection.get_table_list(x)

            # Determine types of tables and/or views to be introspected.
            t1 = {'t'}
            if options['include_partitions']:
                t1.add('p')
            if options['include_views']:
                t1.add('v')

            for n in (options['table'] or sorted(w.name for w in data if w.type in t1)):
                if val is not None and callable(val):
                    if not val(n):
                        continue
                try:
                    try:
                        res = obj.introspection.get_relations(x, n)
                    except NotImplementedError:
                        res = {}
                    try:
                        tmp = obj.introspection.get_constraints(x, n)
                    except NotImplementedError:
                        tmp = {}
                    key = obj.introspection.get_primary_key_column(x, n)
                    uniq = [
                        z['columns'][0] for z in tmp.values()
                        if z['unique'] and len(z['columns']) == 1
                    ]
                    d = obj.introspection.get_table_description(x, n)
                except Exception as ex:
                    yield "# Unable to inspect table '%s'" % n
                    yield "# The error was: %s" % ex
                    continue

                yield ''
                yield ''
                yield 'class %s(models.Model):' % table2model(n)
                lst.append(table2model(n))
                u = []  # Holds column names used in the table so far
                mp = {}  # Maps column names to names of model fields
                for item in d:
                    t2 = []  # Holds Field notes, to be displayed in a Python comment.
                    p = {}  # Holds Field parameters such as 'db_column'.
                    a = item.name
                    flag = a in res

                    nm, kw, nt = self.normalize_col_name(
                        a, u, flag)
                    p.update(kw)
                    t2.extend(nt)

                    u.append(nm)
                    mp[a] = nm

                    # Add primary_key and unique, if necessary.
                    if a == key:
                        p['primary_key'] = True
                    elif a in uniq:
                        p['unique'] = True

                    if flag:
                        if p.pop('unique', False) or p.get('primary_key'):
                            rt = 'OneToOneField'
                        else:
                            rt = 'ForeignKey'
                        ref = (
                            "self" if res[a][1] == n
                            else table2model(res[a][1])
                        )
                        if ref in lst:
                            ft = '%s(%s' % (rt, ref)
                        else:
                            ft = "%s('%s'" % (rt, ref)
                    else:
                        # Calling `get_field_type` to get the field type string and any
                        # additional parameters and notes.
                        ft, fp, fv = self.get_field_type(obj, n, item)
                        p.update(fp)
                        t2.extend(fv)

                        ft += '('

                    # Don't output 'id = meta.AutoField(primary_key=True)', because
                    # that's assumed if it doesn't exist.
                    if nm == 'id' and p == {'primary_key': True}:
                        if ft == 'AutoField(':
                            continue
                        elif ft == obj.features.introspected_field_types['AutoField'] + '(':
                            t2.append('AutoField?')

                    # Add 'null' and 'blank', if the 'null_ok' flag was present in the
                    # table description.
                    if item.null_ok:  # If it's NULL...
                        p['blank'] = True
                        p['null'] = True

                    txt = '%s = %s%s' % (
                        nm,
                        # Custom fields will have a dotted path
                        '' if '.' in ft else 'models.',
                        ft,
                    )
                    if ft.startswith(('ForeignKey(', 'OneToOneField(')):
                        txt += ', models.DO_NOTHING'

                    if p:
                        if not txt.endswith('('):
                            txt += ', '
                        txt += ', '.join('%s=%r' % (i, j) for i, j in p.items())
                    txt += ')'
                    if t2:
                        txt += '  # ' + ' '.join(t2)
                    yield '    %s' % txt
                f1 = any(w.name == n and w.type == 'v' for w in data)
                f2 = any(w.name == n and w.type == 'p' for w in data)
                yield from self.get_meta(n, tmp, mp, f1, f2)

    def normalize_col_name(self, col_name, used_column_names, is_relation):
        """
        Modify the column name to make it Python-compatible as a field name
        """
        pr = {}
        sv = []

        r = col_name.lower()
        if r != col_name:
            sv.append('Field name made lowercase.')

        if is_relation:
            if r.endswith('_id'):
                r = r[:-3]
            else:
                pr['db_column'] = col_name

        r, c = re.subn(r'\W', '_', r)
        if c > 0:
            sv.append('Field renamed to remove unsuitable characters.')

        if r.find(LOOKUP_SEP) >= 0:
            while r.find(LOOKUP_SEP) >= 0:
                r = r.replace(LOOKUP_SEP, '_')
            if col_name.lower().find(LOOKUP_SEP) >= 0:
                # Only add the comment if the double underscore was in the original name
                sv.append("Field renamed because it contained more than one '_' in a row.")

        if r.startswith('_'):
            r = 'field%s' % r
            sv.append("Field renamed because it started with '_'.")

        if r.endswith('_'):
            r = '%sfield' % r
            sv.append("Field renamed because it ended with '_'.")

        if keyword.iskeyword(r):
            r += '_field'
            sv.append('Field renamed because it was a Python reserved word.')

        if r[0].isdigit():
            r = 'number_%s' % r
            sv.append("Field renamed because it wasn't a valid Python identifier.")

        if r in used_column_names:
            i = 0
            while '%s_%d' % (r, i) in used_column_names:
                i += 1
            r = '%s_%d' % (r, i)
            sv.append('Field renamed because of name conflict.')

        if col_name != r and sv:
            pr['db_column'] = col_name

        return r, pr, sv

    def get_field_type(self, connection, table_name, row):
        """
        Given the database connection, the table name, and the cursor row
        description, this routine will return the given field type name, as
        well as any additional keyword parameters and notes for the field.
        """
        kv = {}
        nt = []

        try:
            ft = connection.introspection.get_field_type(row.type_code, row)
        except KeyError:
            ft = 'TextField'
            nt.append('This field type is a guess.')

        # Add max_length for all CharFields.
        if ft == 'CharField' and row.internal_size:
            kv['max_length'] = int(row.internal_size)

        if ft in {'CharField', 'TextField'} and row.collation:
            kv['db_collation'] = row.collation

        if ft == 'DecimalField':
            if row.precision is None or row.scale is None:
                nt.append(
                    'max_digits and decimal_places have been guessed, as this '
                    'database handles decimal fields as float')
                kv['max_digits'] = row.precision if row.precision is not None else 10
                kv['decimal_places'] = row.scale if row.scale is not None else 5
            else:
                kv['max_digits'] = row.precision
                kv['decimal_places'] = row.scale

        return ft, kv, nt

    def get_meta(self, table_name, constraints, column_to_field_name, is_view, is_partition):
        """
        Return a sequence comprising the lines of code necessary
        to construct the inner Meta class for the model corresponding
        to the given database table name.
        """
        ut = []
        hu = False
        for pm in constraints.values():
            if pm['unique']:
                cl = pm['columns']
                if None in cl:
                    hu = True
                cl = [q for q in cl if q is not None]
                if len(cl) > 1:
                    ut.append(str(tuple(column_to_field_name[g] for g in cl)))
        if is_view:
            mc = "  # Created from a view. Don't remove."
        elif is_partition:
            mc = "  # Created from a partition. Don't remove."
        else:
            mc = ''
        mt = ['']
        if hu:
            mt.append('    # A unique constraint could not be introspected.')
        mt += [
            '    class Meta:',
            '        managed = False%s' % mc,
            '        db_table = %r' % table_name
        ]
        if ut:
            tp = '(' + ', '.join(ut) + ',)'
            mt += ["        unique_together = %s" % tp]
        return mt

)
