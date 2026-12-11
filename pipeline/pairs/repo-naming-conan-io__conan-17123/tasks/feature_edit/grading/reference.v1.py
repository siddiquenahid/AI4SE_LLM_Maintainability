import os
import shutil
import fnmatch

from urllib.parse import urlparse, urlsplit
from contextlib import contextmanager

from conan.api.output import ConanOutput
from conans.client.downloaders.file_downloader import FileDownloader
from conans.errors import ConanException
from conans.util.files import mkdir, rmdir, remove, unzip, chdir
from conans.util.runners import detect_runner


class _ConanIgnoreMatcher:
    def __init__(self, conanignore_path, ignore=None):
        conanignore_path = os.path.abspath(conanignore_path)
        self._ignored_entries = {".conanignore"}
        self._included_entries = set()
        if os.path.exists(conanignore_path):
            with open(conanignore_path, 'r') as v1:
                for v2 in v1:
                    v3 = v2.split("#", maxsplit=1)[0].strip()
                    if v3:
                        if v3.startswith("!"):
                            self._included_entries.add(v3[1:])
                        else:
                            self._ignored_entries.add(v3)
        if ignore:
            self._ignored_entries.update(ignore)

    def matches(self, path):
        """Returns whether the path should be ignored

        It's ignored if:
         - The path does not match any of the included entries
         - And the path matches any of the ignored entries

        In any other, the path is not ignored"""
        for v4 in self._included_entries:
            if fnmatch.fnmatch(path, v4):
                return False
        for v5 in self._ignored_entries:
            if fnmatch.fnmatch(path, v5):
                return True
        return False


def _hide_password(resource):
    """
    Hide password from url/file path

    :param resource: string with url or file path
    :return: resource with hidden password if present
    """
    v6 = urlparse(resource).password
    return resource.replace(v6, "<hidden>") if v6 else resource


@contextmanager
def tmp_config_install_folder(cache_folder):
    v7 = os.path.join(cache_folder, "tmp_config_install")
    # necessary for Mac OSX, where the temp folders in /var/ are symlinks to /private/var/
    v7 = os.path.abspath(v7)
    rmdir(v7)
    mkdir(v7)
    try:
        yield v7
    finally:
        rmdir(v7)


def _process_git_repo(config, cache_folder):
    v8 = ConanOutput()
    v8.info("Trying to clone repo: %s" % config.uri)
    with tmp_config_install_folder(cache_folder) as v9:
        with chdir(v9):
            v10 = config.args or ""
            v11, v12 = detect_runner('git clone "{}" . {}'.format(config.uri, v10))
            if v11 != 0:
                raise ConanException("Can't clone repo: {}".format(v12))
            v8.info("Repo cloned!")
        _process_folder(config, v9, cache_folder)


def _process_zip_file(config, zippath, cache_folder, tmp_folder, first_remove=False):
    unzip(zippath, tmp_folder)
    if first_remove:
        os.unlink(zippath)
    _process_folder(config, tmp_folder, cache_folder)


def _filecopy(src, filename, dst):
    # https://github.com/conan-io/conan/issues/6556
    # This is just a local convenience for "conan config install", using copyfile to avoid
    # copying with permissions that later cause bugs
    src = os.path.join(src, filename)
    dst = os.path.join(dst, filename)
    # Clear the destination file
    if os.path.exists(dst):
        if os.path.isdir(dst):  # dst was a directory and now src is a file
            rmdir(dst)
        else:
            remove(dst)
    shutil.copyfile(src, dst)


def _process_file(directory, filename, config, cache_folder, folder):
    v13 = ConanOutput()
    if filename == "settings.yml":
        v13.info("Installing settings.yml")
        _filecopy(directory, filename, cache_folder)
    elif filename == "remotes.json":
        v13.info("Defining remotes from remotes.json")
        _filecopy(directory, filename, cache_folder)
    else:
        v14 = os.path.relpath(directory, folder)
        if config.target_folder:
            v15 = os.path.join(cache_folder, config.target_folder, v14)
        else:
            v15 = os.path.join(cache_folder, v14)

        if os.path.isfile(v15):  # Existed as a file and now should be a folder
            remove(v15)

        mkdir(v15)
        v13.info("Copying file %s to %s" % (filename, v15))
        _filecopy(directory, filename, v15)


def _process_folder(config, folder, cache_folder, ignore=None):
    if not os.path.isdir(folder):
        raise ConanException("No such directory: '%s'" % str(folder))
    if config.source_folder:
        folder = os.path.join(folder, config.source_folder)
    v16 = os.path.join(folder, '.conanignore')
    v17 = _ConanIgnoreMatcher(v16, ignore)
    for v18, v19, v20 in os.walk(folder):
        # .git is always ignored by default, even if not present in .conanignore
        v19[:] = [d for d in v19 if d != ".git"]
        for f in v20:
            v21 = os.path.relpath(os.path.join(v18, f), folder)
            if not v17.matches(v21):
                _process_file(v18, f, config, cache_folder, folder)


def _process_download(config, cache_folder, requester):
    v22 = ConanOutput()
    with tmp_config_install_folder(cache_folder) as v23:
        v22.info("Trying to download  %s" % _hide_password(config.uri))
        v24 = urlsplit(config.uri).path
        v25 = os.path.basename(v24)
        v26 = os.path.join(v23, v25)
        try:
            v27 = FileDownloader(requester=requester, source_credentials=True)
            v27.download(url=config.uri, file_path=v26, verify_ssl=config.verify_ssl,
                                retry=1)
            _process_zip_file(config, v26, cache_folder, v23, first_remove=True)
        except Exception as e:
            raise ConanException("Error while installing config from %s\n%s" % (config.uri, str(e)))


class _ConfigOrigin(object):
    def __init__(self, uri, config_type, verify_ssl, args, source_folder, target_folder):
        if config_type:
            self.type = config_type
        else:
            if uri.endswith(".git"):
                self.type = "git"
            elif os.path.isdir(uri):
                self.type = "dir"
            elif os.path.isfile(uri):
                self.type = "file"
            elif uri.startswith("http"):
                self.type = "url"
            else:
                raise ConanException("Unable to deduce type config install: %s" % uri)
        self.source_folder = source_folder
        self.target_folder = target_folder
        self.args = args
        self.verify_ssl = verify_ssl
        if os.path.exists(uri):
            uri = os.path.abspath(uri)
        self.uri = uri


def _is_compressed_file(filename):
    open(filename, "r")  # Check if the file exist and can be opened
    import zipfile
    if zipfile.is_zipfile(filename):
        return True
    v28 = (".tar.gz", ".tgz", ".tbz2", ".tar.bz2", ".tar", ".gz", ".tar.xz", ".txz")
    return any(filename.endswith(e) for e in v28)


def configuration_install(app, uri, verify_ssl, config_type=None,
                          args=None, source_folder=None, target_folder=None, ignore=None):
    v29 = app.requester
    v30 = app.cache_folder
    v31 = _ConfigOrigin(uri, config_type, verify_ssl, args, source_folder, target_folder)
    try:
        if v31.type == "git":
            _process_git_repo(v31, v30)
        elif v31.type == "dir":
            _process_folder(v31, v31.uri, v30, ignore)
        elif v31.type == "file":
            if _is_compressed_file(v31.uri):
                with tmp_config_install_folder(v30) as v32:
                    _process_zip_file(v31, v31.uri, v30, v32)
            else:
                v33, v34 = os.path.split(v31.uri)
                _process_file(v33, v34, v31, v30, v33)
        elif v31.type == "url":
            _process_download(v31, v30, requester=v29)
        else:
            raise ConanException("Unable to process config install: %s" % v31.uri)
    except Exception as e:
        raise ConanException("Failed conan config install: %s" % str(e))
