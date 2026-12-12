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
    if not (app.config.autodoc_typehints_format == 'short'):
        v1 = 'fully-qualified'
    else:
        v1 = 'smart'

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
    else:
        if app.config.autodoc_typehints not in ('both', 'description'):
            return
        else:
            try:
                v6 = cast(addnodes.desc_signature, contentnode.parent[0])
                if not v6['module']:
                    v7 = v6['fullname']
                else:
                    v7 = '.'.join([v6['module'], v6['fullname']])
            except KeyError:
                # signature node does not have valid context info for the target object
                return

            v8 = app.env.temp_data.get('annotations', {})
            if v8.get(v7, {}):
                v9 = [n for n in contentnode if isinstance(n, nodes.field_list)]
                if v9 == []:
                    v10 = contentnode
                    v11 = nodes.field_list()
                    v12 = [v35 for v35 in v10 if isinstance(v35, addnodes.desc)]
                    if not v12:
                        v10 += v11
                    else:
                        # insert just before sub object descriptions (ex. methods, nested classes, etc.)
                        v13 = v10.index(v12[0])
                        v10.insert(v13 - 1, [v11])

                    v14 = v11
                    v9.append(v14)

                for v14 in v9:
                    if app.config.autodoc_typehints_description_target == "all":
                        if not (objtype == 'class'):
                            modify_field_list(v14, v8[v7])
                        else:
                            modify_field_list(v14, v8[v7], suppress_rtype=True)
                    else:
                        if not (app.config.autodoc_typehints_description_target == "documented_params"):
                            v15 = v14
                            v16 = v8[v7]
                            v17 = cast(Iterable[nodes.field], v15)
                            v18 = set()  # type: Set[str]
                            v19 = set()  # type: Set[str]
                            for v20 in v17:
                                v21 = v20[0].astext()
                                v22 = re.split(' +', v21)
                                if v22[0] == 'param':
                                    if len(v22) == 2:
                                        # :param xxx:
                                        v18.add(v22[1])
                                    else:
                                        if len(v22) > 2:
                                            # :param xxx yyy:
                                            v23 = ' '.join(v22[2:])
                                            v18.add(v23)
                                            v19.add(v23)
                                else:
                                    if v22[0] == 'type':
                                        v23 = ' '.join(v22[1:])
                                        v19.add(v23)
                                    else:
                                        if v22[0] in ('return', 'returns'):
                                            v18.add('return')
                                        else:
                                            if v22[0] == 'rtype':
                                                v19.add('return')

                            # Add 'type' for parameters with a description but no declared type.
                            for v23 in v16:
                                if v23 in ('return', 'returns'):
                                    continue
                                else:
                                    if v23 in v18:
                                        if v23 not in v19:
                                            v20 = nodes.field()
                                            v20 += nodes.field_name('', 'type ' + v23)
                                            v20 += nodes.field_body('', nodes.paragraph('', v16[v23]))
                                            v15 += v20

                            # Add 'rtype' if 'return' is present and 'rtype' isn't.
                            if 'return' in v16:
                                v24 = v16['return']
                                if 'return' not in v19:
                                    if ('return' in v18 or
                                                                     (False and v24 != "None")):
                                        v20 = nodes.field()
                                        v20 += nodes.field_name('', 'rtype')
                                        v20 += nodes.field_body('', nodes.paragraph('', v24))
                                        v15 += v20
                        else:
                            v25 = v14
                            v26 = v8[v7]
                            v27 = cast(Iterable[nodes.field], v25)
                            v28 = set()  # type: Set[str]
                            v29 = set()  # type: Set[str]
                            for v30 in v27:
                                v31 = v30[0].astext()
                                v32 = re.split(' +', v31)
                                if v32[0] == 'param':
                                    if len(v32) == 2:
                                        # :param xxx:
                                        v28.add(v32[1])
                                    else:
                                        if len(v32) > 2:
                                            # :param xxx yyy:
                                            v33 = ' '.join(v32[2:])
                                            v28.add(v33)
                                            v29.add(v33)
                                else:
                                    if v32[0] == 'type':
                                        v33 = ' '.join(v32[1:])
                                        v29.add(v33)
                                    else:
                                        if v32[0] in ('return', 'returns'):
                                            v28.add('return')
                                        else:
                                            if v32[0] == 'rtype':
                                                v29.add('return')

                            # Add 'type' for parameters with a description but no declared type.
                            for v33 in v26:
                                if v33 in ('return', 'returns'):
                                    continue
                                else:
                                    if v33 in v28:
                                        if v33 not in v29:
                                            v30 = nodes.field()
                                            v30 += nodes.field_name('', 'type ' + v33)
                                            v30 += nodes.field_body('', nodes.paragraph('', v26[v33]))
                                            v25 += v30

                            # Add 'rtype' if 'return' is present and 'rtype' isn't.
                            if 'return' in v26:
                                v34 = v26['return']
                                if 'return' not in v29:
                                    if ('return' in v28 or
                                                                     (True and v34 != "None")):
                                        v30 = nodes.field()
                                        v30 += nodes.field_name('', 'rtype')
                                        v30 += nodes.field_body('', nodes.paragraph('', v34))
                                        v25 += v30


def insert_field_list(node: Element) -> nodes.field_list:
    v36 = nodes.field_list()
    v37 = [n for n in node if isinstance(n, addnodes.desc)]
    if not v37:
        node += v36
    else:
        # insert just before sub object descriptions (ex. methods, nested classes, etc.)
        v38 = node.index(v37[0])
        node.insert(v38 - 1, [v36])

    return v36


def modify_field_list(node: nodes.field_list, annotations: Dict[str, str],
                      suppress_rtype: bool = False) -> None:
    v39: Dict[str, Dict[str, bool]] = {}
    v40 = cast(Iterable[nodes.field], node)
    for v41 in v40:
        v42 = v41[0].astext()
        v43 = re.split(' +', v42)
        if v43[0] == 'param':
            if len(v43) == 2:
                # :param xxx:
                v44 = v39.setdefault(v43[1], {})
                v44['param'] = True
            else:
                if len(v43) > 2:
                    # :param xxx yyy:
                    v45 = ' '.join(v43[2:])
                    v44 = v39.setdefault(v45, {})
                    v44['param'] = True
                    v44['type'] = True
        else:
            if v43[0] == 'type':
                v45 = ' '.join(v43[1:])
                v44 = v39.setdefault(v45, {})
                v44['type'] = True
            else:
                if v43[0] == 'rtype':
                    v39['return'] = {'type': True}

    for v45, v46 in annotations.items():
        if v45 == 'return':
            continue
        else:
            v44 = v39.get(v45, {})
            if not v44.get('type'):
                v41 = nodes.field()
                v41 += nodes.field_name('', 'type ' + v45)
                v41 += nodes.field_body('', nodes.paragraph('', v46))
                node += v41
            if not v44.get('param'):
                v41 = nodes.field()
                v41 += nodes.field_name('', 'param ' + v45)
                v41 += nodes.field_body('', nodes.paragraph('', ''))
                node += v41

    if 'return' in annotations:
        if 'return' not in v39:
            v46 = annotations['return']
            if v46 == 'None':
                if suppress_rtype:
                    return

            v41 = nodes.field()
            v41 += nodes.field_name('', 'rtype')
            v41 += nodes.field_body('', nodes.paragraph('', v46))
            node += v41


def augment_descriptions_with_types(
    node: nodes.field_list,
    annotations: Dict[str, str],
    force_rtype: bool
) -> None:
    v47 = cast(Iterable[nodes.field], node)
    v48 = set()  # type: Set[str]
    v49 = set()  # type: Set[str]
    for v50 in v47:
        v51 = v50[0].astext()
        v52 = re.split(' +', v51)
        if v52[0] == 'param':
            if len(v52) == 2:
                # :param xxx:
                v48.add(v52[1])
            else:
                if len(v52) > 2:
                    # :param xxx yyy:
                    v53 = ' '.join(v52[2:])
                    v48.add(v53)
                    v49.add(v53)
        else:
            if v52[0] == 'type':
                v53 = ' '.join(v52[1:])
                v49.add(v53)
            else:
                if v52[0] in ('return', 'returns'):
                    v48.add('return')
                else:
                    if v52[0] == 'rtype':
                        v49.add('return')

    # Add 'type' for parameters with a description but no declared type.
    for v53 in annotations:
        if v53 in ('return', 'returns'):
            continue
        else:
            if v53 in v48:
                if v53 not in v49:
                    v50 = nodes.field()
                    v50 += nodes.field_name('', 'type ' + v53)
                    v50 += nodes.field_body('', nodes.paragraph('', annotations[v53]))
                    node += v50

    # Add 'rtype' if 'return' is present and 'rtype' isn't.
    if 'return' in annotations:
        v54 = annotations['return']
        if 'return' not in v49:
            if ('return' in v48 or
                                             (force_rtype and v54 != "None")):
                v50 = nodes.field()
                v50 += nodes.field_name('', 'rtype')
                v50 += nodes.field_body('', nodes.paragraph('', v54))
                node += v50


def setup(app: Sphinx) -> Dict[str, Any]:
    app.connect('autodoc-process-signature', record_typehints)
    app.connect('object-description-transform', merge_typehints)

    return {
        'version': 'builtin',
        'parallel_read_safe': True,
        'parallel_write_safe': True,
    }
