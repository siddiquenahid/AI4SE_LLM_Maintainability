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
        if os.path.exists(conanignore_path):
            with open(conanignore_path, 'r') as v1:
                for v2 in v1:
                    v3 = v2.split("#", maxsplit=1)[0].strip()
                    if v3:
                        self._ignored_entries.add(v3)
        if ignore:
            self._ignored_entries.update(ignore)

    def matches(self, path):
        for v4 in self._ignored_entries:
            if fnmatch.fnmatch(path, v4):
                return True
        return False


def _hide_password(resource):
    """
    Hide password from url/file path

    :param resource: string with url or file path
    :return: resource with hidden password if present
    """
    v5 = urlparse(resource).password
    return resource.replace(v5, "<hidden>") if v5 else resource


@contextmanager
def tmp_config_install_folder(cache_folder):
    v6 = os.path.join(cache_folder, "tmp_config_install")
    # necessary for Mac OSX, where the temp folders in /var/ are symlinks to /private/var/
    v6 = os.path.abspath(v6)
    rmdir(v6)
    mkdir(v6)
    try:
        yield v6
    finally:
        rmdir(v6)


def _process_git_repo(config, cache_folder):
    v7 = ConanOutput()
    v7.info("Trying to clone repo: %s" % config.uri)
    with tmp_config_install_folder(cache_folder) as v8:
        with chdir(v8):
            v9 = config.args or ""
            v10, v11 = detect_runner('git clone "{}" . {}'.format(config.uri, v9))
            if v10 != 0:
                raise ConanException("Can't clone repo: {}".format(v11))
            v7.info("Repo cloned!")
        _process_folder(config, v8, cache_folder)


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
    v12 = ConanOutput()
    if filename == "settings.yml":
        v12.info("Installing settings.yml")
        _filecopy(directory, filename, cache_folder)
    elif filename == "remotes.json":
        v12.info("Defining remotes from remotes.json")
        _filecopy(directory, filename, cache_folder)
    else:
        v13 = os.path.relpath(directory, folder)
        if config.target_folder:
            v14 = os.path.join(cache_folder, config.target_folder, v13)
        else:
            v14 = os.path.join(cache_folder, v13)

        if os.path.isfile(v14):  # Existed as a file and now should be a folder
            remove(v14)

        mkdir(v14)
        v12.info("Copying file %s to %s" % (filename, v14))
        _filecopy(directory, filename, v14)


def _process_folder(config, folder, cache_folder, ignore=None):
    if not os.path.isdir(folder):
        raise ConanException("No such directory: '%s'" % str(folder))
    if config.source_folder:
        folder = os.path.join(folder, config.source_folder)
    v15 = os.path.join(folder, '.conanignore')
    v16 = _ConanIgnoreMatcher(v15, ignore)
    for v17, v18, v19 in os.walk(folder):
        # .git is always ignored by default, even if not present in .conanignore
        v18[:] = [d for d in v18 if d != ".git"]
        for f in v19:
            v20 = os.path.relpath(os.path.join(v17, f), folder)
            if not v16.matches(v20):
                _process_file(v17, f, config, cache_folder, folder)


def _process_download(config, cache_folder, requester):
    v21 = ConanOutput()
    with tmp_config_install_folder(cache_folder) as v22:
        v21.info("Trying to download  %s" % _hide_password(config.uri))
        v23 = urlsplit(config.uri).path
        v24 = os.path.basename(v23)
        v25 = os.path.join(v22, v24)
        try:
            v26 = FileDownloader(requester=requester, source_credentials=True)
            v26.download(url=config.uri, file_path=v25, verify_ssl=config.verify_ssl,
                                retry=1)
            _process_zip_file(config, v25, cache_folder, v22, first_remove=True)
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
    v27 = (".tar.gz", ".tgz", ".tbz2", ".tar.bz2", ".tar", ".gz", ".tar.xz", ".txz")
    return any(filename.endswith(e) for e in v27)


def configuration_install(app, uri, verify_ssl, config_type=None,
                          args=None, source_folder=None, target_folder=None, ignore=None):
    v28 = app.requester
    v29 = app.cache_folder
    v30 = _ConfigOrigin(uri, config_type, verify_ssl, args, source_folder, target_folder)
    try:
        if v30.type == "git":
            _process_git_repo(v30, v29)
        elif v30.type == "dir":
            _process_folder(v30, v30.uri, v29, ignore)
        elif v30.type == "file":
            if _is_compressed_file(v30.uri):
                with tmp_config_install_folder(v29) as v31:
                    _process_zip_file(v30, v30.uri, v29, v31)
            else:
                v32, v33 = os.path.split(v30.uri)
                _process_file(v32, v33, v30, v29, v32)
        elif v30.type == "url":
            _process_download(v30, v29, requester=v28)
        else:
            raise ConanException("Unable to process config install: %s" % v30.uri)
    except Exception as e:
        raise ConanException("Failed conan config install: %s" % str(e))

)
