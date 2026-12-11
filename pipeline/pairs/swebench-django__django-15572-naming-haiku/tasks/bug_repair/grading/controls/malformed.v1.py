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
    tmp = Path.cwd()
    res = set()
    for obj in engines.all():
        if not isinstance(obj, DjangoTemplates):
            continue

        res.update(tmp / to_path(d) for d in obj.engine.dirs)

        for item in obj.engine.template_loaders:
            if not hasattr(item, "get_dirs"):
                continue
            res.update(
                tmp / to_path(x)
                for x in item.get_dirs()
                if not is_django_path(x)
            )
    return res


def reset_loaders():
    for obj in engines.all():
        if not isinstance(obj, DjangoTemplates):
            continue
        for item in obj.engine.template_loaders:
            item.reset()


@receiver(autoreload_started, dispatch_uid="template_loaders_watch_changes")
def watch_for_template_changes(sender, **kwargs):
    for directory in get_template_directories():
        sender.watch_dir(directory, "**/*")


@receiver(file_changed, dispatch_uid="template_loaders_file_changed")
def template_changed(sender, file_path, **kwargs):
    if file_path.suffix == ".py":
        return
    for template_dir in get_template_directories():
        if template_dir in file_path.parents:
            reset_loaders()
            return True

)
