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
        m = module_sig_re.match(objname)

        if not m:
            return None

        a, b = m.groups()

        if a is None:
            return None
        try:
            mod = import_module(a)
            return getattr(mod, b, None)
        except ImportError:
            return None


def import_classes(name: str, currmodule: str) -> Any:
    """Import a class using its fully-qualified *name*."""
    t = None

    # import class or module using currmodule
    if currmodule:
        t = try_import(currmodule + '.' + name)

    # import class or module without currmodule
    if t is None:
        t = try_import(name)

    if t is None:
        raise InheritanceException(
            'Could not import class or module %r specified for '
            'inheritance diagram' % name)

    if inspect.isclass(t):
        # If imported object is a class, just return it
        return [t]
    elif inspect.ismodule(t):
        # If imported object is a module, return classes defined on it
        lst = []
        for item in t.__dict__.values():
            if inspect.isclass(item) and item.__module__ == t.__name__:
                lst.append(item)
        return lst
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
        lst = self._import_classes(class_names, currmodule)
        self.class_info = self._class_info(lst, show_builtins,
                                           private_bases, parts, aliases, top_classes)
        if not self.class_info:
            raise InheritanceException('No classes found for '
                                       'inheritance diagram')

    def _import_classes(self, class_names: list[str], currmodule: str) -> list[Any]:
        """Import a list of classes."""
        lst: list[Any] = []
        for s in class_names:
            lst.extend(import_classes(s, currmodule))
        return lst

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
        d = {}

        def recurse(cls: Any) -> None:
            if not show_builtins and cls in py_builtins:
                return
            if not private_bases and cls.__name__.startswith('_'):
                return

            n = self.class_name(cls, parts, aliases)
            s = self.class_name(cls, 0, aliases)

            # Use first line of docstring as tooltip, if available
            t1 = None
            try:
                if cls.__doc__:
                    tmp = cls.__doc__.strip().split("\n")[0]
                    if tmp:
                        t1 = '"%s"' % tmp.replace('"', '\\"')
            except Exception:  # might raise AttributeError for strange classes
                pass

            lst: list[str] = []
            d[cls] = (n, s, lst, t1)

            if s in top_classes:
                return

            for item in cls.__bases__:
                if not show_builtins and item in py_builtins:
                    continue
                if not private_bases and item.__name__.startswith('_'):
                    continue
                lst.append(self.class_name(item, parts, aliases))
                if item not in d:
                    recurse(item)

        for c in classes:
            recurse(c)

        return list(d.values())  # type: ignore[arg-type]

    def class_name(
        self, cls: Any, parts: int = 0, aliases: dict[str, str] | None = None,
    ) -> str:
        """Given a class object, return a fully-qualified name.

        This works for things I've tested in matplotlib so far, but may not be
        completely general.
        """
        m = cls.__module__
        if m in ('__builtin__', 'builtins'):
            s = cls.__name__
        else:
            s = f'{m}.{cls.__qualname__}'
        if parts == 0:
            res = s
        else:
            lst = s.split('.')
            res = '.'.join(lst[-parts:])
        if aliases is not None and res in aliases:
            return aliases[res]
        return res

    def get_all_class_names(self) -> list[str]:
        """Get all of the class names involved in the graph."""
        return [s for (x, s, y, z) in self.class_info]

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
        return ','.join(['%s=%s' % p for p in sorted(attrs.items())])

    def _format_graph_attrs(self, attrs: dict[str, Any]) -> str:
        return ''.join(['%s=%s;\n' % p for p in sorted(attrs.items())])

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
        g = self.default_graph_attrs.copy()
        n = self.default_node_attrs.copy()
        e = self.default_edge_attrs.copy()
        g.update(graph_attrs)
        n.update(node_attrs)
        e.update(edge_attrs)
        if env:
            g.update(env.config.inheritance_graph_attrs)
            n.update(env.config.inheritance_node_attrs)
            e.update(env.config.inheritance_edge_attrs)

        buf: list[str] = []
        buf.append('digraph %s {\n' % name)
        buf.append(self._format_graph_attrs(g))

        for name, s, lst, t in sorted(self.class_info):
            # Write the node
            na = n.copy()
            if s in urls:
                na['URL'] = '"%s"' % urls[s]
                na['target'] = '"_top"'
            if t:
                na['tooltip'] = t
            buf.append('  "%s" [%s];\n' %
                       (name, self._format_node_attrs(na)))

            # Write the edges
            for b in lst:
                buf.append('  "%s" -> "%s" [%s];\n' %
                           (b, name,
                            self._format_node_attrs(e)))
        buf.append('}\n')
        return ''.join(buf)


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
        obj = inheritance_diagram()
        obj.document = self.state.document
        a = self.arguments[0].split()
        r = self.env.get_domain('py').role('class')
        # Store the original content for use as a hash
        obj['parts'] = self.options.get('parts', 0)
        obj['content'] = ', '.join(a)
        obj['top-classes'] = []
        for c in self.options.get('top-classes', '').split(','):
            c = c.strip()
            if c:
                obj['top-classes'].append(c)

        # Create a graph starting with the list of classes
        try:
            g = InheritanceGraph(
                a, self.env.ref_context.get('py:module'),  # type: ignore[arg-type]
                parts=obj['parts'],
                private_bases='private-bases' in self.options,
                aliases=self.config.inheritance_alias,
                top_classes=obj['top-classes'])
        except InheritanceException as e:
            return [obj.document.reporter.warning(e, line=self.lineno)]

        # Create xref nodes for each target of the graph's image map and
        # add them to the doc tree so that Sphinx can resolve the
        # references to real URLs later.  These nodes will eventually be
        # removed from the doctree after we're done with them.
        for s in g.get_all_class_names():
            rn, y = r(  # type: ignore
                'class', ':class:`%s`' % s, s, 0, self.state)  # type: ignore
            obj.extend(rn)
        # Store the graph object so we can use it to generate the
        # dot file later
        obj['graph'] = g

        if 'caption' not in self.options:
            self.add_name(obj)
            return [obj]
        else:
            t = figure_wrapper(self, obj, self.options['caption'])
            self.add_name(t)
            return [t]


def get_graph_hash(node: inheritance_diagram) -> str:
    val = (node['content'] + str(node['parts'])).encode()
    return hashlib.md5(val, usedforsecurity=False).hexdigest()[-10:]


def html_visit_inheritance_diagram(self: HTML5Translator, node: inheritance_diagram) -> None:
    """
    Output the graph for HTML.  This will insert a PNG with clickable
    image map.
    """
    graph = node['graph']

    graph_hash = get_graph_hash(node)
    name = 'inheritance%s' % graph_hash

    # Create a mapping from fully-qualified class names to URLs.
    graphviz_output_format = self.builder.env.config.graphviz_output_format.upper()
    current_filename = self.builder.current_docname + self.builder.out_suffix
    urls = {}
    pending_xrefs = cast(Iterable[addnodes.pending_xref], node)
    for child in pending_xrefs:
        if child.get('refuri') is not None:
            # Construct the name from the URI if the reference is external via intersphinx
            if not child.get('internal', True):
                refname = child['refuri'].rsplit('#', 1)[-1]
            else:
                refname = child['reftitle']

            urls[refname] = child.get('refuri')
        elif child.get('refid') is not None:
            if graphviz_output_format == 'SVG':
                urls[child['reftitle']] = current_filename + '#' + child.get('refid')
            else:
                urls[child['reftitle']] = '#' + child.get('refid')

    dotcode = graph.generate_dot(name, urls, env=self.builder.env)
    render_dot_html(self, node, dotcode, {}, 'inheritance', 'inheritance',
                    alt='Inheritance diagram of ' + node['content'])
    raise nodes.SkipNode


def latex_visit_inheritance_diagram(self: LaTeXTranslator, node: inheritance_diagram) -> None:
    """
    Output the graph for LaTeX.  This will insert a PDF.
    """
    g = node['graph']

    h = get_graph_hash(node)
    t = 'inheritance%s' % h

    z = g.generate_dot(t, env=self.builder.env,
                       graph_attrs={'size': '"6.0,6.0"'})
    render_dot_latex(self, node, z, {}, 'inheritance')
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
