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
        self.app_names = [y for y in app_names if y] if app_names else []
        self.app_name = ':'.join(self.app_names)
        self.namespaces = [y for y in namespaces if y] if namespaces else []
        self.namespace = ':'.join(self.namespaces)

        if not hasattr(func, '__name__'):
            # A class-based view
            self._func_path = func.__class__.__module__ + '.' + func.__class__.__name__
        else:
            # A function-based view
            self._func_path = func.__module__ + '.' + func.__name__

        tmp = url_name or self._func_path
        self.view_name = ':'.join(self.namespaces + [tmp])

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
    obj = RegexPattern(ns_pattern)
    obj.converters = dict(converters)
    res = URLResolver(obj, resolver.url_patterns)
    return URLResolver(RegexPattern(r'^/'), [res])


class LocaleRegexDescriptor:
    def __init__(self, attr):
        self.attr = attr

    def __get__(self, instance, cls=None):
        """
        Return a compiled regular expression based on the active language.
        """
        if instance is None:
            return self
        # As a performance optimization, if the given regex string is a regular
        # string (not a lazily-translated string proxy), compile it once and
        # avoid per-language compilation.
        val = getattr(instance, self.attr)
        if isinstance(val, str):
            instance.__dict__['regex'] = instance._compile(val)
            return instance.__dict__['regex']
        code = get_language()
        if code not in instance._regex_dict:
            instance._regex_dict[code] = instance._compile(str(val))
        return instance._regex_dict[code]


class CheckURLMixin:
    def describe(self):
        """
        Format the URL pattern for display in warning messages.
        """
        res = "'{}'".format(self)
        if self.name:
            res += " [name='{}']".format(self.name)
        return res

    def _check_pattern_startswith_slash(self):
        """
        Check that the pattern does not begin with a forward slash.
        """
        s = self.regex.pattern
        if not settings.APPEND_SLASH:
            # Skip check as it can be useful to start a URL pattern with a slash
            # when APPEND_SLASH=False.
            return []
        if s.startswith(('/', '^/', '^\\/')) and not s.endswith('/'):
            w = Warning(
                "Your URL pattern {} has a route beginning with a '/'. Remove this "
                "slash as it is unnecessary. If this pattern is targeted in an "
                "include(), ensure the include() pattern has a trailing '/'.".format(
                    self.describe()
                ),
                id="urls.W002",
            )
            return [w]
        else:
            return []


class RegexPattern(CheckURLMixin):
    regex = LocaleRegexDescriptor('_regex')

    def __init__(self, regex, name=None, is_endpoint=False):
        self._regex = regex
        self._regex_dict = {}
        self._is_endpoint = is_endpoint
        self.name = name
        self.converters = {}

    def match(self, path):
        m = self.regex.search(path)
        if m:
            # If there are any named groups, use those as kwargs, ignoring
            # non-named groups. Otherwise, pass all non-named arguments as
            # positional arguments.
            d = m.groupdict()
            t = () if d else m.groups()
            d = {x: y for x, y in d.items() if y is not None}
            return path[m.end():], t, d
        return None

    def check(self):
        res = []
        res.extend(self._check_pattern_startswith_slash())
        if not self._is_endpoint:
            res.extend(self._check_include_trailing_dollar())
        return res

    def _check_include_trailing_dollar(self):
        s = self.regex.pattern
        if s.endswith('$') and not s.endswith(r'\$'):
            return [Warning(
                "Your URL pattern {} uses include with a route ending with a '$'. "
                "Remove the dollar from the route to avoid problems including "
                "URLs.".format(self.describe()),
                id='urls.W001',
            )]
        else:
            return []

    def _compile(self, regex):
        """Compile and return the given regular expression."""
        try:
            return re.compile(regex)
        except re.error as err:
            raise ImproperlyConfigured(
                '"%s" is not a valid regular expression: %s' % (regex, err)
            ) from err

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
    orig = route
    lst = ['^']
    d = {}
    while True:
        m = _PATH_PARAMETER_COMPONENT_RE.search(route)
        if not m:
            lst.append(re.escape(route))
            break
        elif not set(m.group()).isdisjoint(string.whitespace):
            raise ImproperlyConfigured(
                "URL route '%s' cannot contain whitespace in angle brackets "
                "<…>." % orig
            )
        lst.append(re.escape(route[:m.start()]))
        route = route[m.end():]
        n = m['parameter']
        if not n.isidentifier():
            raise ImproperlyConfigured(
                "URL route '%s' uses parameter name %r which isn't a valid "
                "Python identifier." % (orig, n)
            )
        s = m['converter']
        if s is None:
            # If a converter isn't specified, the default is `str`.
            s = 'str'
        try:
            c = get_converter(s)
        except KeyError as err:
            raise ImproperlyConfigured(
                'URL route %r uses invalid converter %r.'
                % (orig, s)
            ) from err
        d[n] = c
        lst.append('(?P<' + n + '>' + c.regex + ')')
    if is_endpoint:
        lst.append('$')
    return ''.join(lst), d


class RoutePattern(CheckURLMixin):
    regex = LocaleRegexDescriptor('_route')

    def __init__(self, route, name=None, is_endpoint=False):
        self._route = route
        self._regex_dict = {}
        self._is_endpoint = is_endpoint
        self.name = name
        self.converters = _route_to_regex(str(route), is_endpoint)[1]

    def match(self, path):
        m = self.regex.search(path)
        if m:
            # RoutePattern doesn't allow non-named groups so args are ignored.
            d = m.groupdict()
            for x, y in d.items():
                c = self.converters[x]
                try:
                    d[x] = c.to_python(y)
                except ValueError:
                    return None
            return path[m.end():], (), d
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
        m = self.pattern.match(path)
        if m:
            p, t, d = m
            # Pass any extra_kwargs as **kwargs.
            d.update(self.default_args)
            return ResolverMatch(self.callback, t, d, self.pattern.name, route=str(self.pattern))

    @cached_property
    def lookup_str(self):
        """
        A string that identifies the view (e.g. 'path.to.view_function' or
        'path.to.ClassBasedView').
        """
        obj = self.callback
        if isinstance(obj, functools.partial):
            obj = obj.func
        if not hasattr(obj, '__name__'):
            return obj.__module__ + "." + obj.__class__.__name__
        return obj.__module__ + "." + obj.__qualname__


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
        if isinstance(self.urlconf_name, list) and self.urlconf_name:
            # Don't bother to output the whole list, it can be huge
            s = '<%s list>' % self.urlconf_name[0].__class__.__name__
        else:
            s = repr(self.urlconf_name)
        return '<%s %s (%s:%s) %s>' % (
            self.__class__.__name__, s, self.app_name,
            self.namespace, self.pattern.describe(),
        )

    def check(self):
        res = []
        for p in self.url_patterns:
            res.extend(check_resolver(p))
        res.extend(self._check_custom_error_handlers())
        return res or self.pattern.check()

    def _check_custom_error_handlers(self):
        res = []
        # All handlers take (request, exception) arguments except handler500
        # which takes (request).
        for code, n in [(400, 2), (403, 2), (404, 2), (500, 1)]:
            try:
                h = self.resolve_error_handler(code)
            except (ImportError, ViewDoesNotExist) as err:
                p = getattr(self.urlconf_module, 'handler%s' % code)
                m = (
                    "The custom handler{status_code} view '{path}' could not be imported."
                ).format(status_code=code, path=p)
                res.append(Error(m, hint=str(err), id='urls.E008'))
                continue
            sg = inspect.signature(h)
            t = [None] * n
            try:
                sg.bind(*t)
            except TypeError:
                m = (
                    "The custom handler{status_code} view '{path}' does not "
                    "take the correct number of arguments ({args})."
                ).format(
                    status_code=code,
                    path=h.__module__ + '.' + h.__qualname__,
                    args='request, exception' if n == 2 else 'request',
                )
                res.append(Error(m, id='urls.E007'))
        return res

    def _populate(self):
        # Short-circuit if called recursively in this thread to prevent
        # infinite recursion. Concurrent threads may call this at the same
        # time and will need to continue, so set 'populating' on a
        # thread-local variable.
        if getattr(self._local, 'populating', False):
            return
        try:
            self._local.populating = True
            res = MultiValueDict()
            d = {}
            obj = {}
            s = get_language()
            for item in reversed(self.url_patterns):
                tmp = item.pattern.regex.pattern
                if tmp.startswith('^'):
                    tmp = tmp[1:]
                if isinstance(item, URLPattern):
                    self._callback_strs.add(item.lookup_str)
                    t1 = normalize(item.pattern.regex.pattern)
                    res.appendlist(
                        item.callback,
                        (t1, tmp, item.default_args, item.pattern.converters)
                    )
                    if item.name is not None:
                        res.appendlist(
                            item.name,
                            (t1, tmp, item.default_args, item.pattern.converters)
                        )
                else:  # item is a URLResolver.
                    item._populate()
                    if item.app_name:
                        obj.setdefault(item.app_name, []).append(item.namespace)
                        d[item.namespace] = (tmp, item)
                    else:
                        for n in item.reverse_dict:
                            for t2, val, x, y in item.reverse_dict.getlist(n):
                                z = normalize(tmp + val)
                                res.appendlist(
                                    n,
                                    (
                                        z,
                                        tmp + val,
                                        {**x, **item.default_kwargs},
                                        {**self.pattern.converters, **item.pattern.converters, **y}
                                    )
                                )
                        for k, (p, q) in item.namespace_dict.items():
                            w = item.pattern.converters
                            q.pattern.converters.update(w)
                            d[k] = (tmp + p, q)
                        for app, lst in item.app_dict.items():
                            obj.setdefault(app, []).extend(lst)
                    self._callback_strs.update(item._callback_strs)
            self._namespace_dict[s] = d
            self._app_dict[s] = obj
            self._reverse_dict[s] = res
            self._populated = True
        finally:
            self._local.populating = False

    @property
    def reverse_dict(self):
        s = get_language()
        if s not in self._reverse_dict:
            self._populate()
        return self._reverse_dict[s]

    @property
    def namespace_dict(self):
        s = get_language()
        if s not in self._namespace_dict:
            self._populate()
        return self._namespace_dict[s]

    @property
    def app_dict(self):
        s = get_language()
        if s not in self._app_dict:
            self._populate()
        return self._app_dict[s]

    @staticmethod
    def _extend_tried(tried, pattern, sub_tried=None):
        if sub_tried is None:
            tried.append([pattern])
        else:
            tried.extend([pattern, *x] for x in sub_tried)

    @staticmethod
    def _join_route(route1, route2):
        """Join two routes, without the starting ^ in the second route."""
        if not route1:
            return route2
        if route2.startswith('^'):
            route2 = route2[1:]
        return route1 + route2

    def _is_callback(self, name):
        if not self._populated:
            self._populate()
        return name in self._callback_strs

    def resolve(self, path):
        path = str(path)  # path may be a reverse_lazy object
        res = []
        m = self.pattern.match(path)
        if m:
            p, t, d = m
            for item in self.url_patterns:
                try:
                    r = item.resolve(p)
                except Resolver404 as err:
                    self._extend_tried(res, item, err.args[0].get('tried'))
                else:
                    if r:
                        # Merge captured arguments in match with submatch
                        u = {**d, **self.default_kwargs}
                        # Update the sub_match_dict with the kwargs from the sub_match.
                        u.update(r.kwargs)
                        # If there are *any* named groups, ignore all non-named groups.
                        # Otherwise, pass all non-named arguments as positional arguments.
                        v = r.args
                        if not u:
                            v = t + r.args
                        w = '' if isinstance(item, URLPattern) else str(item.pattern)
                        self._extend_tried(res, item, r.tried)
                        return ResolverMatch(
                            r.func,
                            v,
                            u,
                            r.url_name,
                            [self.app_name] + r.app_names,
                            [self.namespace] + r.namespaces,
                            self._join_route(w, r.route),
                            res,
                        )
                    res.append([item])
            raise Resolver404({'tried': res, 'path': p})
        raise Resolver404({'path': path})

    @cached_property
    def urlconf_module(self):
        if isinstance(self.urlconf_name, str):
            return import_module(self.urlconf_name)
        else:
            return self.urlconf_name

    @cached_property
    def url_patterns(self):
        # urlconf_module might be a valid set of patterns, so we default to it
        p = getattr(self.urlconf_module, "urlpatterns", self.urlconf_module)
        try:
            iter(p)
        except TypeError as err:
            m = (
                "The included URLconf '{name}' does not appear to have any "
                "patterns in it. If you see valid patterns in the file then "
                "the issue is probably caused by a circular import."
            )
            raise ImproperlyConfigured(m.format(name=self.urlconf_name)) from err
        return p

    def resolve_error_handler(self, view_type):
        h = getattr(self.urlconf_module, 'handler%s' % view_type, None)
        if not h:
            # No handler specified in file; use lazy import, since
            # django.conf.urls imports this file.
            from django.conf import urls
            h = getattr(urls, 'handler%s' % view_type)
        return get_callable(h)

    def reverse(self, lookup_view, *args, **kwargs):
        return self._reverse_with_prefix(lookup_view, '', *args, **kwargs)

    def _reverse_with_prefix(self, lookup_view, _prefix, *args, **kwargs):
        if args and kwargs:
            raise ValueError("Don't mix *args and **kwargs in call to reverse()!")

        if not self._populated:
            self._populate()

        lst = self.reverse_dict.getlist(lookup_view)

        for s, obj, d, c in lst:
            for r, p in s:
                if args:
                    if len(args) != len(p):
                        continue
                    t = dict(zip(p, args))
                else:
                    if set(kwargs).symmetric_difference(p).difference(d):
                        continue
                    if any(kwargs.get(x, y) != y for x, y in d.items()):
                        continue
                    t = kwargs
                # Convert the candidate subs to text using Converter.to_url().
                u = {}
                flag = True
                for x, y in t.items():
                    if x in c:
                        try:
                            u[x] = c[x].to_url(y)
                        except ValueError:
                            flag = False
                            break
                    else:
                        u[x] = str(y)
                if not flag:
                    continue
                # WSGI provides decoded URLs, without %xx escapes, and the URL
                # resolver operates on such URLs. First substitute arguments
                # without quoting to build a decoded URL and look for a match.
                # Then, if we have a match, redo the substitution with quoted
                # arguments in order to return a properly encoded URL.
                tmp = _prefix.replace('%', '%%') + r
                if re.search('^%s%s' % (re.escape(_prefix), obj), tmp % u):
                    # safe characters from `pchar` definition of RFC 3986
                    res = quote(tmp % u, safe=RFC3986_SUBDELIMS + '/~:@')
                    # Don't allow construction of scheme relative urls.
                    return escape_leading_slashes(res)
        # lookup_view can be URL name or callable, but callables are not
        # friendly in error messages.
        a = getattr(lookup_view, '__module__', None)
        b = getattr(lookup_view, '__name__', None)
        if a is not None and b is not None:
            txt = "%s.%s" % (a, b)
        else:
            txt = lookup_view

        pats = [obj for (q, obj, q, q) in lst]
        if pats:
            if args:
                val = "arguments '%s'" % (args,)
            elif kwargs:
                val = "keyword arguments '%s'" % kwargs
            else:
                val = "no arguments"
            out = (
                "Reverse for '%s' with %s not found. %d pattern(s) tried: %s" %
                (txt, val, len(pats), pats)
            )
        else:
            out = (
                "Reverse for '%(view)s' not found. '%(view)s' is not "
                "a valid view function or pattern name." % {'view': txt}
            )
        raise NoReverseMatch(out)
