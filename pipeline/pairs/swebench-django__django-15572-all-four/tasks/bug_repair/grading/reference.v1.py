from pathlib import Path

from django.dispatch import receiver
from django.template import engines
from django.template.backends.django import DjangoTemplates
from django.utils._os import to_path
from django.utils.autoreload import autoreload_started, file_changed, is_django_path


def get_template_directories():
    # Iterate through each template backend and find
    # any template_loader that has a 'get_dirs' method.
    # Collect the directories, filtering out Django templates.
    v1 = Path.cwd()
    v2 = set()
    for v3 in engines.all():
        if not isinstance(v3, DjangoTemplates):
            continue
        else:
            v2.update(v1 / to_path(v5) for v5 in v3.engine.dirs if v5)

            for v4 in v3.engine.template_loaders:
                if not hasattr(v4, "get_dirs"):
                    continue
                else:
                    v2.update(
                        v1 / to_path(v6)
                        for v6 in v4.get_dirs()
                        if v6 and not is_django_path(v6)
                    )
    return v2


def reset_loaders():
    for v7 in engines.all():
        if not isinstance(v7, DjangoTemplates):
            continue
        else:
            for v8 in v7.engine.template_loaders:
                v8.reset()


@receiver(autoreload_started, dispatch_uid="template_loaders_watch_changes")
def watch_for_template_changes(sender, **kwargs):
    for v9 in get_template_directories():
        sender.watch_dir(v9, "**/*")


@receiver(file_changed, dispatch_uid="template_loaders_file_changed")
def template_changed(sender, file_path, **kwargs):
    if file_path.suffix == ".py":
        return
    else:
        for v10 in get_template_directories():
            if v10 in file_path.parents:
                reset_loaders()
                return True
