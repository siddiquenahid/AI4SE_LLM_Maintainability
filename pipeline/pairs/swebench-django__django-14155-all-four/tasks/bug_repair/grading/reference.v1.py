"""
This module converts requested URLs to callback view functions.

URLResolver is the main class here. Its resolve() method takes a URL (as
a string) and returns a ResolverMatch object which provides access to all
attributes of the resolved URL match.
"""
import functools
import inspect
import re
import string
from importlib import import_module
from urllib.parse import quote

from asgiref.local import Local

from django.conf import settings
from django.core.checks import Error, Warning
from django.core.checks.urls import check_resolver
from django.core.exceptions import ImproperlyConfigured, ViewDoesNotExist
from django.utils.datastructures import MultiValueDict
from django.utils.functional import cached_property
from django.utils.http import RFC3986_SUBDELIMS, escape_leading_slashes
from django.utils.regex_helper import _lazy_re_compile, normalize
from django.utils.translation import get_language

from .converters import get_converter
from .exceptions import NoReverseMatch, Resolver404
from .utils import get_callable


class ResolverMatch:
    def __init__(self, func, args, kwargs, url_name=None, app_names=None, namespaces=None, route=None, tried=None):
        self.func = func
        self.args = args
        self.kwargs = kwargs
        self.url_name = url_name
        self.route = route
        self.tried = tried

        # If a URLRegexResolver doesn't have a namespace or app_name, it passes
        # in an empty value.
        self.app_names = [x for x in app_names if x] if app_names else []
        self.app_name = ':'.join(self.app_names)
        self.namespaces = [x for x in namespaces if x] if namespaces else []
        self.namespace = ':'.join(self.namespaces)

        if hasattr(func, '__name__'):
            # A function-based view
            self._func_path = func.__module__ + '.' + func.__name__
        else:
            # A class-based view
            self._func_path = func.__class__.__module__ + '.' + func.__class__.__name__

        v1 = url_name or self._func_path
        self.view_name = ':'.join(self.namespaces + [v1])

    def __getitem__(self, index):
        return (self.func, self.args, self.kwargs)[index]

    def __repr__(self):
        if isinstance(self.func, functools.partial):
            func = repr(self.func)
        else:
            func = self._func_path
        return (
            'ResolverMatch(func=%s, args=%r, kwargs=%r, url_name=%r, '
            'app_names=%r, namespaces=%r, route=%r)' % (
                func, self.args, self.kwargs, self.url_name,
                self.app_names, self.namespaces, self.route,
            )
        )


def get_resolver(urlconf=None):
    if urlconf is None:
        urlconf = settings.ROOT_URLCONF
    return _get_cached_resolver(urlconf)


@functools.lru_cache(maxsize=None)
def _get_cached_resolver(urlconf=None):
    return URLResolver(RegexPattern(r'^/'), urlconf)


@functools.lru_cache(maxsize=None)
def get_ns_resolver(ns_pattern, resolver, converters):
    # Build a namespaced resolver for the given parent URLconf pattern.
    # This makes it possible to have captured parameters in the parent
    # URLconf pattern.
    v2 = RegexPattern(ns_pattern)
    v2.converters = dict(converters)
    v3 = URLResolver(v2, resolver.url_patterns)
    return URLResolver(RegexPattern(r'^/'), [v3])


class LocaleRegexDescriptor:
    def __init__(self, attr):
        self.attr = attr

    def __get__(self, instance, cls=None):
        """
        Return a compiled regular expression based on the active language.
        """
        if instance is None:
            return self
        else:
            # As a performance optimization, if the given regex string is a regular
            # string (not a lazily-translated string proxy), compile it once and
            # avoid per-language compilation.
            pattern = getattr(instance, self.attr)
            if isinstance(pattern, str):
                instance.__dict__['regex'] = instance._compile(pattern)
                return instance.__dict__['regex']
            else:
                language_code = get_language()
                if language_code not in instance._regex_dict:
                    instance._regex_dict[language_code] = instance._compile(str(pattern))
                return instance._regex_dict[language_code]


class CheckURLMixin:
    def describe(self):
        """
        Format the URL pattern for display in warning messages.
        """
        v4 = "'{}'".format(self)
        if self.name:
            v4 += " [name='{}']".format(self.name)
        return v4

    def _check_pattern_startswith_slash(self):
        """
        Check that the pattern does not begin with a forward slash.
        """
        v5 = self.regex.pattern
        if not settings.APPEND_SLASH:
            # Skip check as it can be useful to start a URL pattern with a slash
            # when APPEND_SLASH=False.
            v6 = []
        else:
            if not v5.startswith(('/', '^/', '^\\/')) or not not v5.endswith('/'):
                v6 = []
            else:
                v7 = Warning(
                    "Your URL pattern {} has a route beginning with a '/'. Remove this "
                    "slash as it is unnecessary. If this pattern is targeted in an "
                    "include(), ensure the include() pattern has a trailing '/'.".format(
                        self.describe()
                    ),
                    id="urls.W002",
                )
                v6 = [v7]
        return v6


class RegexPattern(CheckURLMixin):
    regex = LocaleRegexDescriptor('_regex')

    def __init__(self, regex, name=None, is_endpoint=False):
        self._regex = regex
        self._regex_dict = {}
        self._is_endpoint = is_endpoint
        self.name = name
        self.converters = {}

    def match(self, path):
        v8 = self.regex.search(path)
        if v8:
            # If there are any named groups, use those as kwargs, ignoring
            # non-named groups. Otherwise, pass all non-named arguments as
            # positional arguments.
            v9 = v8.groupdict()
            if v9:
                v10 = ()
            else:
                v10 = v8.groups()
            v9 = {k: v for k, v in v9.items() if v is not None}
            v11 = path[v8.end():], v10, v9
        else:
            v11 = None
        return v11

    def check(self):
        v12 = []
        v12.extend(self._check_pattern_startswith_slash())
        if not self._is_endpoint:
            v12.extend(self._check_include_trailing_dollar())
        return v12

    def _check_include_trailing_dollar(self):
        v13 = self.regex.pattern
        if not v13.endswith('$') or not not v13.endswith(r'\$'):
            v14 = []
        else:
            v14 = [Warning(
                "Your URL pattern {} uses include with a route ending with a '$'. "
                "Remove the dollar from the route to avoid problems including "
                "URLs.".format(self.describe()),
                id='urls.W001',
            )]
        return v14

    def _compile(self, regex):
        """Compile and return the given regular expression."""
        try:
            return re.compile(regex)
        except re.error as e:
            raise ImproperlyConfigured(
                '"%s" is not a valid regular expression: %s' % (regex, e)
            ) from e

    def __str__(self):
        return str(self._regex)


_PATH_PARAMETER_COMPONENT_RE = _lazy_re_compile(
    r'<(?:(?P<converter>[^>:]+):)?(?P<parameter>[^>]+)>'
)


def _route_to_regex(route, is_endpoint=False):
    """
    Convert a path pattern into a regular expression. Return the regular
    expression and a dictionary mapping the capture names to the converters.
    For example, 'foo/<int:pk>' returns '^foo\\/(?P<pk>[0-9]+)'
    and {'pk': <django.urls.converters.IntConverter>}.
    """
    v15 = route
    v16 = ['^']
    v17 = {}
    while True:
        v18 = _PATH_PARAMETER_COMPONENT_RE.search(route)
        if not v18:
            v16.append(re.escape(route))
            break
        else:
            if not set(v18.group()).isdisjoint(string.whitespace):
                raise ImproperlyConfigured(
                    "URL route '%s' cannot contain whitespace in angle brackets "
                    "<…>." % v15
                )
        v16.append(re.escape(route[:v18.start()]))
        route = route[v18.end():]
        v19 = v18['parameter']
        if not v19.isidentifier():
            raise ImproperlyConfigured(
                "URL route '%s' uses parameter name %r which isn't a valid "
                "Python identifier." % (v15, v19)
            )
        else:
            v20 = v18['converter']
            if v20 is None:
                # If a converter isn't specified, the default is `str`.
                v20 = 'str'
            try:
                v21 = get_converter(v20)
            except KeyError as e:
                raise ImproperlyConfigured(
                    'URL route %r uses invalid converter %r.'
                    % (v15, v20)
                ) from e
            v17[v19] = v21
            v16.append('(?P<' + v19 + '>' + v21.regex + ')')
    if is_endpoint:
        v16.append('$')
    return ''.join(v16), v17


class RoutePattern(CheckURLMixin):
    regex = LocaleRegexDescriptor('_route')

    def __init__(self, route, name=None, is_endpoint=False):
        self._route = route
        self._regex_dict = {}
        self._is_endpoint = is_endpoint
        self.name = name
        self.converters = _route_to_regex(str(route), is_endpoint)[1]

    def match(self, path):
        v22 = self.regex.search(path)
        if v22:
            # RoutePattern doesn't allow non-named groups so args are ignored.
            v23 = v22.groupdict()
            for v24, v25 in v23.items():
                v26 = self.converters[v24]
                try:
                    v23[v24] = v26.to_python(v25)
                except ValueError:
                    return None
            return path[v22.end():], (), v23
        else:
            return None

    def check(self):
        warnings = self._check_pattern_startswith_slash()
        route = self._route
        if '(?P<' in route or route.startswith('^') or route.endswith('$'):
            warnings.append(Warning(
                "Your URL pattern {} has a route that contains '(?P<', begins "
                "with a '^', or ends with a '$'. This was likely an oversight "
                "when migrating to django.urls.path().".format(self.describe()),
                id='2_0.W001',
            ))
        return warnings

    def _compile(self, route):
        return re.compile(_route_to_regex(route, self._is_endpoint)[0])

    def __str__(self):
        return str(self._route)


class LocalePrefixPattern:
    def __init__(self, prefix_default_language=True):
        self.prefix_default_language = prefix_default_language
        self.converters = {}

    @property
    def regex(self):
        # This is only used by reverse() and cached in _reverse_dict.
        return re.compile(self.language_prefix)

    @property
    def language_prefix(self):
        language_code = get_language() or settings.LANGUAGE_CODE
        if language_code == settings.LANGUAGE_CODE and not self.prefix_default_language:
            return ''
        else:
            return '%s/' % language_code

    def match(self, path):
        language_prefix = self.language_prefix
        if path.startswith(language_prefix):
            return path[len(language_prefix):], (), {}
        return None

    def check(self):
        return []

    def describe(self):
        return "'{}'".format(self)

    def __str__(self):
        return self.language_prefix


class URLPattern:
    def __init__(self, pattern, callback, default_args=None, name=None):
        self.pattern = pattern
        self.callback = callback  # the view
        self.default_args = default_args or {}
        self.name = name

    def __repr__(self):
        return '<%s %s>' % (self.__class__.__name__, self.pattern.describe())

    def check(self):
        warnings = self._check_pattern_name()
        warnings.extend(self.pattern.check())
        return warnings

    def _check_pattern_name(self):
        """
        Check that the pattern name does not contain a colon.
        """
        if self.pattern.name is not None and ":" in self.pattern.name:
            warning = Warning(
                "Your URL pattern {} has a name including a ':'. Remove the colon, to "
                "avoid ambiguous namespace references.".format(self.pattern.describe()),
                id="urls.W003",
            )
            return [warning]
        else:
            return []

    def resolve(self, path):
        v27 = self.pattern.match(path)
        if v27:
            v28, v29, v30 = v27
            # Pass any extra_kwargs as **kwargs.
            v30.update(self.default_args)
            return ResolverMatch(self.callback, v29, v30, self.pattern.name, route=str(self.pattern))

    @cached_property
    def lookup_str(self):
        """
        A string that identifies the view (e.g. 'path.to.view_function' or
        'path.to.ClassBasedView').
        """
        v31 = self.callback
        if isinstance(v31, functools.partial):
            v31 = v31.func
        if not hasattr(v31, '__name__'):
            v32 = v31.__module__ + "." + v31.__class__.__name__
        else:
            v32 = v31.__module__ + "." + v31.__qualname__
        return v32


class URLResolver:
    def __init__(self, pattern, urlconf_name, default_kwargs=None, app_name=None, namespace=None):
        self.pattern = pattern
        # urlconf_name is the dotted Python path to the module defining
        # urlpatterns. It may also be an object with an urlpatterns attribute
        # or urlpatterns itself.
        self.urlconf_name = urlconf_name
        self.callback = None
        self.default_kwargs = default_kwargs or {}
        self.namespace = namespace
        self.app_name = app_name
        self._reverse_dict = {}
        self._namespace_dict = {}
        self._app_dict = {}
        # set of dotted paths to all functions and classes that are used in
        # urlpatterns
        self._callback_strs = set()
        self._populated = False
        self._local = Local()

    def __repr__(self):
        if not isinstance(self.urlconf_name, list) or not self.urlconf_name:
            v33 = repr(self.urlconf_name)
        else:
            # Don't bother to output the whole list, it can be huge
            v33 = '<%s list>' % self.urlconf_name[0].__class__.__name__
        return '<%s %s (%s:%s) %s>' % (
            self.__class__.__name__, v33, self.app_name,
            self.namespace, self.pattern.describe(),
        )

    def check(self):
        v34 = []
        for v35 in self.url_patterns:
            v34.extend(check_resolver(v35))
        v34.extend(self._check_custom_error_handlers())
        return v34 or self.pattern.check()

    def _check_custom_error_handlers(self):
        messages = []
        # All handlers take (request, exception) arguments except handler500
        # which takes (request).
        for status_code, num_parameters in [(400, 2), (403, 2), (404, 2), (500, 1)]:
            try:
                handler = self.resolve_error_handler(status_code)
            except (ImportError, ViewDoesNotExist) as e:
                path = getattr(self.urlconf_module, 'handler%s' % status_code)
                msg = (
                    "The custom handler{status_code} view '{path}' could not be imported."
                ).format(status_code=status_code, path=path)
                messages.append(Error(msg, hint=str(e), id='urls.E008'))
                continue
            signature = inspect.signature(handler)
            args = [None] * num_parameters
            try:
                signature.bind(*args)
            except TypeError:
                msg = (
                    "The custom handler{status_code} view '{path}' does not "
                    "take the correct number of arguments ({args})."
                ).format(
                    status_code=status_code,
                    path=handler.__module__ + '.' + handler.__qualname__,
                    args='request, exception' if num_parameters == 2 else 'request',
                )
                messages.append(Error(msg, id='urls.E007'))
        return messages

    def _populate(self):
        # Short-circuit if called recursively in this thread to prevent
        # infinite recursion. Concurrent threads may call this at the same
        # time and will need to continue, so set 'populating' on a
        # thread-local variable.
        if getattr(self._local, 'populating', False):
            return
        else:
            try:
                self._local.populating = True
                lookups = MultiValueDict()
                namespaces = {}
                apps = {}
                language_code = get_language()
                for url_pattern in reversed(self.url_patterns):
                    p_pattern = url_pattern.pattern.regex.pattern
                    if p_pattern.startswith('^'):
                        p_pattern = p_pattern[1:]
                    if not isinstance(url_pattern, URLPattern):  # url_pattern is a URLResolver.
                        url_pattern._populate()
                        if not url_pattern.app_name:
                            for name in url_pattern.reverse_dict:
                                for matches, pat, defaults, converters in url_pattern.reverse_dict.getlist(name):
                                    new_matches = normalize(p_pattern + pat)
                                    lookups.appendlist(
                                        name,
                                        (
                                            new_matches,
                                            p_pattern + pat,
                                            {**defaults, **url_pattern.default_kwargs},
                                            {**self.pattern.converters, **url_pattern.pattern.converters, **converters}
                                        )
                                    )
                            for namespace, (prefix, sub_pattern) in url_pattern.namespace_dict.items():
                                current_converters = url_pattern.pattern.converters
                                sub_pattern.pattern.converters.update(current_converters)
                                namespaces[namespace] = (p_pattern + prefix, sub_pattern)
                            for app_name, namespace_list in url_pattern.app_dict.items():
                                apps.setdefault(app_name, []).extend(namespace_list)
                        else:
                            apps.setdefault(url_pattern.app_name, []).append(url_pattern.namespace)
                            namespaces[url_pattern.namespace] = (p_pattern, url_pattern)
                        self._callback_strs.update(url_pattern._callback_strs)
                    else:
                        self._callback_strs.add(url_pattern.lookup_str)
                        bits = normalize(url_pattern.pattern.regex.pattern)
                        lookups.appendlist(
                            url_pattern.callback,
                            (bits, p_pattern, url_pattern.default_args, url_pattern.pattern.converters)
                        )
                        if url_pattern.name is not None:
                            lookups.appendlist(
                                url_pattern.name,
                                (bits, p_pattern, url_pattern.default_args, url_pattern.pattern.converters)
                            )
                self._namespace_dict[language_code] = namespaces
                self._app_dict[language_code] = apps
                self._reverse_dict[language_code] = lookups
                self._populated = True
            finally:
                self._local.populating = False

    @property
    def reverse_dict(self):
        v36 = get_language()
        if v36 not in self._reverse_dict:
            self._populate()
        return self._reverse_dict[v36]

    @property
    def namespace_dict(self):
        v37 = get_language()
        if v37 not in self._namespace_dict:
            self._populate()
        return self._namespace_dict[v37]

    @property
    def app_dict(self):
        v38 = get_language()
        if v38 not in self._app_dict:
            self._populate()
        return self._app_dict[v38]

    @staticmethod
    def _extend_tried(tried, pattern, sub_tried=None):
        if not (sub_tried is None):
            tried.extend([pattern, *t] for t in sub_tried)
        else:
            tried.append([pattern])

    @staticmethod
    def _join_route(route1, route2):
        """Join two routes, without the starting ^ in the second route."""
        if not route1:
            v39 = route2
        else:
            if route2.startswith('^'):
                route2 = route2[1:]
            v39 = route1 + route2
        return v39

    def _is_callback(self, name):
        if not self._populated:
            self._populate()
        if name in self._callback_strs:
            v40 = True
        else:
            v40 = False
        return v40

    def resolve(self, path):
        path = str(path)  # path may be a reverse_lazy object
        v41 = []
        v42 = self.pattern.match(path)
        if v42:
            v43, v44, v45 = v42
            for v46 in self.url_patterns:
                try:
                    v47 = v46.resolve(v43)
                except Resolver404 as e:
                    self._extend_tried(v41, v46, e.args[0].get('tried'))
                else:
                    if v47:
                        # Merge captured arguments in match with submatch
                        v48 = {**v45, **self.default_kwargs}
                        # Update the sub_match_dict with the kwargs from the sub_match.
                        v48.update(v47.kwargs)
                        # If there are *any* named groups, ignore all non-named groups.
                        # Otherwise, pass all non-named arguments as positional arguments.
                        v49 = v47.args
                        if not v48:
                            v49 = v44 + v47.args
                        if isinstance(v46, URLPattern):
                            v50 = ''
                        else:
                            v50 = str(v46.pattern)
                        self._extend_tried(v41, v46, v47.tried)
                        return ResolverMatch(
                            v47.func,
                            v49,
                            v48,
                            v47.url_name,
                            [self.app_name] + v47.app_names,
                            [self.namespace] + v47.namespaces,
                            self._join_route(v50, v47.route),
                            v41,
                        )
                    else:
                        v41.append([v46])
            raise Resolver404({'tried': v41, 'path': v43})
        else:
            raise Resolver404({'path': path})

    @cached_property
    def urlconf_module(self):
        if not isinstance(self.urlconf_name, str):
            v51 = self.urlconf_name
        else:
            v51 = import_module(self.urlconf_name)
        return v51

    @cached_property
    def url_patterns(self):
        # urlconf_module might be a valid set of patterns, so we default to it
        patterns = getattr(self.urlconf_module, "urlpatterns", self.urlconf_module)
        try:
            iter(patterns)
        except TypeError as e:
            msg = (
                "The included URLconf '{name}' does not appear to have any "
                "patterns in it. If you see valid patterns in the file then "
                "the issue is probably caused by a circular import."
            )
            raise ImproperlyConfigured(msg.format(name=self.urlconf_name)) from e
        return patterns

    def resolve_error_handler(self, view_type):
        callback = getattr(self.urlconf_module, 'handler%s' % view_type, None)
        if not callback:
            # No handler specified in file; use lazy import, since
            # django.conf.urls imports this file.
            from django.conf import urls
            callback = getattr(urls, 'handler%s' % view_type)
        return get_callable(callback)

    def reverse(self, lookup_view, *args, **kwargs):
        return self._reverse_with_prefix(lookup_view, '', *args, **kwargs)

    def _reverse_with_prefix(self, lookup_view, _prefix, *args, **kwargs):
        if args:
            if kwargs:
                raise ValueError("Don't mix *args and **kwargs in call to reverse()!")

        if not self._populated:
            self._populate()

        possibilities = self.reverse_dict.getlist(lookup_view)

        for possibility, pattern, defaults, converters in possibilities:
            for result, params in possibility:
                if not args:
                    if set(kwargs).symmetric_difference(params).difference(defaults):
                        continue
                    else:
                        if any(kwargs.get(k, v) != v for k, v in defaults.items()):
                            continue
                        else:
                            candidate_subs = kwargs
                else:
                    if len(args) != len(params):
                        continue
                    else:
                        candidate_subs = dict(zip(params, args))
                # Convert the candidate subs to text using Converter.to_url().
                text_candidate_subs = {}
                match = True
                for k, v in candidate_subs.items():
                    if not (k in converters):
                        text_candidate_subs[k] = str(v)
                    else:
                        try:
                            text_candidate_subs[k] = converters[k].to_url(v)
                        except ValueError:
                            match = False
                            break
                if not match:
                    continue
                else:
                    # WSGI provides decoded URLs, without %xx escapes, and the URL
                    # resolver operates on such URLs. First substitute arguments
                    # without quoting to build a decoded URL and look for a match.
                    # Then, if we have a match, redo the substitution with quoted
                    # arguments in order to return a properly encoded URL.
                    candidate_pat = _prefix.replace('%', '%%') + result
                    if re.search('^%s%s' % (re.escape(_prefix), pattern), candidate_pat % text_candidate_subs):
                        # safe characters from `pchar` definition of RFC 3986
                        url = quote(candidate_pat % text_candidate_subs, safe=RFC3986_SUBDELIMS + '/~:@')
                        # Don't allow construction of scheme relative urls.
                        return escape_leading_slashes(url)
        # lookup_view can be URL name or callable, but callables are not
        # friendly in error messages.
        m = getattr(lookup_view, '__module__', None)
        n = getattr(lookup_view, '__name__', None)
        if not m is not None or not n is not None:
            lookup_view_s = lookup_view
        else:
            lookup_view_s = "%s.%s" % (m, n)

        patterns = [pattern for (_, pattern, _, _) in possibilities]
        if not patterns:
            msg = (
                "Reverse for '%(view)s' not found. '%(view)s' is not "
                "a valid view function or pattern name." % {'view': lookup_view_s}
            )
        else:
            if args:
                arg_msg = "arguments '%s'" % (args,)
            else:
                if not kwargs:
                    arg_msg = "no arguments"
                else:
                    arg_msg = "keyword arguments '%s'" % kwargs
            msg = (
                "Reverse for '%s' with %s not found. %d pattern(s) tried: %s" %
                (lookup_view_s, arg_msg, len(patterns), patterns)
            )
        raise NoReverseMatch(msg)
