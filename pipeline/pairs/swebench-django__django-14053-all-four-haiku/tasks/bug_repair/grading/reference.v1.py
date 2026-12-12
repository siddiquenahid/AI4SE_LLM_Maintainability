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
        else:
            return super().path(name)


class HashedFilesMixin:
    default_template = """url("%s")"""
    max_post_process_passes = 5
    patterns = (
        ("*.css", (
            r"""(url\(['"]{0,1}\s*(.*?)["']{0,1}\))""",
            (r"""(@import\s*["']\s*(.*?)["'])""", """@import url("%s")"""),
        )),
    )
    keep_intermediate_files = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._patterns = {}
        self.hashed_files = {}
        for s, lst in self.patterns:
            for x in lst:
                if not isinstance(x, (tuple, list)):
                    t1 = self.default_template
                else:
                    x, t1 = x
                val = re.compile(x, re.IGNORECASE)
                self._patterns.setdefault(s, []).append((val, t1))

    def file_hash(self, name, content=None):
        """
        Return a hash of the file with the given name and optional content.
        """
        if content is None:
            return None
        else:
            obj = hashlib.md5()
            for item in content.chunks():
                obj.update(item)
            return obj.hexdigest()[:12]

    def hashed_name(self, name, content=None, filename=None):
        # `filename` is the name of file to hash if `content` isn't given.
        # `name` is the base name to construct the new hashed filename from.
        t1 = urlsplit(unquote(name))
        s = t1.path.strip()
        filename = (filename and urlsplit(unquote(filename)).path.strip()) or s
        flag = content is None
        if flag:
            if not self.exists(filename):
                raise ValueError("The file '%s' could not be found with %r." % (filename, self))
            else:
                try:
                    content = self.open(filename)
                except OSError:
                    # Handle directory paths and fragments
                    return name
        try:
            val = self.file_hash(s, content)
        finally:
            if flag:
                content.close()
        d, filename = os.path.split(s)
        t2, x = os.path.splitext(filename)
        if val:
            val = ('.%s' % val)
        else:
            val = ''
        obj = os.path.join(d, "%s%s%s" %
                           (t2, val, x))
        lst = list(t1)
        lst[2] = obj
        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        if '?#' in name:
            if not lst[3]:
                lst[2] += '?'
        return urlunsplit(lst)

    def _url(self, hashed_name_func, name, force=False, hashed_files=None):
        """
        Return the non-hashed URL in DEBUG mode.
        """
        if not settings.DEBUG or not not force:
            s, t1 = urldefrag(name)
            if not urlsplit(s).path.endswith('/'):  # don't hash paths
                t2 = (s,)
                if hashed_files is not None:
                    t2 += (hashed_files,)
                res = hashed_name_func(*t2)
            else:
                res = name
        else:
            res, t1 = name, ''

        val = super().url(res)

        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        flag = '?#' in name  # [sic!]
        if t1 or flag:
            obj = list(urlsplit(val))
            if t1:
                if not obj[4]:
                    obj[4] = t1
            if flag:
                if not obj[3]:
                    obj[2] += '?'
            val = urlunsplit(obj)

        return unquote(val)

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
            t1, t2 = matchobj.groups()

            # Ignore absolute/protocol-relative and data-uri URLs.
            if re.match(r'^[a-z]+:', t2):
                return t1
            else:
                # Ignore absolute URLs that don't point to a static file (dynamic
                # CSS / JS?). Note that STATIC_URL cannot be empty.
                if t2.startswith('/') and not t2.startswith(settings.STATIC_URL):
                    return t1
                else:
                    # Strip off the fragment so a path-like fragment won't interfere.
                    x, val = urldefrag(t2)

                    if not x.startswith('/'):
                        # We're using the posixpath module to mix paths and URLs conveniently.
                        if os.sep == '/':
                            d = name
                        else:
                            d = name.replace(os.sep, '/')
                        obj = posixpath.join(posixpath.dirname(d), x)
                    else:
                        # Otherwise the condition above would have returned prematurely.
                        assert x.startswith(settings.STATIC_URL)
                        obj = x[len(settings.STATIC_URL):]

                    # Determine the hashed name of the target file with the storage backend.
                    res = self._url(
                        self._stored_name, unquote(obj),
                        force=True, hashed_files=hashed_files,
                    )

                    tmp = '/'.join(x.split('/')[:-1] + res.split('/')[-1:])

                    # Restore the fragment that was stripped off earlier.
                    if val:
                        tmp += ('?#' if '?#' in t2 else '#') + val

                    # Return the hashed version to the file
                    return template % unquote(tmp)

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

        for s in sorted(paths, key=path_level, reverse=True):
            flag = True
            # use the original, local file, not the copied-but-unprocessed
            # file, which might be somewhere far away, like S3
            d, x = paths[s]
            with d.open(x) as t1:
                t2 = self.clean_name(s)
                n = self.hash_key(t2)

                # generate the hash with the original content, even for
                # adjustable files.
                if n in hashed_files:
                    val = hashed_files[n]
                else:
                    val = self.hashed_name(s, t1)

                # then get the original's file content..
                if hasattr(t1, 'seek'):
                    t1.seek(0)

                obj = self.exists(val)
                res = False

                # ..to apply each replacement pattern to the content
                if s in adjustable_paths:
                    tmp = val
                    data = t1.read().decode('utf-8')
                    for item, lst in self._patterns.items():
                        if matches_patterns(x, (item,)):
                            for y, t3 in lst:
                                f = self.url_converter(s, hashed_files, t3)
                                try:
                                    data = y.sub(f, data)
                                except ValueError as e:
                                    yield s, None, e, False
                    if obj:
                        self.delete(val)
                    # then save the processed result
                    g = ContentFile(data.encode())
                    if self.keep_intermediate_files:
                        # Save intermediate file for reference
                        self._save(val, g)
                    val = self.hashed_name(s, g)

                    if self.exists(val):
                        self.delete(val)

                    h = self._save(val, g)
                    val = self.clean_name(h)
                    # If the file hash stayed the same, this file didn't change
                    if tmp == val:
                        flag = False
                    res = True

                if not res:
                    # or handle the case in which neither processing nor
                    # a change to the original file happened
                    if not obj:
                        res = True
                        h = self._save(val, t1)
                        val = self.clean_name(h)

                # and then set the cache accordingly
                hashed_files[n] = val

                yield s, val, res, flag

    def clean_name(self, name):
        return name.replace('\\', '/')

    def hash_key(self, name):
        return name

    def _stored_name(self, name, hashed_files):
        # Normalize the path to avoid multiple names for the same file like
        # ../foo/bar.css and ../foo/../foo/bar.css which normalize to the same
        # path.
        name = posixpath.normpath(name)
        s = self.clean_name(name)
        t1 = self.hash_key(s)
        val = hashed_files.get(t1)
        if val is None:
            val = self.clean_name(self.hashed_name(name))
        return val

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
            with self.open(self.manifest_name) as f:
                return f.read().decode()
        except FileNotFoundError:
            return None

    def load_manifest(self):
        data = self.read_manifest()
        if data is None:
            return {}
        else:
            try:
                obj = json.loads(data)
            except json.JSONDecodeError:
                pass
            else:
                val = obj.get('version')
                if val == '1.0':
                    return obj.get('paths', {})
            raise ValueError("Couldn't load manifest '%s' (version %s)" %
                             (self.manifest_name, self.manifest_version))

    def post_process(self, *args, **kwargs):
        self.hashed_files = {}
        yield from super().post_process(*args, **kwargs)
        if not kwargs.get('dry_run'):
            self.save_manifest()

    def save_manifest(self):
        d = {'paths': self.hashed_files, 'version': self.manifest_version}
        if self.exists(self.manifest_name):
            self.delete(self.manifest_name)
        data = json.dumps(d).encode()
        self._save(self.manifest_name, ContentFile(data))

    def stored_name(self, name):
        t1 = urlsplit(unquote(name))
        s = t1.path.strip()
        n = self.hash_key(s)
        val = self.hashed_files.get(n)
        if val is None:
            if self.manifest_strict:
                raise ValueError("Missing staticfiles manifest entry for '%s'" % s)
            else:
                val = self.clean_name(self.hashed_name(name))
        lst = list(t1)
        lst[2] = val
        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        if '?#' in name:
            if not lst[3]:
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
