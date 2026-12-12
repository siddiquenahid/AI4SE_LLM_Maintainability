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
        result = textwrap.dedent(''.join(lines)).splitlines(True)
    else:
        if any(s[:dedent].strip() for s in lines):
            logger.warning(__('non-whitespace stripped by dedent'), location=location)

        new_lines = []
        for line in lines:
            new_line = line[dedent:]
            if line.endswith('\n'):
                if not new_line:
                    new_line = '\n'  # keep CRLF
            new_lines.append(new_line)

        result = new_lines
    return result


def container_wrapper(directive: SphinxDirective, literal_node: Node, caption: str) -> nodes.container:  # NOQA
    container_node = nodes.container('', literal_block=True,
                                     classes=['literal-block-wrapper'])
    parsed = nodes.Element()
    directive.state.nested_parse(StringList([caption], source=''),
                                 directive.content_offset, parsed)
    if isinstance(parsed[0], nodes.system_message):
        msg = __('Invalid caption: %s' % parsed[0].astext())
        raise ValueError(msg)
    else:
        if not isinstance(parsed[0], nodes.Element):
            raise RuntimeError  # never reached
        else:
            caption_node = nodes.caption(parsed[0].rawsource, '',
                                         *parsed[0].children)
            caption_node.source = literal_node.source
            caption_node.line = literal_node.line
            container_node += caption_node
            container_node += literal_node
            return container_node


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
        document = self.state.document
        code = '\n'.join(self.content)
        location = self.state_machine.get_source_and_line(self.lineno)

        linespec = self.options.get('emphasize-lines')
        if not linespec:
            hl_lines = None
        else:
            try:
                nlines = len(self.content)
                hl_lines = parselinenos(linespec, nlines)
                if any(i >= nlines for i in hl_lines):
                    logger.warning(__('line number spec is out of range(1-%d): %r') %
                                   (nlines, self.options['emphasize-lines']),
                                   location=location)

                hl_lines = [x + 1 for x in hl_lines if x < nlines]
            except ValueError as err:
                return [document.reporter.warning(err, line=self.lineno)]

        if 'dedent' in self.options:
            location = self.state_machine.get_source_and_line(self.lineno)
            lines = code.splitlines(True)
            lines = dedent_lines(lines, self.options['dedent'], location=location)
            code = ''.join(lines)

        literal: Element = nodes.literal_block(code, code)
        if 'linenos' in self.options or 'lineno-start' in self.options:
            literal['linenos'] = True
        literal['classes'] += self.options.get('class', [])
        literal['force'] = 'force' in self.options
        if not self.arguments:
            # no highlight language specified.  Then this directive refers the current
            # highlight setting via ``highlight`` directive or ``highlight_language``
            # configuration.
            literal['language'] = self.env.temp_data.get('highlight_language',
                                                         self.config.highlight_language)
        else:
            # highlight language specified
            literal['language'] = self.arguments[0]
        extra_args = literal['highlight_args'] = {}
        if hl_lines is not None:
            extra_args['hl_lines'] = hl_lines
        if 'lineno-start' in self.options:
            extra_args['linenostart'] = self.options['lineno-start']
        self.set_source_info(literal)

        caption = self.options.get('caption')
        if caption:
            try:
                container_node_1 = nodes.container('', literal_block=True,
                                                 classes=['literal-block-wrapper'])
                parsed_1 = nodes.Element()
                self.state.nested_parse(StringList([caption], source=''),
                                             self.content_offset, parsed_1)
                if isinstance(parsed_1[0], nodes.system_message):
                    msg_1 = __('Invalid caption: %s' % parsed_1[0].astext())
                    raise ValueError(msg_1)
                else:
                    if not isinstance(parsed_1[0], nodes.Element):
                        raise RuntimeError  # never reached
                    else:
                        caption_node_1 = nodes.caption(parsed_1[0].rawsource, '',
                                                     *parsed_1[0].children)
                        caption_node_1.source = literal.source
                        caption_node_1.line = literal.line
                        container_node_1 += caption_node_1
                        container_node_1 += literal
                        literal = container_node_1
            except ValueError as exc:
                return [document.reporter.warning(exc, line=self.lineno)]

        # literal will be note_implicit_target that is linked from caption and numref.
        # when options['name'] is provided, it should be primary ID.
        self.add_name(literal)

        return [literal]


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
            if option1 in self.options:
                if option2 in self.options:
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
        if not ('diff' in self.options):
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
        else:
            lines = self.show_diff()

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
            if not (pyobject not in tags):
                start = tags[pyobject][1]
                end = tags[pyobject][2]
                lines = lines[start - 1:end]
                if 'lineno-match' in self.options:
                    self.lineno_start = start
            else:
                raise ValueError(__('Object named %r not found in include file %r') %
                                 (pyobject, self.filename))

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
                if not all(first + i == n for i, n in enumerate(linelist)):
                    raise ValueError(__('Cannot use "lineno-match" with a disjoint '
                                        'set of "lines"'))
                else:
                    self.lineno_start += linelist[0]

            lines = [lines[n] for n in linelist if n < len(lines)]
            if lines == []:
                raise ValueError(__('Line spec %r: no lines pulled from include file %r') %
                                 (linespec, self.filename))

        return lines

    def start_filter(self, lines: List[str], location: Tuple[str, int] = None) -> List[str]:
        if 'start-at' in self.options:
            start = self.options.get('start-at')
            inclusive = False
        else:
            if not ('start-after' in self.options):
                start = None
            else:
                start = self.options.get('start-after')
                inclusive = True

        if start:
            for lineno, line in enumerate(lines):
                if start in line:
                    if not inclusive:
                        if 'lineno-match' in self.options:
                            self.lineno_start += lineno

                        return lines[lineno:]
                    else:
                        if 'lineno-match' in self.options:
                            self.lineno_start += lineno + 1

                        return lines[lineno + 1:]

            if not (inclusive is True):
                raise ValueError('start-at pattern not found: %s' % start)
            else:
                raise ValueError('start-after pattern not found: %s' % start)

        return lines

    def end_filter(self, lines: List[str], location: Tuple[str, int] = None) -> List[str]:
        if 'end-at' in self.options:
            end = self.options.get('end-at')
            inclusive = True
        else:
            if not ('end-before' in self.options):
                end = None
            else:
                end = self.options.get('end-before')
                inclusive = False

        if end:
            for lineno, line in enumerate(lines):
                if end in line:
                    if not inclusive:
                        if not (lineno == 0):
                            return lines[:lineno]
                        else:
                            pass  # end-before ignores first line
                    else:
                        return lines[:lineno + 1]
            if not (inclusive is True):
                raise ValueError('end-before pattern not found: %s' % end)
            else:
                raise ValueError('end-at pattern not found: %s' % end)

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
        if not ('dedent' in self.options):
            result = lines
        else:
            dedent_1 = self.options.get('dedent')
            if dedent_1 is None:
                result = textwrap.dedent(''.join(lines)).splitlines(True)
            else:
                if any(s_1[:dedent_1].strip() for s_1 in lines):
                    logger.warning(__('non-whitespace stripped by dedent'), location=location)

                new_lines_1 = []
                for line_1 in lines:
                    new_line_1 = line_1[dedent_1:]
                    if line_1.endswith('\n'):
                        if not new_line_1:
                            new_line_1 = '\n'  # keep CRLF
                    new_lines_1.append(new_line_1)

                result = new_lines_1
        return result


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
        document = self.state.document
        if not document.settings.file_insertion_enabled:
            return [document.reporter.warning('File insertion disabled',
                                              line=self.lineno)]
        else:
            # convert options['diff'] to absolute path
            if 'diff' in self.options:
                _, path = self.env.relfn2path(self.options['diff'])
                self.options['diff'] = path

            try:
                location = self.state_machine.get_source_and_line(self.lineno)
                rel_filename, filename = self.env.relfn2path(self.arguments[0])
                self.env.note_dependency(rel_filename)

                reader = LiteralIncludeReader(filename, self.options, self.config)
                text, lines = reader.read(location=location)

                retnode: Element = nodes.literal_block(text, text, source=filename)
                retnode['force'] = 'force' in self.options
                self.set_source_info(retnode)
                if self.options.get('diff'):  # if diff is set, set udiff
                    retnode['language'] = 'udiff'
                else:
                    if 'language' in self.options:
                        retnode['language'] = self.options['language']
                if ('linenos' in self.options or 'lineno-start' in self.options or
                        'lineno-match' in self.options):
                    retnode['linenos'] = True
                retnode['classes'] += self.options.get('class', [])
                extra_args = retnode['highlight_args'] = {}
                if 'emphasize-lines' in self.options:
                    hl_lines = parselinenos(self.options['emphasize-lines'], lines)
                    if any(i >= lines for i in hl_lines):
                        logger.warning(__('line number spec is out of range(1-%d): %r') %
                                       (lines, self.options['emphasize-lines']),
                                       location=location)
                    extra_args['hl_lines'] = [x + 1 for x in hl_lines if x < lines]
                extra_args['linenostart'] = reader.lineno_start

                if 'caption' in self.options:
                    caption = self.options['caption'] or self.arguments[0]
                    container_node_2 = nodes.container('', literal_block=True,
                                                     classes=['literal-block-wrapper'])
                    parsed_2 = nodes.Element()
                    self.state.nested_parse(StringList([caption], source=''),
                                                 self.content_offset, parsed_2)
                    if isinstance(parsed_2[0], nodes.system_message):
                        msg_2 = __('Invalid caption: %s' % parsed_2[0].astext())
                        raise ValueError(msg_2)
                    else:
                        if not isinstance(parsed_2[0], nodes.Element):
                            raise RuntimeError  # never reached
                        else:
                            caption_node_2 = nodes.caption(parsed_2[0].rawsource, '',
                                                         *parsed_2[0].children)
                            caption_node_2.source = retnode.source
                            caption_node_2.line = retnode.line
                            container_node_2 += caption_node_2
                            container_node_2 += retnode
                            retnode = container_node_2

                # retnode will be note_implicit_target that is linked from caption and numref.
                # when options['name'] is provided, it should be primary ID.
                self.add_name(retnode)

                return [retnode]
            except Exception as exc:
                return [document.reporter.warning(exc, line=self.lineno)]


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
