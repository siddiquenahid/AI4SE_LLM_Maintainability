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
                    v12 = [v45 for v45 in v10 if isinstance(v45, addnodes.desc)]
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
                        v15 = v14
                        v16 = v8[v7]
                        v17: Dict[str, Dict[str, bool]] = {}
                        v18 = cast(Iterable[nodes.field], v15)
                        for v19 in v18:
                            v20 = v19[0].astext()
                            v21 = re.split(' +', v20)
                            if v21[0] == 'param':
                                if len(v21) == 2:
                                    # :param xxx:
                                    v22 = v17.setdefault(v21[1], {})
                                    v22['param'] = True
                                else:
                                    if len(v21) > 2:
                                        # :param xxx yyy:
                                        v23 = ' '.join(v21[2:])
                                        v22 = v17.setdefault(v23, {})
                                        v22['param'] = True
                                        v22['type'] = True
                            else:
                                if v21[0] == 'type':
                                    v23 = ' '.join(v21[1:])
                                    v22 = v17.setdefault(v23, {})
                                    v22['type'] = True
                                else:
                                    if v21[0] == 'rtype':
                                        v17['return'] = {'type': True}

                        for v23, v24 in v16.items():
                            if v23 == 'return':
                                continue
                            else:
                                v22 = v17.get(v23, {})
                                if not v22.get('type'):
                                    v19 = nodes.field()
                                    v19 += nodes.field_name('', 'type ' + v23)
                                    v19 += nodes.field_body('', nodes.paragraph('', v24))
                                    v15 += v19
                                if not v22.get('param'):
                                    v19 = nodes.field()
                                    v19 += nodes.field_name('', 'param ' + v23)
                                    v19 += nodes.field_body('', nodes.paragraph('', ''))
                                    v15 += v19

                        if 'return' in v16:
                            if 'return' not in v17:
                                v19 = nodes.field()
                                v19 += nodes.field_name('', 'rtype')
                                v19 += nodes.field_body('', nodes.paragraph('', v24))
                                v15 += v19
                    else:
                        if not (app.config.autodoc_typehints_description_target == "documented_params"):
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
                                                                     (False and v34 != "None")):
                                        v30 = nodes.field()
                                        v30 += nodes.field_name('', 'rtype')
                                        v30 += nodes.field_body('', nodes.paragraph('', v34))
                                        v25 += v30
                        else:
                            v35 = v14
                            v36 = v8[v7]
                            v37 = cast(Iterable[nodes.field], v35)
                            v38 = set()  # type: Set[str]
                            v39 = set()  # type: Set[str]
                            for v40 in v37:
                                v41 = v40[0].astext()
                                v42 = re.split(' +', v41)
                                if v42[0] == 'param':
                                    if len(v42) == 2:
                                        # :param xxx:
                                        v38.add(v42[1])
                                    else:
                                        if len(v42) > 2:
                                            # :param xxx yyy:
                                            v43 = ' '.join(v42[2:])
                                            v38.add(v43)
                                            v39.add(v43)
                                else:
                                    if v42[0] == 'type':
                                        v43 = ' '.join(v42[1:])
                                        v39.add(v43)
                                    else:
                                        if v42[0] in ('return', 'returns'):
                                            v38.add('return')
                                        else:
                                            if v42[0] == 'rtype':
                                                v39.add('return')

                            # Add 'type' for parameters with a description but no declared type.
                            for v43 in v36:
                                if v43 in ('return', 'returns'):
                                    continue
                                else:
                                    if v43 in v38:
                                        if v43 not in v39:
                                            v40 = nodes.field()
                                            v40 += nodes.field_name('', 'type ' + v43)
                                            v40 += nodes.field_body('', nodes.paragraph('', v36[v43]))
                                            v35 += v40

                            # Add 'rtype' if 'return' is present and 'rtype' isn't.
                            if 'return' in v36:
                                v44 = v36['return']
                                if 'return' not in v39:
                                    if ('return' in v38 or
                                                                     (True and v44 != "None")):
                                        v40 = nodes.field()
                                        v40 += nodes.field_name('', 'rtype')
                                        v40 += nodes.field_body('', nodes.paragraph('', v44))
                                        v35 += v40


def insert_field_list(node: Element) -> nodes.field_list:
    v46 = nodes.field_list()
    v47 = [n for n in node if isinstance(n, addnodes.desc)]
    if not v47:
        node += v46
    else:
        # insert just before sub object descriptions (ex. methods, nested classes, etc.)
        v48 = node.index(v47[0])
        node.insert(v48 - 1, [v46])

    return v46


def modify_field_list(node: nodes.field_list, annotations: Dict[str, str]) -> None:
    v49: Dict[str, Dict[str, bool]] = {}
    v50 = cast(Iterable[nodes.field], node)
    for v51 in v50:
        v52 = v51[0].astext()
        v53 = re.split(' +', v52)
        if v53[0] == 'param':
            if len(v53) == 2:
                # :param xxx:
                v54 = v49.setdefault(v53[1], {})
                v54['param'] = True
            else:
                if len(v53) > 2:
                    # :param xxx yyy:
                    v55 = ' '.join(v53[2:])
                    v54 = v49.setdefault(v55, {})
                    v54['param'] = True
                    v54['type'] = True
        else:
            if v53[0] == 'type':
                v55 = ' '.join(v53[1:])
                v54 = v49.setdefault(v55, {})
                v54['type'] = True
            else:
                if v53[0] == 'rtype':
                    v49['return'] = {'type': True}

    for v55, v56 in annotations.items():
        if v55 == 'return':
            continue
        else:
            v54 = v49.get(v55, {})
            if not v54.get('type'):
                v51 = nodes.field()
                v51 += nodes.field_name('', 'type ' + v55)
                v51 += nodes.field_body('', nodes.paragraph('', v56))
                node += v51
            if not v54.get('param'):
                v51 = nodes.field()
                v51 += nodes.field_name('', 'param ' + v55)
                v51 += nodes.field_body('', nodes.paragraph('', ''))
                node += v51

    if 'return' in annotations:
        if 'return' not in v49:
            v51 = nodes.field()
            v51 += nodes.field_name('', 'rtype')
            v51 += nodes.field_body('', nodes.paragraph('', v56))
            node += v51


def augment_descriptions_with_types(
    node: nodes.field_list,
    annotations: Dict[str, str],
    force_rtype: bool
) -> None:
    v57 = cast(Iterable[nodes.field], node)
    v58 = set()  # type: Set[str]
    v59 = set()  # type: Set[str]
    for v60 in v57:
        v61 = v60[0].astext()
        v62 = re.split(' +', v61)
        if v62[0] == 'param':
            if len(v62) == 2:
                # :param xxx:
                v58.add(v62[1])
            else:
                if len(v62) > 2:
                    # :param xxx yyy:
                    v63 = ' '.join(v62[2:])
                    v58.add(v63)
                    v59.add(v63)
        else:
            if v62[0] == 'type':
                v63 = ' '.join(v62[1:])
                v59.add(v63)
            else:
                if v62[0] in ('return', 'returns'):
                    v58.add('return')
                else:
                    if v62[0] == 'rtype':
                        v59.add('return')

    # Add 'type' for parameters with a description but no declared type.
    for v63 in annotations:
        if v63 in ('return', 'returns'):
            continue
        else:
            if v63 in v58:
                if v63 not in v59:
                    v60 = nodes.field()
                    v60 += nodes.field_name('', 'type ' + v63)
                    v60 += nodes.field_body('', nodes.paragraph('', annotations[v63]))
                    node += v60

    # Add 'rtype' if 'return' is present and 'rtype' isn't.
    if 'return' in annotations:
        v64 = annotations['return']
        if 'return' not in v59:
            if ('return' in v58 or
                                             (force_rtype and v64 != "None")):
                v60 = nodes.field()
                v60 += nodes.field_name('', 'rtype')
                v60 += nodes.field_body('', nodes.paragraph('', v64))
                node += v60


def setup(app: Sphinx) -> Dict[str, Any]:
    app.connect('autodoc-process-signature', record_typehints)
    app.connect('object-description-transform', merge_typehints)

    return {
        'version': 'builtin',
        'parallel_read_safe': True,
        'parallel_write_safe': True,
    }

)
