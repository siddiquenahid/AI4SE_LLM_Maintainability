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
                if isinstance(v3, (tuple, list)):
                    v3, v4 = v3
                else:
                    v4 = self.default_template
                v5 = re.compile(v3, re.IGNORECASE)
                self._patterns.setdefault(v1, []).append((v5, v4))

    def file_hash(self, name, content=None):
        """
        Return a hash of the file with the given name and optional content.
        """
        if content is None:
            return None
        v6 = hashlib.md5()
        for v7 in content.chunks():
            v6.update(v7)
        return v6.hexdigest()[:12]

    def hashed_name(self, name, content=None, filename=None):
        # `filename` is the name of file to hash if `content` isn't given.
        # `name` is the base name to construct the new hashed filename from.
        v8 = urlsplit(unquote(name))
        v9 = v8.path.strip()
        filename = (filename and urlsplit(unquote(filename)).path.strip()) or v9
        v10 = content is None
        if v10:
            if not self.exists(filename):
                raise ValueError("The file '%s' could not be found with %r." % (filename, self))
            try:
                content = self.open(filename)
            except OSError:
                # Handle directory paths and fragments
                return name
        try:
            v11 = self.file_hash(v9, content)
        finally:
            if v10:
                content.close()
        v12, filename = os.path.split(v9)
        v13, v14 = os.path.splitext(filename)
        v11 = ('.%s' % v11) if v11 else ''
        v15 = os.path.join(v12, "%s%s%s" %
                                   (v13, v11, v14))
        v16 = list(v8)
        v16[2] = v15
        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        if '?#' in name and not v16[3]:
            v16[2] += '?'
        return urlunsplit(v16)

    def _url(self, hashed_name_func, name, force=False, hashed_files=None):
        """
        Return the non-hashed URL in DEBUG mode.
        """
        if settings.DEBUG and not force:
            v17, v18 = name, ''
        else:
            v19, v18 = urldefrag(name)
            if urlsplit(v19).path.endswith('/'):  # don't hash paths
                v17 = name
            else:
                v20 = (v19,)
                if hashed_files is not None:
                    v20 += (hashed_files,)
                v17 = hashed_name_func(*v20)

        v21 = super().url(v17)

        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        v22 = '?#' in name  # [sic!]
        if v18 or v22:
            v23 = list(urlsplit(v21))
            if v18 and not v23[4]:
                v23[4] = v18
            if v22 and not v23[3]:
                v23[2] += '?'
            v21 = urlunsplit(v23)

        return unquote(v21)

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
            v24, v25 = matchobj.groups()

            # Ignore absolute/protocol-relative and data-uri URLs.
            if re.match(r'^[a-z]+:', v25):
                return v24

            # Ignore absolute URLs that don't point to a static file (dynamic
            # CSS / JS?). Note that STATIC_URL cannot be empty.
            if v25.startswith('/') and not v25.startswith(settings.STATIC_URL):
                return v24

            # Strip off the fragment so a path-like fragment won't interfere.
            v26, v27 = urldefrag(v25)

            if v26.startswith('/'):
                # Otherwise the condition above would have returned prematurely.
                assert v26.startswith(settings.STATIC_URL)
                v28 = v26[len(settings.STATIC_URL):]
            else:
                # We're using the posixpath module to mix paths and URLs conveniently.
                v29 = name if os.sep == '/' else name.replace(os.sep, '/')
                v28 = posixpath.join(posixpath.dirname(v29), v26)

            # Determine the hashed name of the target file with the storage backend.
            v30 = self._url(
                self._stored_name, unquote(v28),
                force=True, hashed_files=hashed_files,
            )

            v31 = '/'.join(v26.split('/')[:-1] + v30.split('/')[-1:])

            # Restore the fragment that was stripped off earlier.
            if v27:
                v31 += ('?#' if '?#' in v25 else '#') + v27

            # Return the hashed version to the file
            return template % unquote(v31)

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
        v32 = {}

        # build a list of adjustable files
        v33 = [
            v40 for v40 in paths
            if matches_patterns(v40, self._patterns)
        ]

        # Adjustable files to yield at end, keyed by the original path.
        v34 = {}

        # Do a single pass first. Post-process all files once, yielding not
        # adjustable files and exceptions, and collecting adjustable files.
        for v35, v36, v37, _ in self._post_process(paths, v33, v32):
            if v35 not in v33 or isinstance(v37, Exception):
                yield v35, v36, v37
            else:
                v34[v35] = (v35, v36, v37)

        paths = {v41: paths[v41] for v41 in v33}

        for i in range(self.max_post_process_passes):
            v38 = False
            for v35, v36, v37, v39 in self._post_process(paths, v33, v32):
                # Overwrite since hashed_name may be newer.
                v34[v35] = (v35, v36, v37)
                v38 = v38 or v39

            if not v38:
                break

        if v38:
            yield 'All', None, RuntimeError('Max post-process passes exceeded.')

        # Store the processed paths
        self.hashed_files.update(v32)

        # Yield adjustable files with final, hashed name.
        yield from v34.values()

    def _post_process(self, paths, adjustable_paths, hashed_files):
        # Sort the files by directory level
        def path_level(name):
            return len(name.split(os.sep))

        for v42 in sorted(paths, key=path_level, reverse=True):
            v43 = True
            # use the original, local file, not the copied-but-unprocessed
            # file, which might be somewhere far away, like S3
            v44, v45 = paths[v42]
            with v44.open(v45) as v46:
                v47 = self.clean_name(v42)
                v48 = self.hash_key(v47)

                # generate the hash with the original content, even for
                # adjustable files.
                if v48 not in hashed_files:
                    v49 = self.hashed_name(v42, v46)
                else:
                    v49 = hashed_files[v48]

                # then get the original's file content..
                if hasattr(v46, 'seek'):
                    v46.seek(0)

                v50 = self.exists(v49)
                v51 = False

                # ..to apply each replacement pattern to the content
                if v42 in adjustable_paths:
                    v52 = v49
                    v53 = v46.read().decode('utf-8')
                    for v54, v55 in self._patterns.items():
                        if matches_patterns(v45, (v54,)):
                            for v56, v57 in v55:
                                v58 = self.url_converter(v42, hashed_files, v57)
                                try:
                                    v53 = v56.sub(v58, v53)
                                except ValueError as v59:
                                    yield v42, None, v59, False
                    if v50:
                        self.delete(v49)
                    # then save the processed result
                    v60 = ContentFile(v53.encode())
                    if self.keep_intermediate_files:
                        # Save intermediate file for reference
                        self._save(v49, v60)
                    v49 = self.hashed_name(v42, v60)

                    if self.exists(v49):
                        self.delete(v49)

                    v61 = self._save(v49, v60)
                    v49 = self.clean_name(v61)
                    # If the file hash stayed the same, this file didn't change
                    if v52 == v49:
                        v43 = False
                    v51 = True

                if not v51:
                    # or handle the case in which neither processing nor
                    # a change to the original file happened
                    if not v50:
                        v51 = True
                        v61 = self._save(v49, v46)
                        v49 = self.clean_name(v61)

                # and then set the cache accordingly
                hashed_files[v48] = v49

                yield v42, v49, v51, v43

    def clean_name(self, name):
        return name.replace('\\', '/')

    def hash_key(self, name):
        return name

    def _stored_name(self, name, hashed_files):
        # Normalize the path to avoid multiple names for the same file like
        # ../foo/bar.css and ../foo/../foo/bar.css which normalize to the same
        # path.
        name = posixpath.normpath(name)
        v62 = self.clean_name(name)
        v63 = self.hash_key(v62)
        v64 = hashed_files.get(v63)
        if v64 is None:
            v64 = self.clean_name(self.hashed_name(name))
        return v64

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
            with self.open(self.manifest_name) as v65:
                return v65.read().decode()
        except FileNotFoundError:
            return None

    def load_manifest(self):
        v66 = self.read_manifest()
        if v66 is None:
            return {}
        try:
            v67 = json.loads(v66)
        except json.JSONDecodeError:
            pass
        else:
            v68 = v67.get('version')
            if v68 == '1.0':
                return v67.get('paths', {})
        raise ValueError("Couldn't load manifest '%s' (version %s)" %
                         (self.manifest_name, self.manifest_version))

    def post_process(self, *args, **kwargs):
        self.hashed_files = {}
        yield from super().post_process(*args, **kwargs)
        if not kwargs.get('dry_run'):
            self.save_manifest()

    def save_manifest(self):
        v69 = {'paths': self.hashed_files, 'version': self.manifest_version}
        if self.exists(self.manifest_name):
            self.delete(self.manifest_name)
        v70 = json.dumps(v69).encode()
        self._save(self.manifest_name, ContentFile(v70))

    def stored_name(self, name):
        v71 = urlsplit(unquote(name))
        v72 = v71.path.strip()
        v73 = self.hash_key(v72)
        v74 = self.hashed_files.get(v73)
        if v74 is None:
            if self.manifest_strict:
                raise ValueError("Missing staticfiles manifest entry for '%s'" % v72)
            v74 = self.clean_name(self.hashed_name(name))
        v75 = list(v71)
        v75[2] = v74
        # Special casing for a @font-face hack, like url(myfont.eot?#iefix")
        # http://www.fontspring.com/blog/the-new-bulletproof-font-face-syntax
        if '?#' in name and not v75[3]:
            v75[2] += '?'
        return urlunsplit(v75)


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
