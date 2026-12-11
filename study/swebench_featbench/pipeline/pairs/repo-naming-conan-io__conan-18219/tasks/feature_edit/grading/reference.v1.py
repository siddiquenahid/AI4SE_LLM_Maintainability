import json

from conan.api.conan_api import ConanAPI
from conan.api.model import ListPattern, MultiPackagesList
from conan.api.output import cli_out_write, ConanOutput
from conan.cli import make_abs_path
from conan.cli.command import conan_command, conan_subcommand, OnceArgument
from conan.cli.commands.list import print_list_text, print_list_json
from conan.errors import ConanException
from conan.api.model import PkgReference
from conan.api.model import RecipeReference


def json_export(data):
    cli_out_write(json.dumps({"cache_path": data}))


@conan_command(group="Consumer")
def cache(conan_api: ConanAPI, parser, *args):
    """
    Perform file operations in the local cache (of recipes and/or packages).
    """
    pass


@conan_subcommand(formatters={"text": cli_out_write, "json": json_export})
def cache_path(conan_api: ConanAPI, parser, subparser, *args):
    """
    Show the path to the Conan cache for a given reference.
    """
    subparser.add_argument("reference", help="Recipe reference or Package reference")
    subparser.add_argument("--folder", choices=['export_source', 'source', 'build', 'metadata'],
                           help="Path to show. The 'build' requires a package reference. "
                                "If the argument is not passed, it shows 'exports' path for recipe references "
                                "and 'package' folder for package references.")

    args = parser.parse_args(*args)
    try:
        v1 = PkgReference.loads(args.reference)
    except ConanException:
        v1 = None

    if not v1:  # Not a package reference
        v2 = RecipeReference.loads(args.reference)
        if args.folder is None:
            v3 = conan_api.cache.export_path(v2)
        elif args.folder == "export_source":
            v3 = conan_api.cache.export_source_path(v2)
        elif args.folder == "source":
            v3 = conan_api.cache.source_path(v2)
        elif args.folder == "metadata":
            v3 = conan_api.cache.recipe_metadata_path(v2)
        else:
            raise ConanException(f"'--folder {args.folder}' requires a valid package reference")
    else:
        if args.folder is None:
            v3 = conan_api.cache.package_path(v1)
        elif args.folder == "build":
            v3 = conan_api.cache.build_path(v1)
        elif args.folder == "metadata":
            v3 = conan_api.cache.package_metadata_path(v1)
        else:
            raise ConanException(f"'--folder {args.folder}' requires a recipe reference")
    return v3


@conan_subcommand()
def cache_clean(conan_api: ConanAPI, parser, subparser, *args):
    """
    Remove non-critical folders from the cache, like source, build and/or download
    (.tgz store) ones.
    """
    subparser.add_argument("pattern", nargs="?", help="Selection pattern for references to clean")
    subparser.add_argument("-l", "--list", action=OnceArgument,
                            help="Package list of packages to clean")
    subparser.add_argument("-s", "--source", action='store_true', default=False,
                           help="Clean source folders")
    subparser.add_argument("-b", "--build", action='store_true', default=False,
                           help="Clean build folders")
    subparser.add_argument("-d", "--download", action='store_true', default=False,
                           help="Clean download and metadata folders")
    subparser.add_argument("-t", "--temp", action='store_true', default=False,
                           help="Clean temporary folders")
    subparser.add_argument("-bs", "--backup-sources", action='store_true', default=False,
                           help="Clean backup sources")
    subparser.add_argument('-p', '--package-query', action=OnceArgument,
                           help="Remove only the packages matching a specific query, e.g., "
                                "os=Windows AND (arch=x86 OR compiler=gcc)")
    args = parser.parse_args(*args)

    # If pattern is None, it will be replaced by "*"
    if args.pattern and args.list:
        raise ConanException("Cannot specify both pattern and list")

    if args.list:
        v4 = make_abs_path(args.list)
        v5 = MultiPackagesList.load(v4)
        v6 = v5["Local Cache"]
    else:
        v7 = ListPattern(args.pattern or "*", rrev="*", package_id="*", prev="*")
        v6 = conan_api.list.select(v7, package_query=args.package_query)
    if args.build or args.source or args.download or args.temp or args.backup_sources:
        conan_api.cache.clean(v6, source=args.source, build=args.build,
                              download=args.download, temp=args.temp,
                              backup_sources=args.backup_sources)
    else:
        conan_api.cache.clean(v6)


@conan_subcommand()
def cache_check_integrity(conan_api: ConanAPI, parser, subparser, *args):
    """
    Check the integrity of the local cache for the given references
    """
    subparser.add_argument("pattern", nargs="?",
                           help="Selection pattern for references to check integrity for")
    subparser.add_argument("-l", "--list", action=OnceArgument,
                           help="Package list of packages to check integrity for")
    subparser.add_argument('-p', '--package-query', action=OnceArgument,
                           help="Only the packages matching a specific query, e.g., "
                                "os=Windows AND (arch=x86 OR compiler=gcc)")
    args = parser.parse_args(*args)

    if args.pattern is None and args.list is None:
        raise ConanException("Missing pattern or package list file")
    if args.pattern and args.list:
        raise ConanException("Cannot specify both pattern and list")

    if args.list:
        v8 = make_abs_path(args.list)
        v9 = MultiPackagesList.load(v8)
        v10 = v9["Local Cache"]
    else:
        v11 = ListPattern(args.pattern, rrev="*", package_id="*", prev="*")
        v10 = conan_api.list.select(v11, package_query=args.package_query)
    conan_api.cache.check_integrity(v10)
    ConanOutput().success("Integrity check: ok")


@conan_subcommand(formatters={"text": print_list_text,
                              "json": print_list_json})
def cache_save(conan_api: ConanAPI, parser, subparser, *args):
    """
    Get the artifacts from a package list and archive them
    """
    subparser.add_argument('pattern', nargs="?",
                           help="A pattern in the form 'pkg/version#revision:package_id#revision', "
                                "e.g: zlib/1.2.13:* means all binaries for zlib/1.2.13. "
                                "If revision is not specified, it is assumed latest one.")
    subparser.add_argument("-l", "--list", help="Package list of packages to save")
    subparser.add_argument('--file', help="Save to this tgz file")
    args = parser.parse_args(*args)

    if args.pattern is None and args.list is None:
        raise ConanException("Missing pattern or package list file")
    if args.pattern and args.list:
        raise ConanException("Cannot define both the pattern and the package list file")

    if args.list:
        v12 = make_abs_path(args.list)
        v13 = MultiPackagesList.load(v12)
        v14 = v13["Local Cache"]
    else:
        v15 = ListPattern(args.pattern)
        v14 = conan_api.list.select(v15)
    v16 = make_abs_path(args.file or "conan_cache_save.tgz")
    conan_api.cache.save(v14, v16)
    return {"results": {"Local Cache": v14.serialize()}}


@conan_subcommand(formatters={"text": print_list_text,
                              "json": print_list_json})
def cache_restore(conan_api: ConanAPI, parser, subparser, *args):
    """
    Put  the artifacts from an archive into the cache
    """
    subparser.add_argument("file", help="Path to archive to restore")
    args = parser.parse_args(*args)
    v17 = make_abs_path(args.file)
    v18 = conan_api.cache.restore(v17)
    return {"results": {"Local Cache": v18.serialize()}}


@conan_subcommand()
def cache_backup_upload(conan_api: ConanAPI, parser, subparser, *args):
    """
    Upload all the source backups present in the cache
    """
    files = conan_api.cache.get_backup_sources()
    conan_api.upload.upload_backup_sources(files)
