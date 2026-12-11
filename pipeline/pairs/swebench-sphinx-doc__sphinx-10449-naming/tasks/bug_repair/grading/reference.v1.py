"""Generating content for autodoc using typehints"""

import re
from collections import OrderedDict
from typing import Any, Dict, Iterable, Set, cast

from docutils import nodes
from docutils.nodes import Element

from sphinx import addnodes
from sphinx.application import Sphinx
from sphinx.util import inspect, typing


def record_typehints(app: Sphinx, objtype: str, name: str, obj: Any,
                     options: Dict, args: str, retann: str) -> None:
    """Record type hints to env object."""
    if app.config.autodoc_typehints_format == 'short':
        v1 = 'smart'
    else:
        v1 = 'fully-qualified'

    try:
        if callable(obj):
            v2 = app.env.temp_data.setdefault('annotations', {})
            v3 = v2.setdefault(name, OrderedDict())
            v4 = inspect.signature(obj, type_aliases=app.config.autodoc_type_aliases)
            for v5 in v4.parameters.values():
                if v5.annotation is not v5.empty:
                    v3[v5.name] = typing.stringify(v5.annotation, v1)
            if v4.return_annotation is not v4.empty:
                v3['return'] = typing.stringify(v4.return_annotation, v1)
    except (TypeError, ValueError):
        pass


def merge_typehints(app: Sphinx, domain: str, objtype: str, contentnode: Element) -> None:
    if domain != 'py':
        return
    if app.config.autodoc_typehints not in ('both', 'description'):
        return

    try:
        v6 = cast(addnodes.desc_signature, contentnode.parent[0])
        if v6['module']:
            v7 = '.'.join([v6['module'], v6['fullname']])
        else:
            v7 = v6['fullname']
    except KeyError:
        # signature node does not have valid context info for the target object
        return

    v8 = app.env.temp_data.get('annotations', {})
    if v8.get(v7, {}):
        v9 = [n for n in contentnode if isinstance(n, nodes.field_list)]
        if v9 == []:
            v10 = insert_field_list(contentnode)
            v9.append(v10)

        for v10 in v9:
            if app.config.autodoc_typehints_description_target == "all":
                if objtype == 'class':
                    modify_field_list(v10, v8[v7], suppress_rtype=True)
                else:
                    modify_field_list(v10, v8[v7])
            elif app.config.autodoc_typehints_description_target == "documented_params":
                augment_descriptions_with_types(
                    v10, v8[v7], force_rtype=True
                )
            else:
                augment_descriptions_with_types(
                    v10, v8[v7], force_rtype=False
                )


def insert_field_list(node: Element) -> nodes.field_list:
    v11 = nodes.field_list()
    v12 = [n for n in node if isinstance(n, addnodes.desc)]
    if v12:
        # insert just before sub object descriptions (ex. methods, nested classes, etc.)
        v13 = node.index(v12[0])
        node.insert(v13 - 1, [v11])
    else:
        node += v11

    return v11


def modify_field_list(node: nodes.field_list, annotations: Dict[str, str],
                      suppress_rtype: bool = False) -> None:
    v14: Dict[str, Dict[str, bool]] = {}
    v15 = cast(Iterable[nodes.field], node)
    for v16 in v15:
        v17 = v16[0].astext()
        v18 = re.split(' +', v17)
        if v18[0] == 'param':
            if len(v18) == 2:
                # :param xxx:
                v19 = v14.setdefault(v18[1], {})
                v19['param'] = True
            elif len(v18) > 2:
                # :param xxx yyy:
                v20 = ' '.join(v18[2:])
                v19 = v14.setdefault(v20, {})
                v19['param'] = True
                v19['type'] = True
        elif v18[0] == 'type':
            v20 = ' '.join(v18[1:])
            v19 = v14.setdefault(v20, {})
            v19['type'] = True
        elif v18[0] == 'rtype':
            v14['return'] = {'type': True}

    for v20, v21 in annotations.items():
        if v20 == 'return':
            continue

        v19 = v14.get(v20, {})
        if not v19.get('type'):
            v16 = nodes.field()
            v16 += nodes.field_name('', 'type ' + v20)
            v16 += nodes.field_body('', nodes.paragraph('', v21))
            node += v16
        if not v19.get('param'):
            v16 = nodes.field()
            v16 += nodes.field_name('', 'param ' + v20)
            v16 += nodes.field_body('', nodes.paragraph('', ''))
            node += v16

    if 'return' in annotations and 'return' not in v14:
        v21 = annotations['return']
        if v21 == 'None' and suppress_rtype:
            return

        v16 = nodes.field()
        v16 += nodes.field_name('', 'rtype')
        v16 += nodes.field_body('', nodes.paragraph('', v21))
        node += v16


def augment_descriptions_with_types(
    node: nodes.field_list,
    annotations: Dict[str, str],
    force_rtype: bool
) -> None:
    v22 = cast(Iterable[nodes.field], node)
    v23 = set()  # type: Set[str]
    v24 = set()  # type: Set[str]
    for v25 in v22:
        v26 = v25[0].astext()
        v27 = re.split(' +', v26)
        if v27[0] == 'param':
            if len(v27) == 2:
                # :param xxx:
                v23.add(v27[1])
            elif len(v27) > 2:
                # :param xxx yyy:
                v28 = ' '.join(v27[2:])
                v23.add(v28)
                v24.add(v28)
        elif v27[0] == 'type':
            v28 = ' '.join(v27[1:])
            v24.add(v28)
        elif v27[0] in ('return', 'returns'):
            v23.add('return')
        elif v27[0] == 'rtype':
            v24.add('return')

    # Add 'type' for parameters with a description but no declared type.
    for v28 in annotations:
        if v28 in ('return', 'returns'):
            continue
        if v28 in v23 and v28 not in v24:
            v25 = nodes.field()
            v25 += nodes.field_name('', 'type ' + v28)
            v25 += nodes.field_body('', nodes.paragraph('', annotations[v28]))
            node += v25

    # Add 'rtype' if 'return' is present and 'rtype' isn't.
    if 'return' in annotations:
        v29 = annotations['return']
        if 'return' not in v24 and ('return' in v23 or
                                         (force_rtype and v29 != "None")):
            v25 = nodes.field()
            v25 += nodes.field_name('', 'rtype')
            v25 += nodes.field_body('', nodes.paragraph('', v29))
            node += v25


def setup(app: Sphinx) -> Dict[str, Any]:
    app.connect('autodoc-process-signature', record_typehints)
    app.connect('object-description-transform', merge_typehints)

    return {
        'version': 'builtin',
        'parallel_read_safe': True,
        'parallel_write_safe': True,
    }
