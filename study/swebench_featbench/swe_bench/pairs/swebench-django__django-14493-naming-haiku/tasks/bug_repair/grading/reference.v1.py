import hashlib
import json
import os
import posixpath
import re
from urllib.parse import unquote, urldefrag, urlsplit, urlunsplit

from django.conf import settings
from django.contrib.staticfiles.utils import check_settings, matches_patterns
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage, get_storage_class
from django.utils.functional import LazyObject


class StaticFilesStorage(FileSystemStorage):
    """
    Standard file system storage for static files.

    The defaults for ``location`` and ``base_url`` are
    ``STATIC_ROOT`` and ``STATIC_URL``.
    """
    def __init__(self, location=None, base_url=None, *args, **kwargs):
        if location is None:
            location = settings.STATIC_ROOT
        if base_url is None:
            base_url = settings.STATIC_URL
        check_settings(base_url)
        super().__init__(location, base_url, *args, **kwargs)
        # FileSystemStorage fallbacks to MEDIA_ROOT when location
        # is empty, so we restore the empty value.
        if not location:
            self.base_location = None
            self.location = None

    def path(self, name):
        if not self.location:
            raise ImproperlyConfigured("You're using the staticfiles app "
                                       "without having set the STATIC_ROOT "
                                       "setting to a filesystem path.")
        return super().path(name)


class HashedFilesMixin:
    default_template = """url("%(url)s")"""
    max_post_process_passes = 5
    patterns = (
        ("*.css", (
            r"""(?P<matched>url\(['"]{0,1}\s*(?P<url>.*?)["']{0,1}\))""",
            (
                r"""(?P<matched>@import\s*["']\s*(?P<url>.*?)["'])""",
                """@import url("%(url)s")""",
            ),
        )),
        ('*.js', (
            (
                r'(?P<matched>)^(//# (?-i:sourceMappingURL)=(?P<url>.*))$',
                '//# sourceMappingURL=%(url)s',
            ),
            (
                r"""(?P<matched>import\s+(?s:(?P<imports>.*?))\s*from\s*["'](?P<url>.*?)["'])""",
                'import %(imports)s from "%(url)s"',
            ),
            (
                r"""(?P<matched>export\s+(?s:(?P<exports>.*?))\s*from\s*["'](?P<url>.*?)["'])""",
                'export %(exports)s from "%(url)s"',
            ),
            (r"""(?P<matched>import\(["'](?P<url>.*?)["']\))""", 'import("%(url)s")'),
        )),
    )
    keep_intermediate_files = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._patterns = {}
        self.hashed_files = {}
        for k, v in self.patterns:
            for p in v:
                if isinstance(p, (tuple, list)):
                    p, t = p
                else:
                    t = self.default_template
                c = re.compile(p, re.IGNORECASE)
                self._patterns.setdefault(k, []).append((c, t))

    def file_hash(self, name, content=None):
        """
        Return a hash of the file with the given name and optional content.
        """
        if content is None:
            return None
        h = hashlib.md5()
        for c in content.chunks():
            h.update(c)
        return h.hexdigest()[:12]

    def hashed_name(self, name, content=None, filename=None):
        # `filename` is the name of file to hash if `content` isn't given.
        # `name` is the base name to construct the new hashed filename from.
        pr = urlsplit(unquote(name))
        s = pr.path.strip()
        filename = (filename and urlsplit(unquote(filename)).path.strip()) or s
        flag = content is None
        if flag:
            if not self.exists(filename):
                raise ValueError("The file '%s' could not be found with %r." % (filename, self))
            try:
                content = self.open(filename)
            except OSError:
                # Handle directory paths and fragments
                return name
        try:
            d = self.file_hash(s, content)
        finally:
            if flag:
                content.close()
        x, filename = os.path.split(s)
        y, t = os.path.splitext(filename)
        d = ('.%s' % d) if d else ''
        res = os.path.join(x, "%s%s%s" %
                           (y, d, t))
        lst = list(pr)
        lst[2] = res
        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        if '?#' in name and not lst[3]:
            lst[2] += '?'
        return urlunsplit(lst)

    def _url(self, hashed_name_func, name, force=False, hashed_files=None):
        """
        Return the non-hashed URL in DEBUG mode.
        """
        if settings.DEBUG and not force:
            v, f = name, ''
        else:
            c, f = urldefrag(name)
            if urlsplit(c).path.endswith('/'):  # don't hash paths
                v = name
            else:
                a = (c,)
                if hashed_files is not None:
                    a += (hashed_files,)
                v = hashed_name_func(*a)

        u = super().url(v)

        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        q = '?#' in name  # [sic!]
        if f or q:
            w = list(urlsplit(u))
            if f and not w[4]:
                w[4] = f
            if q and not w[3]:
                w[2] += '?'
            u = urlunsplit(w)

        return unquote(u)

    def url(self, name, force=False):
        """
        Return the non-hashed URL in DEBUG mode.
        """
        return self._url(self.stored_name, name, force)

    def url_converter(self, name, hashed_files, template=None):
        """
        Return the custom URL converter for the given file name.
        """
        if template is None:
            template = self.default_template

        def converter(matchobj):
            """
            Convert the matched URL to a normalized and hashed URL.

            This requires figuring out which files the matched URL resolves
            to and calling the url() method of the storage.
            """
            g = matchobj.groupdict()
            m = g['matched']
            u = g['url']

            # Ignore absolute/protocol-relative and data-uri URLs.
            if re.match(r'^[a-z]+:', u):
                return m

            # Ignore absolute URLs that don't point to a static file (dynamic
            # CSS / JS?). Note that STATIC_URL cannot be empty.
            if u.startswith('/') and not u.startswith(settings.STATIC_URL):
                return m

            # Strip off the fragment so a path-like fragment won't interfere.
            p, f = urldefrag(u)

            if p.startswith('/'):
                # Otherwise the condition above would have returned prematurely.
                assert p.startswith(settings.STATIC_URL)
                t1 = p[len(settings.STATIC_URL):]
            else:
                # We're using the posixpath module to mix paths and URLs conveniently.
                s = name if os.sep == '/' else name.replace(os.sep, '/')
                t1 = posixpath.join(posixpath.dirname(s), p)

            # Determine the hashed name of the target file with the storage backend.
            h = self._url(
                self._stored_name, unquote(t1),
                force=True, hashed_files=hashed_files,
            )

            t2 = '/'.join(p.split('/')[:-1] + h.split('/')[-1:])

            # Restore the fragment that was stripped off earlier.
            if f:
                t2 += ('?#' if '?#' in u else '#') + f

            # Return the hashed version to the file
            g['url'] = unquote(t2)
            return template % g

        return converter

    def post_process(self, paths, dry_run=False, **options):
        """
        Post process the given dictionary of files (called from collectstatic).

        Processing is actually two separate operations:

        1. renaming files to include a hash of their content for cache-busting,
           and copying those files to the target storage.
        2. adjusting files which contain references to other files so they
           refer to the cache-busting filenames.

        If either of these are performed on a file, then that file is considered
        post-processed.
        """
        # don't even dare to process the files if we're in dry run mode
        if dry_run:
            return

        # where to store the new paths
        hashed_files = {}

        # build a list of adjustable files
        adjustable_paths = [
            path for path in paths
            if matches_patterns(path, self._patterns)
        ]

        # Adjustable files to yield at end, keyed by the original path.
        processed_adjustable_paths = {}

        # Do a single pass first. Post-process all files once, yielding not
        # adjustable files and exceptions, and collecting adjustable files.
        for name, hashed_name, processed, _ in self._post_process(paths, adjustable_paths, hashed_files):
            if name not in adjustable_paths or isinstance(processed, Exception):
                yield name, hashed_name, processed
            else:
                processed_adjustable_paths[name] = (name, hashed_name, processed)

        paths = {path: paths[path] for path in adjustable_paths}
        substitutions = False

        for i in range(self.max_post_process_passes):
            substitutions = False
            for name, hashed_name, processed, subst in self._post_process(paths, adjustable_paths, hashed_files):
                # Overwrite since hashed_name may be newer.
                processed_adjustable_paths[name] = (name, hashed_name, processed)
                substitutions = substitutions or subst

            if not substitutions:
                break

        if substitutions:
            yield 'All', None, RuntimeError('Max post-process passes exceeded.')

        # Store the processed paths
        self.hashed_files.update(hashed_files)

        # Yield adjustable files with final, hashed name.
        yield from processed_adjustable_paths.values()

    def _post_process(self, paths, adjustable_paths, hashed_files):
        # Sort the files by directory level
        def path_level(name):
            return len(name.split(os.sep))

        for n in sorted(paths, key=path_level, reverse=True):
            substitutions = True
            # use the original, local file, not the copied-but-unprocessed
            # file, which might be somewhere far away, like S3
            o, q = paths[n]
            with o.open(q) as f:
                c = self.clean_name(n)
                k = self.hash_key(c)

                # generate the hash with the original content, even for
                # adjustable files.
                if k not in hashed_files:
                    h = self.hashed_name(n, f)
                else:
                    h = hashed_files[k]

                # then get the original's file content..
                if hasattr(f, 'seek'):
                    f.seek(0)

                ex = self.exists(h)
                pc = False

                # ..to apply each replacement pattern to the content
                if n in adjustable_paths:
                    oh = h
                    t = f.read().decode('utf-8')
                    for x, y in self._patterns.items():
                        if matches_patterns(q, (x,)):
                            for pa, tp in y:
                                cv = self.url_converter(n, hashed_files, tp)
                                try:
                                    t = pa.sub(cv, t)
                                except ValueError as er:
                                    yield n, None, er, False
                    if ex:
                        self.delete(h)
                    # then save the processed result
                    cf = ContentFile(t.encode())
                    if self.keep_intermediate_files:
                        # Save intermediate file for reference
                        self._save(h, cf)
                    h = self.hashed_name(n, cf)

                    if self.exists(h):
                        self.delete(h)

                    sv = self._save(h, cf)
                    h = self.clean_name(sv)
                    # If the file hash stayed the same, this file didn't change
                    if oh == h:
                        substitutions = False
                    pc = True

                if not pc:
                    # or handle the case in which neither processing nor
                    # a change to the original file happened
                    if not ex:
                        pc = True
                        sv = self._save(h, f)
                        h = self.clean_name(sv)

                # and then set the cache accordingly
                hashed_files[k] = h

                yield n, h, pc, substitutions

    def clean_name(self, name):
        return name.replace('\\', '/')

    def hash_key(self, name):
        return name

    def _stored_name(self, name, hashed_files):
        # Normalize the path to avoid multiple names for the same file like
        # ../foo/bar.css and ../foo/../foo/bar.css which normalize to the same
        # path.
        name = posixpath.normpath(name)
        c = self.clean_name(name)
        k = self.hash_key(c)
        v = hashed_files.get(k)
        if v is None:
            v = self.clean_name(self.hashed_name(name))
        return v

    def stored_name(self, name):
        cleaned_name = self.clean_name(name)
        hash_key = self.hash_key(cleaned_name)
        cache_name = self.hashed_files.get(hash_key)
        if cache_name:
            return cache_name
        # No cached name found, recalculate it from the files.
        intermediate_name = name
        for i in range(self.max_post_process_passes + 1):
            cache_name = self.clean_name(
                self.hashed_name(name, content=None, filename=intermediate_name)
            )
            if intermediate_name == cache_name:
                # Store the hashed name if there was a miss.
                self.hashed_files[hash_key] = cache_name
                return cache_name
            else:
                # Move on to the next intermediate file.
                intermediate_name = cache_name
        # If the cache name can't be determined after the max number of passes,
        # the intermediate files on disk may be corrupt; avoid an infinite loop.
        raise ValueError("The name '%s' could not be hashed with %r." % (name, self))


class ManifestFilesMixin(HashedFilesMixin):
    manifest_version = '1.0'  # the manifest format standard
    manifest_name = 'staticfiles.json'
    manifest_strict = True
    keep_intermediate_files = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.hashed_files = self.load_manifest()

    def read_manifest(self):
        try:
            with self.open(self.manifest_name) as m:
                return m.read().decode()
        except FileNotFoundError:
            return None

    def load_manifest(self):
        c = self.read_manifest()
        if c is None:
            return {}
        try:
            s = json.loads(c)
        except json.JSONDecodeError:
            pass
        else:
            v = s.get('version')
            if v == '1.0':
                return s.get('paths', {})
        raise ValueError("Couldn't load manifest '%s' (version %s)" %
                         (self.manifest_name, self.manifest_version))

    def post_process(self, *args, **kwargs):
        self.hashed_files = {}
        yield from super().post_process(*args, **kwargs)
        if not kwargs.get('dry_run'):
            self.save_manifest()

    def save_manifest(self):
        p = {'paths': self.hashed_files, 'version': self.manifest_version}
        if self.exists(self.manifest_name):
            self.delete(self.manifest_name)
        c = json.dumps(p).encode()
        self._save(self.manifest_name, ContentFile(c))

    def stored_name(self, name):
        pr = urlsplit(unquote(name))
        s = pr.path.strip()
        k = self.hash_key(s)
        v = self.hashed_files.get(k)
        if v is None:
            if self.manifest_strict:
                raise ValueError("Missing staticfiles manifest entry for '%s'" % s)
            v = self.clean_name(self.hashed_name(name))
        lst = list(pr)
        lst[2] = v
        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        if '?#' in name and not lst[3]:
            lst[2] += '?'
        return urlunsplit(lst)


class ManifestStaticFilesStorage(ManifestFilesMixin, StaticFilesStorage):
    """
    A static file system storage backend which also saves
    hashed copies of the files it saves.
    """
    pass


class ConfiguredStorage(LazyObject):
    def _setup(self):
        self._wrapped = get_storage_class(settings.STATICFILES_STORAGE)()


staticfiles_storage = ConfiguredStorage()
