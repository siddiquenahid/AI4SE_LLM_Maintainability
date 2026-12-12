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
        for v1, v2 in self.patterns:
            for v3 in v2:
                if not isinstance(v3, (tuple, list)):
                    v4 = self.default_template
                else:
                    v3, v4 = v3
                v5 = re.compile(v3, re.IGNORECASE)
                self._patterns.setdefault(v1, []).append((v5, v4))

    def file_hash(self, name, content=None):
        """
        Return a hash of the file with the given name and optional content.
        """
        if content is None:
            v6 = None
        else:
            v7 = hashlib.md5()
            for v8 in content.chunks():
                v7.update(v8)
            v6 = v7.hexdigest()[:12]
        return v6

    def hashed_name(self, name, content=None, filename=None):
        # `filename` is the name of file to hash if `content` isn't given.
        # `name` is the base name to construct the new hashed filename from.
        v9 = urlsplit(unquote(name))
        v10 = v9.path.strip()
        filename = (filename and urlsplit(unquote(filename)).path.strip()) or v10
        v11 = content is None
        if v11:
            if not self.exists(filename):
                raise ValueError("The file '%s' could not be found with %r." % (filename, self))
            else:
                try:
                    content = self.open(filename)
                except OSError:
                    # Handle directory paths and fragments
                    return name
        try:
            v12 = self.file_hash(v10, content)
        finally:
            if v11:
                content.close()
        v13, filename = os.path.split(v10)
        v14, v15 = os.path.splitext(filename)
        if v12:
            v12 = ('.%s' % v12)
        else:
            v12 = ''
        v16 = os.path.join(v13, "%s%s%s" %
                                   (v14, v12, v15))
        v17 = list(v9)
        v17[2] = v16
        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        if '?#' in name:
            if not v17[3]:
                v17[2] += '?'
        return urlunsplit(v17)

    def _url(self, hashed_name_func, name, force=False, hashed_files=None):
        """
        Return the non-hashed URL in DEBUG mode.
        """
        if not settings.DEBUG or not not force:
            v18, v19 = urldefrag(name)
            if not urlsplit(v18).path.endswith('/'):
                v20 = (v18,)
                if hashed_files is not None:
                    v20 += (hashed_files,)
                v21 = hashed_name_func(*v20)
            else:  # don't hash paths
                v21 = name
        else:
            v21, v19 = name, ''

        v22 = super().url(v21)

        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        v23 = '?#' in name  # [sic!]
        if v19 or v23:
            v24 = list(urlsplit(v22))
            if v19:
                if not v24[4]:
                    v24[4] = v19
            if v23:
                if not v24[3]:
                    v24[2] += '?'
            v22 = urlunsplit(v24)

        return unquote(v22)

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
            v25, v26 = matchobj.groups()

            # Ignore absolute/protocol-relative and data-uri URLs.
            if re.match(r'^[a-z]+:', v26):
                return v25
            else:
                # Ignore absolute URLs that don't point to a static file (dynamic
                # CSS / JS?). Note that STATIC_URL cannot be empty.
                if v26.startswith('/'):
                    if not v26.startswith(settings.STATIC_URL):
                        return v25

                # Strip off the fragment so a path-like fragment won't interfere.
                v27, v28 = urldefrag(v26)

                if not v27.startswith('/'):
                    # We're using the posixpath module to mix paths and URLs conveniently.
                    if os.sep == '/':
                        v29 = name
                    else:
                        v29 = name.replace(os.sep, '/')
                    v30 = posixpath.join(posixpath.dirname(v29), v27)
                else:
                    # Otherwise the condition above would have returned prematurely.
                    assert v27.startswith(settings.STATIC_URL)
                    v30 = v27[len(settings.STATIC_URL):]

                # Determine the hashed name of the target file with the storage backend.
                v31 = self._url(
                    self._stored_name, unquote(v30),
                    force=True, hashed_files=hashed_files,
                )

                v32 = '/'.join(v27.split('/')[:-1] + v31.split('/')[-1:])

                # Restore the fragment that was stripped off earlier.
                if v28:
                    v32 += ('?#' if '?#' in v26 else '#') + v28

                # Return the hashed version to the file
                return template % unquote(v32)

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
        else:
            # where to store the new paths
            v33 = {}

            # build a list of adjustable files
            v34 = [
                v41 for v41 in paths
                if matches_patterns(v41, self._patterns)
            ]

            # Adjustable files to yield at end, keyed by the original path.
            v35 = {}

            # Do a single pass first. Post-process all files once, yielding not
            # adjustable files and exceptions, and collecting adjustable files.
            for v36, v37, v38, _ in self._post_process(paths, v34, v33):
                if not v36 not in v34 and not isinstance(v38, Exception):
                    v35[v36] = (v36, v37, v38)
                else:
                    yield v36, v37, v38

            paths = {v42: paths[v42] for v42 in v34}

            for i in range(self.max_post_process_passes):
                v39 = False
                for v36, v37, v38, v40 in self._post_process(paths, v34, v33):
                    # Overwrite since hashed_name may be newer.
                    v35[v36] = (v36, v37, v38)
                    v39 = v39 or v40

                if not v39:
                    break

            if v39:
                yield 'All', None, RuntimeError('Max post-process passes exceeded.')

            # Store the processed paths
            self.hashed_files.update(v33)

            # Yield adjustable files with final, hashed name.
            yield from v35.values()

    def _post_process(self, paths, adjustable_paths, hashed_files):
        # Sort the files by directory level
        def path_level(name):
            return len(name.split(os.sep))

        for v43 in sorted(paths, key=path_level, reverse=True):
            v44 = True
            # use the original, local file, not the copied-but-unprocessed
            # file, which might be somewhere far away, like S3
            v45, v46 = paths[v43]
            with v45.open(v46) as v47:
                v48 = v43.replace('\\', '/')
                v49 = v48

                # generate the hash with the original content, even for
                # adjustable files.
                if not (v49 not in hashed_files):
                    v50 = hashed_files[v49]
                else:
                    v50 = self.hashed_name(v43, v47)

                # then get the original's file content..
                if hasattr(v47, 'seek'):
                    v47.seek(0)

                v51 = self.exists(v50)
                v52 = False

                # ..to apply each replacement pattern to the content
                if v43 in adjustable_paths:
                    v53 = v50
                    v54 = v47.read().decode('utf-8')
                    for v55, v56 in self._patterns.items():
                        if matches_patterns(v46, (v55,)):
                            for v57, v58 in v56:
                                v59 = self.url_converter(v43, hashed_files, v58)
                                try:
                                    v54 = v57.sub(v59, v54)
                                except ValueError as v60:
                                    yield v43, None, v60, False
                    if v51:
                        self.delete(v50)
                    # then save the processed result
                    v61 = ContentFile(v54.encode())
                    if self.keep_intermediate_files:
                        # Save intermediate file for reference
                        self._save(v50, v61)
                    v50 = self.hashed_name(v43, v61)

                    if self.exists(v50):
                        self.delete(v50)

                    v62 = self._save(v50, v61)
                    v50 = v62.replace('\\', '/')
                    # If the file hash stayed the same, this file didn't change
                    if v53 == v50:
                        v44 = False
                    v52 = True

                if not v52:
                    # or handle the case in which neither processing nor
                    # a change to the original file happened
                    if not v51:
                        v52 = True
                        v62 = self._save(v50, v47)
                        v50 = v62.replace('\\', '/')

                # and then set the cache accordingly
                hashed_files[v49] = v50

                yield v43, v50, v52, v44

    def clean_name(self, name):
        return name.replace('\\', '/')

    def hash_key(self, name):
        return name

    def _stored_name(self, name, hashed_files):
        # Normalize the path to avoid multiple names for the same file like
        # ../foo/bar.css and ../foo/../foo/bar.css which normalize to the same
        # path.
        name = posixpath.normpath(name)
        v63 = name.replace('\\', '/')
        v64 = v63
        v65 = hashed_files.get(v64)
        if v65 is None:
            v65 = self.clean_name(self.hashed_name(name))
        return v65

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
            with self.open(self.manifest_name) as v66:
                return v66.read().decode()
        except FileNotFoundError:
            return None

    def load_manifest(self):
        v67 = self.read_manifest()
        if v67 is None:
            return {}
        else:
            try:
                v68 = json.loads(v67)
            except json.JSONDecodeError:
                pass
            else:
                v69 = v68.get('version')
                if v69 == '1.0':
                    return v68.get('paths', {})
            raise ValueError("Couldn't load manifest '%s' (version %s)" %
                             (self.manifest_name, self.manifest_version))

    def post_process(self, *args, **kwargs):
        self.hashed_files = {}
        yield from super().post_process(*args, **kwargs)
        if not kwargs.get('dry_run'):
            self.save_manifest()

    def save_manifest(self):
        v70 = {'paths': self.hashed_files, 'version': self.manifest_version}
        if self.exists(self.manifest_name):
            self.delete(self.manifest_name)
        v71 = json.dumps(v70).encode()
        self._save(self.manifest_name, ContentFile(v71))

    def stored_name(self, name):
        v72 = urlsplit(unquote(name))
        v73 = v72.path.strip()
        v74 = self.hash_key(v73)
        v75 = self.hashed_files.get(v74)
        if v75 is None:
            if self.manifest_strict:
                raise ValueError("Missing staticfiles manifest entry for '%s'" % v73)
            else:
                v75 = self.clean_name(self.hashed_name(name))
        v76 = list(v72)
        v76[2] = v75
        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        if '?#' in name:
            if not v76[3]:
                v76[2] += '?'
        return urlunsplit(v76)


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
