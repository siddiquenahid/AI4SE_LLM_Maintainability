import sys
import textwrap
from difflib import unified_diff
from typing import TYPE_CHECKING, Any, Dict, List, Tuple

from docutils import nodes
from docutils.nodes import Element, Node
from docutils.parsers.rst import directives
from docutils.statemachine import StringList

from sphinx import addnodes
from sphinx.config import Config
from sphinx.directives import optional_int
from sphinx.locale import __
from sphinx.util import logging, parselinenos
from sphinx.util.docutils import SphinxDirective
from sphinx.util.typing import OptionSpec

if TYPE_CHECKING:
    from sphinx.application import Sphinx

logger = logging.getLogger(__name__)


class Highlight(SphinxDirective):
    """
    Directive to set the highlighting language for code blocks, as well
    as the threshold for line numbers.
    """

    has_content = False
    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = False
    option_spec: OptionSpec = {
        'force': directives.flag,
        'linenothreshold': directives.positive_int,
    }

    def run(self) -> List[Node]:
        language = self.arguments[0].strip()
        linenothreshold = self.options.get('linenothreshold', sys.maxsize)
        force = 'force' in self.options

        self.env.temp_data['highlight_language'] = language
        return [addnodes.highlightlang(lang=language,
                                       force=force,
                                       linenothreshold=linenothreshold)]


def dedent_lines(lines: List[str], dedent: int, location: Tuple[str, int] = None) -> List[str]:
    if dedent is None:
        return textwrap.dedent(''.join(lines)).splitlines(True)

    if any(s[:dedent].strip() for s in lines):
        logger.warning(__('non-whitespace stripped by dedent'), location=location)

    new_lines = []
    for line in lines:
        new_line = line[dedent:]
        if line.endswith('\n') and not new_line:
            new_line = '\n'  # keep CRLF
        new_lines.append(new_line)

    return new_lines


def container_wrapper(directive: SphinxDirective, literal_node: Node, caption: str) -> nodes.container:  # NOQA
    container_node = nodes.container('', literal_block=True,
                                     classes=['literal-block-wrapper'])
    parsed = nodes.Element()
    directive.state.nested_parse(StringList([caption], source=''),
                                 directive.content_offset, parsed)
    if isinstance(parsed[0], nodes.system_message):
        msg = __('Invalid caption: %s' % parsed[0].astext())
        raise ValueError(msg)
    elif isinstance(parsed[0], nodes.Element):
        caption_node = nodes.caption(parsed[0].rawsource, '',
                                     *parsed[0].children)
        caption_node.source = literal_node.source
        caption_node.line = literal_node.line
        container_node += caption_node
        container_node += literal_node
        return container_node
    else:
        raise RuntimeError  # never reached


class CodeBlock(SphinxDirective):
    """
    Directive for a code block with special highlighting or line numbering
    settings.
    """

    has_content = True
    required_arguments = 0
    optional_arguments = 1
    final_argument_whitespace = False
    option_spec: OptionSpec = {
        'force': directives.flag,
        'linenos': directives.flag,
        'dedent': optional_int,
        'lineno-start': int,
        'emphasize-lines': directives.unchanged_required,
        'caption': directives.unchanged_required,
        'class': directives.class_option,
        'name': directives.unchanged,
    }

    def run(self) -> List[Node]:
        doc = self.state.document
        txt = '\n'.join(self.content)
        loc = self.state_machine.get_source_and_line(self.lineno)

        spec = self.options.get('emphasize-lines')
        if spec:
            try:
                cnt = len(self.content)
                hl = parselinenos(spec, cnt)
                if any(k >= cnt for k in hl):
                    logger.warning(__('line number spec is out of range(1-%d): %r') %
                                   (cnt, self.options['emphasize-lines']),
                                   location=loc)

                hl = [v + 1 for v in hl if v < cnt]
            except ValueError as e:
                return [doc.reporter.warning(e, line=self.lineno)]
        else:
            hl = None

        if 'dedent' in self.options:
            loc = self.state_machine.get_source_and_line(self.lineno)
            ls = txt.splitlines(True)
            amt = self.options['dedent']
            if amt is not None:
                if any(q[:amt].strip() for q in ls):
                    logger.warning(__('non-whitespace stripped by dedent'), location=loc)
                out = []
                for ln in ls:
                    nl = ln[amt:]
                    if ln.endswith('\n') and not nl:
                        nl = '\n'  # keep CRLF
                    out.append(nl)
                ls = out
            else:
                ls = textwrap.dedent(''.join(ls)).splitlines(True)
            txt = ''.join(ls)

        node: Element = nodes.literal_block(txt, txt)
        if 'linenos' in self.options or 'lineno-start' in self.options:
            node['linenos'] = True
        node['classes'] += self.options.get('class', [])
        node['force'] = 'force' in self.options
        if self.arguments:
            # highlight language specified
            node['language'] = self.arguments[0]
        else:
            # no highlight language specified.  Then this directive refers the current
            # highlight setting via ``highlight`` directive or ``highlight_language``
            # configuration.
            node['language'] = self.env.temp_data.get('highlight_language',
                                                      self.config.highlight_language)
        extra = node['highlight_args'] = {}
        if hl is not None:
            extra['hl_lines'] = hl
        if 'lineno-start' in self.options:
            extra['linenostart'] = self.options['lineno-start']
        self.set_source_info(node)

        cap = self.options.get('caption')
        if cap:
            try:
                cn = nodes.container('', literal_block=True,
                                     classes=['literal-block-wrapper'])
                pr = nodes.Element()
                self.state.nested_parse(StringList([cap], source=''),
                                        self.content_offset, pr)
                if isinstance(pr[0], nodes.system_message):
                    m = __('Invalid caption: %s' % pr[0].astext())
                    raise ValueError(m)
                else:
                    if isinstance(pr[0], nodes.Element):
                        capn = nodes.caption(pr[0].rawsource, '',
                                             *pr[0].children)
                        capn.source = node.source
                        capn.line = node.line
                        cn += capn
                        cn += node
                        node = cn
                    else:
                        raise RuntimeError  # never reached
            except ValueError as ex:
                return [doc.reporter.warning(ex, line=self.lineno)]

        # literal will be note_implicit_target that is linked from caption and numref.
        # when options['name'] is provided, it should be primary ID.
        self.add_name(node)

        return [node]


class LiteralIncludeReader:
    INVALID_OPTIONS_PAIR = [
        ('lineno-match', 'lineno-start'),
        ('lineno-match', 'append'),
        ('lineno-match', 'prepend'),
        ('start-after', 'start-at'),
        ('end-before', 'end-at'),
        ('diff', 'pyobject'),
        ('diff', 'lineno-start'),
        ('diff', 'lineno-match'),
        ('diff', 'lines'),
        ('diff', 'start-after'),
        ('diff', 'end-before'),
        ('diff', 'start-at'),
        ('diff', 'end-at'),
    ]

    def __init__(self, filename: str, options: Dict, config: Config) -> None:
        self.filename = filename
        self.options = options
        self.encoding = options.get('encoding', config.source_encoding)
        self.lineno_start = self.options.get('lineno-start', 1)

        self.parse_options()

    def parse_options(self) -> None:
        for option1, option2 in self.INVALID_OPTIONS_PAIR:
            if option1 in self.options and option2 in self.options:
                raise ValueError(__('Cannot use both "%s" and "%s" options') %
                                 (option1, option2))

    def read_file(self, filename: str, location: Tuple[str, int] = None) -> List[str]:
        try:
            with open(filename, encoding=self.encoding, errors='strict') as f:
                text = f.read()
                if 'tab-width' in self.options:
                    text = text.expandtabs(self.options['tab-width'])

                return text.splitlines(True)
        except OSError as exc:
            raise OSError(__('Include file %r not found or reading it failed') %
                          filename) from exc
        except UnicodeError as exc:
            raise UnicodeError(__('Encoding %r used for reading included file %r seems to '
                                  'be wrong, try giving an :encoding: option') %
                               (self.encoding, filename)) from exc

    def read(self, location: Tuple[str, int] = None) -> Tuple[str, int]:
        if 'diff' in self.options:
            lines = self.show_diff()
        else:
            filters = [self.pyobject_filter,
                       self.start_filter,
                       self.end_filter,
                       self.lines_filter,
                       self.prepend_filter,
                       self.append_filter,
                       self.dedent_filter]
            lines = self.read_file(self.filename, location=location)
            for func in filters:
                lines = func(lines, location=location)

        return ''.join(lines), len(lines)

    def show_diff(self, location: Tuple[str, int] = None) -> List[str]:
        new_lines = self.read_file(self.filename)
        old_filename = self.options.get('diff')
        old_lines = self.read_file(old_filename)
        diff = unified_diff(old_lines, new_lines, old_filename, self.filename)
        return list(diff)

    def pyobject_filter(self, lines: List[str], location: Tuple[str, int] = None) -> List[str]:
        pyobject = self.options.get('pyobject')
        if pyobject:
            from sphinx.pycode import ModuleAnalyzer
            analyzer = ModuleAnalyzer.for_file(self.filename, '')
            tags = analyzer.find_tags()
            if pyobject not in tags:
                raise ValueError(__('Object named %r not found in include file %r') %
                                 (pyobject, self.filename))
            else:
                start = tags[pyobject][1]
                end = tags[pyobject][2]
                lines = lines[start - 1:end]
                if 'lineno-match' in self.options:
                    self.lineno_start = start

        return lines

    def lines_filter(self, lines: List[str], location: Tuple[str, int] = None) -> List[str]:
        linespec = self.options.get('lines')
        if linespec:
            linelist = parselinenos(linespec, len(lines))
            if any(i >= len(lines) for i in linelist):
                logger.warning(__('line number spec is out of range(1-%d): %r') %
                               (len(lines), linespec), location=location)

            if 'lineno-match' in self.options:
                # make sure the line list is not "disjoint".
                first = linelist[0]
                if all(first + i == n for i, n in enumerate(linelist)):
                    self.lineno_start += linelist[0]
                else:
                    raise ValueError(__('Cannot use "lineno-match" with a disjoint '
                                        'set of "lines"'))

            lines = [lines[n] for n in linelist if n < len(lines)]
            if lines == []:
                raise ValueError(__('Line spec %r: no lines pulled from include file %r') %
                                 (linespec, self.filename))

        return lines

    def start_filter(self, lines: List[str], location: Tuple[str, int] = None) -> List[str]:
        if 'start-at' in self.options:
            start = self.options.get('start-at')
            inclusive = False
        elif 'start-after' in self.options:
            start = self.options.get('start-after')
            inclusive = True
        else:
            start = None

        if start:
            for lineno, line in enumerate(lines):
                if start in line:
                    if inclusive:
                        if 'lineno-match' in self.options:
                            self.lineno_start += lineno + 1

                        return lines[lineno + 1:]
                    else:
                        if 'lineno-match' in self.options:
                            self.lineno_start += lineno

                        return lines[lineno:]

            if inclusive is True:
                raise ValueError('start-after pattern not found: %s' % start)
            else:
                raise ValueError('start-at pattern not found: %s' % start)

        return lines

    def end_filter(self, lines: List[str], location: Tuple[str, int] = None) -> List[str]:
        if 'end-at' in self.options:
            end = self.options.get('end-at')
            inclusive = True
        elif 'end-before' in self.options:
            end = self.options.get('end-before')
            inclusive = False
        else:
            end = None

        if end:
            for lineno, line in enumerate(lines):
                if end in line:
                    if inclusive:
                        return lines[:lineno + 1]
                    else:
                        if lineno == 0:
                            pass  # end-before ignores first line
                        else:
                            return lines[:lineno]
            if inclusive is True:
                raise ValueError('end-at pattern not found: %s' % end)
            else:
                raise ValueError('end-before pattern not found: %s' % end)

        return lines

    def prepend_filter(self, lines: List[str], location: Tuple[str, int] = None) -> List[str]:
        prepend = self.options.get('prepend')
        if prepend:
            lines.insert(0, prepend + '\n')

        return lines

    def append_filter(self, lines: List[str], location: Tuple[str, int] = None) -> List[str]:
        append = self.options.get('append')
        if append:
            lines.append(append + '\n')

        return lines

    def dedent_filter(self, lines: List[str], location: Tuple[str, int] = None) -> List[str]:
        if 'dedent' not in self.options:
            return lines
        else:
            amt = self.options.get('dedent')
            if amt is None:
                return textwrap.dedent(''.join(lines)).splitlines(True)
            else:
                if any(q[:amt].strip() for q in lines):
                    logger.warning(__('non-whitespace stripped by dedent'), location=location)
                out = []
                for ln in lines:
                    nl = ln[amt:]
                    if ln.endswith('\n') and not nl:
                        nl = '\n'  # keep CRLF
                    out.append(nl)
                return out


class LiteralInclude(SphinxDirective):
    """
    Like ``.. include:: :literal:``, but only warns if the include file is
    not found, and does not raise errors.  Also has several options for
    selecting what to include.
    """

    has_content = False
    required_arguments = 1
    optional_arguments = 0
    final_argument_whitespace = True
    option_spec: OptionSpec = {
        'dedent': optional_int,
        'linenos': directives.flag,
        'lineno-start': int,
        'lineno-match': directives.flag,
        'tab-width': int,
        'language': directives.unchanged_required,
        'force': directives.flag,
        'encoding': directives.encoding,
        'pyobject': directives.unchanged_required,
        'lines': directives.unchanged_required,
        'start-after': directives.unchanged_required,
        'end-before': directives.unchanged_required,
        'start-at': directives.unchanged_required,
        'end-at': directives.unchanged_required,
        'prepend': directives.unchanged_required,
        'append': directives.unchanged_required,
        'emphasize-lines': directives.unchanged_required,
        'caption': directives.unchanged,
        'class': directives.class_option,
        'name': directives.unchanged,
        'diff': directives.unchanged_required,
    }

    def run(self) -> List[Node]:
        dc = self.state.document
        if not dc.settings.file_insertion_enabled:
            return [dc.reporter.warning('File insertion disabled',
                                        line=self.lineno)]
        # convert options['diff'] to absolute path
        if 'diff' in self.options:
            q, pth = self.env.relfn2path(self.options['diff'])
            self.options['diff'] = pth

        try:
            loc = self.state_machine.get_source_and_line(self.lineno)
            rf, fn = self.env.relfn2path(self.arguments[0])
            self.env.note_dependency(rf)

            rd = LiteralIncludeReader(fn, self.options, self.config)
            tx, n = rd.read(location=loc)

            res: Element = nodes.literal_block(tx, tx, source=fn)
            res['force'] = 'force' in self.options
            self.set_source_info(res)
            if self.options.get('diff'):  # if diff is set, set udiff
                res['language'] = 'udiff'
            else:
                if 'language' in self.options:
                    res['language'] = self.options['language']
            if ('linenos' in self.options or 'lineno-start' in self.options or
                    'lineno-match' in self.options):
                res['linenos'] = True
            res['classes'] += self.options.get('class', [])
            xa = res['highlight_args'] = {}
            if 'emphasize-lines' in self.options:
                hl = parselinenos(self.options['emphasize-lines'], n)
                if any(k >= n for k in hl):
                    logger.warning(__('line number spec is out of range(1-%d): %r') %
                                   (n, self.options['emphasize-lines']),
                                   location=loc)
                xa['hl_lines'] = [v + 1 for v in hl if v < n]
            xa['linenostart'] = rd.lineno_start

            if 'caption' in self.options:
                cap = self.options['caption'] or self.arguments[0]
                cn = nodes.container('', literal_block=True,
                                     classes=['literal-block-wrapper'])
                pr = nodes.Element()
                self.state.nested_parse(StringList([cap], source=''),
                                        self.content_offset, pr)
                if isinstance(pr[0], nodes.system_message):
                    m = __('Invalid caption: %s' % pr[0].astext())
                    raise ValueError(m)
                else:
                    if isinstance(pr[0], nodes.Element):
                        capn = nodes.caption(pr[0].rawsource, '',
                                             *pr[0].children)
                        capn.source = res.source
                        capn.line = res.line
                        cn += capn
                        cn += res
                        res = cn
                    else:
                        raise RuntimeError  # never reached

            # retnode will be note_implicit_target that is linked from caption and numref.
            # when options['name'] is provided, it should be primary ID.
            self.add_name(res)

            return [res]
        except Exception as ex:
            return [dc.reporter.warning(ex, line=self.lineno)]


def setup(app: "Sphinx") -> Dict[str, Any]:
    directives.register_directive('highlight', Highlight)
    directives.register_directive('code-block', CodeBlock)
    directives.register_directive('sourcecode', CodeBlock)
    directives.register_directive('literalinclude', LiteralInclude)

    return {
        'version': 'builtin',
        'parallel_read_safe': True,
        'parallel_write_safe': True,
    }

)
