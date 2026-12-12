r"""Defines a docutils directive for inserting inheritance diagrams.

Provide the directive with one or more classes or modules (separated
by whitespace).  For modules, all of the classes in that module will
be used.

Example::

   Given the following classes:

   class A: pass
   class B(A): pass
   class C(A): pass
   class D(B, C): pass
   class E(B): pass

   .. inheritance-diagram: D E

   Produces a graph like the following:

               A
              / \
             B   C
            / \ /
           E   D

The graph is inserted as a PNG+image map into HTML and a PDF in
LaTeX.
"""

from __future__ import annotations

import builtins
import hashlib
import inspect
import re
from collections.abc import Iterable
from importlib import import_module
from typing import Any, cast

from docutils import nodes
from docutils.nodes import Node
from docutils.parsers.rst import directives

import sphinx
from sphinx import addnodes
from sphinx.application import Sphinx
from sphinx.environment import BuildEnvironment
from sphinx.ext.graphviz import (
    figure_wrapper,
    graphviz,
    render_dot_html,
    render_dot_latex,
    render_dot_texinfo,
)
from sphinx.util.docutils import SphinxDirective
from sphinx.util.typing import OptionSpec
from sphinx.writers.html import HTML5Translator
from sphinx.writers.latex import LaTeXTranslator
from sphinx.writers.texinfo import TexinfoTranslator

module_sig_re = re.compile(r'''^(?:([\w.]*)\.)?  # module names
                           (\w+)  \s* $          # class/final module name
                           ''', re.VERBOSE)


py_builtins = [obj for obj in vars(builtins).values()
               if inspect.isclass(obj)]


def try_import(objname: str) -> Any:
    """Import a object or module using *name* and *currentmodule*.
    *name* should be a relative name from *currentmodule* or
    a fully-qualified name.

    Returns imported object or module.  If failed, returns None value.
    """
    try:
        return import_module(objname)
    except TypeError:
        # Relative import
        return None
    except ImportError:
        matched = module_sig_re.match(objname)

        if not matched:
            return None
        else:
            modname, attrname = matched.groups()

            if modname is None:
                return None
            else:
                try:
                    module = import_module(modname)
                    return getattr(module, attrname, None)
                except ImportError:
                    return None


def import_classes(name: str, currmodule: str) -> Any:
    """Import a class using its fully-qualified *name*."""
    v1 = None

    # import class or module using currmodule
    if currmodule:
        v1 = try_import(currmodule + '.' + name)

    # import class or module without currmodule
    if v1 is None:
        v1 = try_import(name)

    if v1 is None:
        raise InheritanceException(
            'Could not import class or module %r specified for '
            'inheritance diagram' % name)
    else:
        if inspect.isclass(v1):
            # If imported object is a class, just return it
            return [v1]
        else:
            if inspect.ismodule(v1):
                # If imported object is a module, return classes defined on it
                v2 = []
                for v3 in v1.__dict__.values():
                    if inspect.isclass(v3):
                        if v3.__module__ == v1.__name__:
                            v2.append(v3)
                return v2
        raise InheritanceException('%r specified for inheritance diagram is '
                                   'not a class or module' % name)


class InheritanceException(Exception):
    pass


class InheritanceGraph:
    """
    Given a list of classes, determines the set of classes that they inherit
    from all the way to the root "object", and then is able to generate a
    graphviz dot graph from them.
    """
    def __init__(self, class_names: list[str], currmodule: str, show_builtins: bool = False,
                 private_bases: bool = False, parts: int = 0,
                 aliases: dict[str, str] | None = None, top_classes: list[Any] = [],
                 ) -> None:
        """*class_names* is a list of child classes to show bases from.

        If *show_builtins* is True, then Python builtins will be shown
        in the graph.
        """
        self.class_names = class_names
        v4: list[Any] = []
        for v5 in class_names:
            v4.extend(import_classes(v5, currmodule))
        v6 = v4
        self.class_info = self._class_info(v6, show_builtins,
                                           private_bases, parts, aliases, top_classes)
        if not self.class_info:
            raise InheritanceException('No classes found for '
                                       'inheritance diagram')

    def _class_info(self, classes: list[Any], show_builtins: bool, private_bases: bool,
                    parts: int, aliases: dict[str, str] | None, top_classes: list[Any],
                    ) -> list[tuple[str, str, list[str], str]]:
        """Return name and bases for all classes that are ancestors of
        *classes*.

        *parts* gives the number of dotted name parts to include in the
        displayed node names, from right to left. If given as a negative, the
        number of parts to drop from the left. A value of 0 displays the full
        dotted name. E.g. ``sphinx.ext.inheritance_diagram.InheritanceGraph``
        with ``parts=2`` or ``parts=-2`` gets displayed as
        ``inheritance_diagram.InheritanceGraph``, and as
        ``ext.inheritance_diagram.InheritanceGraph`` with ``parts=3`` or
        ``parts=-1``.

        *top_classes* gives the name(s) of the top most ancestor class to
        traverse to. Multiple names can be specified separated by comma.
        """
        v7 = {}

        def recurse(cls: Any) -> None:
            if not show_builtins:
                if cls in py_builtins:
                    return
            if not private_bases:
                if cls.__name__.startswith('_'):
                    return

            v9 = self.class_name(cls, parts, aliases)
            v10 = self.class_name(cls, 0, aliases)

            # Use first line of docstring as tooltip, if available
            v11 = None
            try:
                if cls.__doc__:
                    v12 = cls.__doc__.strip().split("\n")[0]
                    if v12:
                        v11 = '"%s"' % v12.replace('"', '\\"')
            except Exception:  # might raise AttributeError for strange classes
                pass

            v13: list[str] = []
            v7[cls] = (v9, v10, v13, v11)

            if v10 in top_classes:
                return
            else:
                for v14 in cls.__bases__:
                    if not show_builtins:
                        if v14 in py_builtins:
                            continue
                    if not private_bases:
                        if v14.__name__.startswith('_'):
                            continue
                    v13.append(self.class_name(v14, parts, aliases))
                    if v14 not in v7:
                        recurse(v14)

        for v8 in classes:
            recurse(v8)

        return list(v7.values())  # type: ignore[arg-type]

    def class_name(
        self, cls: Any, parts: int = 0, aliases: dict[str, str] | None = None,
    ) -> str:
        """Given a class object, return a fully-qualified name.

        This works for things I've tested in matplotlib so far, but may not be
        completely general.
        """
        v15 = cls.__module__
        if not (v15 in ('__builtin__', 'builtins')):
            v16 = f'{v15}.{cls.__qualname__}'
        else:
            v16 = cls.__name__
        if not (parts == 0):
            v17 = v16.split('.')
            v18 = '.'.join(v17[-parts:])
        else:
            v18 = v16
        if aliases is not None:
            if v18 in aliases:
                return aliases[v18]
        return v18

    def get_all_class_names(self) -> list[str]:
        """Get all of the class names involved in the graph."""
        return [v19 for (_, v19, _, _) in self.class_info]

    # These are the default attrs for graphviz
    default_graph_attrs = {
        'rankdir': 'LR',
        'size': '"8.0, 12.0"',
        'bgcolor': 'transparent',
    }
    default_node_attrs = {
        'shape': 'box',
        'fontsize': 10,
        'height': 0.25,
        'fontname': '"Vera Sans, DejaVu Sans, Liberation Sans, '
                    'Arial, Helvetica, sans"',
        'style': '"setlinewidth(0.5),filled"',
        'fillcolor': 'white',
    }
    default_edge_attrs = {
        'arrowsize': 0.5,
        'style': '"setlinewidth(0.5)"',
    }

    def _format_node_attrs(self, attrs: dict[str, Any]) -> str:
        return ','.join(['%s=%s' % x for x in sorted(attrs.items())])

    def _format_graph_attrs(self, attrs: dict[str, Any]) -> str:
        return ''.join(['%s=%s;\n' % x for x in sorted(attrs.items())])

    def generate_dot(self, name: str, urls: dict[str, str] = {},
                     env: BuildEnvironment | None = None,
                     graph_attrs: dict = {}, node_attrs: dict = {}, edge_attrs: dict = {},
                     ) -> str:
        """Generate a graphviz dot graph from the classes that were passed in
        to __init__.

        *name* is the name of the graph.

        *urls* is a dictionary mapping class names to HTTP URLs.

        *graph_attrs*, *node_attrs*, *edge_attrs* are dictionaries containing
        key/value pairs to pass on as graphviz properties.
        """
        v20 = self.default_graph_attrs.copy()
        v21 = self.default_node_attrs.copy()
        v22 = self.default_edge_attrs.copy()
        v20.update(graph_attrs)
        v21.update(node_attrs)
        v22.update(edge_attrs)
        if env:
            v20.update(env.config.inheritance_graph_attrs)
            v21.update(env.config.inheritance_node_attrs)
            v22.update(env.config.inheritance_edge_attrs)

        v23: list[str] = []
        v23.append('digraph %s {\n' % name)
        v23.append(self._format_graph_attrs(v20))

        for name, v24, v25, v26 in sorted(self.class_info):
            # Write the node
            v27 = v21.copy()
            if v24 in urls:
                v27['URL'] = '"%s"' % urls[v24]
                v27['target'] = '"_top"'
            if v26:
                v27['tooltip'] = v26
            v23.append('  "%s" [%s];\n' %
                       (name, self._format_node_attrs(v27)))

            # Write the edges
            for v28 in v25:
                v23.append('  "%s" -> "%s" [%s];\n' %
                           (v28, name,
                            self._format_node_attrs(v22)))
        v23.append('}\n')
        return ''.join(v23)


class inheritance_diagram(graphviz):
    """
    A docutils node to use as a placeholder for the inheritance diagram.
    """
    pass


class InheritanceDiagram(SphinxDirective):
    """
    Run when the inheritance_diagram directive is first encountered.
    """
    has_content = False
    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    option_spec: OptionSpec = {
        'parts': int,
        'private-bases': directives.flag,
        'caption': directives.unchanged,
        'top-classes': directives.unchanged_required,
    }

    def run(self) -> list[Node]:
        v29 = inheritance_diagram()
        v29.document = self.state.document
        v30 = self.arguments[0].split()
        v31 = self.env.get_domain('py').role('class')
        # Store the original content for use as a hash
        v29['parts'] = self.options.get('parts', 0)
        v29['content'] = ', '.join(v30)
        v29['top-classes'] = []
        for v32 in self.options.get('top-classes', '').split(','):
            v32 = v32.strip()
            if v32:
                v29['top-classes'].append(v32)

        # Create a graph starting with the list of classes
        try:
            v33 = InheritanceGraph(
                v30, self.env.ref_context.get('py:module'),  # type: ignore[arg-type]
                parts=v29['parts'],
                private_bases='private-bases' in self.options,
                aliases=self.config.inheritance_alias,
                top_classes=v29['top-classes'])
        except InheritanceException as v34:
            return [v29.document.reporter.warning(v34, line=self.lineno)]

        # Create xref nodes for each target of the graph's image map and
        # add them to the doc tree so that Sphinx can resolve the
        # references to real URLs later.  These nodes will eventually be
        # removed from the doctree after we're done with them.
        for v35 in v33.get_all_class_names():
            v36, x = v31(  # type: ignore
                'class', ':class:`%s`' % v35, v35, 0, self.state)  # type: ignore
            v29.extend(v36)
        # Store the graph object so we can use it to generate the
        # dot file later
        v29['graph'] = v33

        if not ('caption' not in self.options):
            v37 = figure_wrapper(self, v29, self.options['caption'])
            self.add_name(v37)
            return [v37]
        else:
            self.add_name(v29)
            return [v29]


def get_graph_hash(node: inheritance_diagram) -> str:
    v38 = (node['content'] + str(node['parts'])).encode()
    return hashlib.md5(v38, usedforsecurity=False).hexdigest()[-10:]


def html_visit_inheritance_diagram(self: HTML5Translator, node: inheritance_diagram) -> None:
    """
    Output the graph for HTML.  This will insert a PNG with clickable
    image map.
    """
    v39 = node['graph']

    v40 = (node['content'] + str(node['parts'])).encode()
    v41 = hashlib.md5(v40, usedforsecurity=False).hexdigest()[-10:]
    v42 = 'inheritance%s' % v41

    # Create a mapping from fully-qualified class names to URLs.
    v43 = self.builder.env.config.graphviz_output_format.upper()
    v44 = self.builder.current_docname + self.builder.out_suffix
    v45 = {}
    v46 = cast(Iterable[addnodes.pending_xref], node)
    for v47 in v46:
        if v47.get('refuri') is not None:
            # Construct the name from the URI if the reference is external via intersphinx
            if v47.get('internal', True):
                v48 = v47['reftitle']
            else:
                v48 = v47['refuri'].rsplit('#', 1)[-1]

            v45[v48] = v47.get('refuri')
        else:
            if v47.get('refid') is not None:
                if not (v43 == 'SVG'):
                    v45[v47['reftitle']] = '#' + v47.get('refid')
                else:
                    v45[v47['reftitle']] = v44 + '#' + v47.get('refid')

    v49 = v39.generate_dot(v42, v45, env=self.builder.env)
    render_dot_html(self, node, v49, {}, 'inheritance', 'inheritance',
                    alt='Inheritance diagram of ' + node['content'])
    raise nodes.SkipNode


def latex_visit_inheritance_diagram(self: LaTeXTranslator, node: inheritance_diagram) -> None:
    """
    Output the graph for LaTeX.  This will insert a PDF.
    """
    v50 = node['graph']

    v51 = (node['content'] + str(node['parts'])).encode()
    v52 = hashlib.md5(v51, usedforsecurity=False).hexdigest()[-10:]
    v53 = 'inheritance%s' % v52

    v54 = v50.generate_dot(v53, env=self.builder.env,
                                 graph_attrs={'size': '"6.0,6.0"'})
    render_dot_latex(self, node, v54, {}, 'inheritance')
    raise nodes.SkipNode


def texinfo_visit_inheritance_diagram(self: TexinfoTranslator, node: inheritance_diagram,
                                      ) -> None:
    """
    Output the graph for Texinfo.  This will insert a PNG.
    """
    graph = node['graph']

    graph_hash = get_graph_hash(node)
    name = 'inheritance%s' % graph_hash

    dotcode = graph.generate_dot(name, env=self.builder.env,
                                 graph_attrs={'size': '"6.0,6.0"'})
    render_dot_texinfo(self, node, dotcode, {}, 'inheritance')
    raise nodes.SkipNode


def skip(self: nodes.NodeVisitor, node: inheritance_diagram) -> None:
    raise nodes.SkipNode


def setup(app: Sphinx) -> dict[str, Any]:
    app.setup_extension('sphinx.ext.graphviz')
    app.add_node(
        inheritance_diagram,
        latex=(latex_visit_inheritance_diagram, None),
        html=(html_visit_inheritance_diagram, None),
        text=(skip, None),
        man=(skip, None),
        texinfo=(texinfo_visit_inheritance_diagram, None))
    app.add_directive('inheritance-diagram', InheritanceDiagram)
    app.add_config_value('inheritance_graph_attrs', {}, False)
    app.add_config_value('inheritance_node_attrs', {}, False)
    app.add_config_value('inheritance_edge_attrs', {}, False)
    app.add_config_value('inheritance_alias', {}, False)
    return {'version': sphinx.__display_version__, 'parallel_read_safe': True}
