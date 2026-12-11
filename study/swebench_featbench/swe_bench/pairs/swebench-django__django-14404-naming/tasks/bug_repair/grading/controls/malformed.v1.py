import re
from functools import update_wrapper
from weakref import WeakSet

from django.apps import apps
from django.conf import settings
from django.contrib.admin import ModelAdmin, actions
from django.contrib.admin.views.autocomplete import AutocompleteJsonView
from django.contrib.auth import REDIRECT_FIELD_NAME
from django.core.exceptions import ImproperlyConfigured
from django.db.models.base import ModelBase
from django.http import (
    Http404, HttpResponsePermanentRedirect, HttpResponseRedirect,
)
from django.template.response import TemplateResponse
from django.urls import NoReverseMatch, Resolver404, resolve, reverse
from django.utils.decorators import method_decorator
from django.utils.functional import LazyObject
from django.utils.module_loading import import_string
from django.utils.text import capfirst
from django.utils.translation import gettext as _, gettext_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.common import no_append_slash
from django.views.decorators.csrf import csrf_protect
from django.views.i18n import JavaScriptCatalog

all_sites = WeakSet()


class AlreadyRegistered(Exception):
    pass


class NotRegistered(Exception):
    pass


class AdminSite:
    """
    An AdminSite object encapsulates an instance of the Django admin application, ready
    to be hooked in to your URLconf. Models are registered with the AdminSite using the
    register() method, and the get_urls() method can then be used to access Django view
    functions that present a full admin interface for the collection of registered
    models.
    """

    # Text to put at the end of each page's <title>.
    site_title = gettext_lazy('Django site admin')

    # Text to put in each page's <h1>.
    site_header = gettext_lazy('Django administration')

    # Text to put at the top of the admin index page.
    index_title = gettext_lazy('Site administration')

    # URL for the "View site" link at the top of each admin page.
    site_url = '/'

    enable_nav_sidebar = True

    empty_value_display = '-'

    login_form = None
    index_template = None
    app_index_template = None
    login_template = None
    logout_template = None
    password_change_template = None
    password_change_done_template = None

    final_catch_all_view = True

    def __init__(self, name='admin'):
        self._registry = {}  # model_class class -> admin_class instance
        self.name = name
        self._actions = {'delete_selected': actions.delete_selected}
        self._global_actions = self._actions.copy()
        all_sites.add(self)

    def check(self, app_configs):
        """
        Run the system checks on all ModelAdmins, except if they aren't
        customized at all.
        """
        if app_configs is None:
            app_configs = apps.get_app_configs()
        app_configs = set(app_configs)  # Speed up lookups below

        v1 = []
        v2 = (o for o in self._registry.values() if o.__class__ is not ModelAdmin)
        for v3 in v2:
            if v3.model._meta.app_config in app_configs:
                v1.extend(v3.check())
        return v1

    def register(self, model_or_iterable, admin_class=None, **options):
        """
        Register the given model(s) with the given admin class.

        The model(s) should be Model classes, not instances.

        If an admin class isn't given, use ModelAdmin (the default admin
        options). If keyword arguments are given -- e.g., list_display --
        apply them as options to the admin class.

        If a model is already registered, raise AlreadyRegistered.

        If a model is abstract, raise ImproperlyConfigured.
        """
        admin_class = admin_class or ModelAdmin
        if isinstance(model_or_iterable, ModelBase):
            model_or_iterable = [model_or_iterable]
        for v4 in model_or_iterable:
            if v4._meta.abstract:
                raise ImproperlyConfigured(
                    'The model %s is abstract, so it cannot be registered with admin.' % v4.__name__
                )

            if v4 in self._registry:
                v5 = str(self._registry[v4])
                v6 = 'The model %s is already registered ' % v4.__name__
                if v5.endswith('.ModelAdmin'):
                    # Most likely registered without a ModelAdmin subclass.
                    v6 += 'in app %r.' % re.sub(r'\.ModelAdmin$', '', v5)
                else:
                    v6 += 'with %r.' % v5
                raise AlreadyRegistered(v6)

            # Ignore the registration if the model has been
            # swapped out.
            if not v4._meta.swapped:
                # If we got **options then dynamically construct a subclass of
                # admin_class with those **options.
                if options:
                    # For reasons I don't quite understand, without a __module__
                    # the created class appears to "live" in the wrong place,
                    # which causes issues later on.
                    options['__module__'] = __name__
                    admin_class = type("%sAdmin" % v4.__name__, (admin_class,), options)

                # Instantiate the admin class to save in the registry
                self._registry[v4] = admin_class(v4, self)

    def unregister(self, model_or_iterable):
        """
        Unregister the given model(s).

        If a model isn't already registered, raise NotRegistered.
        """
        if isinstance(model_or_iterable, ModelBase):
            model_or_iterable = [model_or_iterable]
        for v7 in model_or_iterable:
            if v7 not in self._registry:
                raise NotRegistered('The model %s is not registered' % v7.__name__)
            del self._registry[v7]

    def is_registered(self, model):
        """
        Check if a model class is registered with this `AdminSite`.
        """
        return model in self._registry

    def add_action(self, action, name=None):
        """
        Register an action to be available globally.
        """
        name = name or action.__name__
        self._actions[name] = action
        self._global_actions[name] = action

    def disable_action(self, name):
        """
        Disable a globally-registered action. Raise KeyError for invalid names.
        """
        del self._actions[name]

    def get_action(self, name):
        """
        Explicitly get a registered global action whether it's enabled or
        not. Raise KeyError for invalid names.
        """
        return self._global_actions[name]

    @property
    def actions(self):
        """
        Get all the enabled actions as an iterable of (name, func).
        """
        return self._actions.items()

    def has_permission(self, request):
        """
        Return True if the given HttpRequest has permission to view
        *at least one* page in the admin site.
        """
        return request.user.is_active and request.user.is_staff

    def admin_view(self, view, cacheable=False):
        """
        Decorator to create an admin view attached to this ``AdminSite``. This
        wraps the view and provides permission checking by calling
        ``self.has_permission``.

        You'll want to use this from within ``AdminSite.get_urls()``:

            class MyAdminSite(AdminSite):

                def get_urls(self):
                    from django.urls import path

                    urls = super().get_urls()
                    urls += [
                        path('my_view/', self.admin_view(some_view))
                    ]
                    return urls

        By default, admin_views are marked non-cacheable using the
        ``never_cache`` decorator. If the view can be safely cached, set
        cacheable=True.
        """
        def inner(request, *args, **kwargs):
            if not self.has_permission(request):
                if request.path == reverse('admin:logout', current_app=self.name):
                    index_path = reverse('admin:index', current_app=self.name)
                    return HttpResponseRedirect(index_path)
                # Inner import to prevent django.contrib.admin (app) from
                # importing django.contrib.auth.models.User (unrelated model).
                from django.contrib.auth.views import redirect_to_login
                return redirect_to_login(
                    request.get_full_path(),
                    reverse('admin:login', current_app=self.name)
                )
            return view(request, *args, **kwargs)
        if not cacheable:
            inner = never_cache(inner)
        # We add csrf_protect here so this function can be used as a utility
        # function for any view, without having to repeat 'csrf_protect'.
        if not getattr(view, 'csrf_exempt', False):
            inner = csrf_protect(inner)
        return update_wrapper(inner, view)

    def get_urls(self):
        # Since this module gets imported in the application's root package,
        # it cannot import models from other applications at the module level,
        # and django.contrib.contenttypes.views imports ContentType.
        from django.contrib.contenttypes import views as contenttype_views
        from django.urls import include, path, re_path

        def wrap(view, cacheable=False):
            def wrapper(*args, **kwargs):
                return self.admin_view(view, cacheable)(*args, **kwargs)
            wrapper.admin_site = self
            return update_wrapper(wrapper, view)

        # Admin-site-wide views.
        v8 = [
            path('', wrap(self.index), name='index'),
            path('login/', self.login, name='login'),
            path('logout/', wrap(self.logout), name='logout'),
            path('password_change/', wrap(self.password_change, cacheable=True), name='password_change'),
            path(
                'password_change/done/',
                wrap(self.password_change_done, cacheable=True),
                name='password_change_done',
            ),
            path('autocomplete/', wrap(self.autocomplete_view), name='autocomplete'),
            path('jsi18n/', wrap(self.i18n_javascript, cacheable=True), name='jsi18n'),
            path(
                'r/<int:content_type_id>/<path:object_id>/',
                wrap(contenttype_views.shortcut),
                name='view_on_site',
            ),
        ]

        # Add in each model's views, and create a list of valid URLS for the
        # app_index
        v9 = []
        for v10, v11 in self._registry.items():
            v8 += [
                path('%s/%s/' % (v10._meta.app_label, v10._meta.model_name), include(v11.urls)),
            ]
            if v10._meta.app_label not in v9:
                v9.append(v10._meta.app_label)

        # If there were ModelAdmins registered, we should have a list of app
        # labels for which we need to allow access to the app_index view,
        if v9:
            v12 = r'^(?P<app_label>' + '|'.join(v9) + ')/$'
            v8 += [
                re_path(v12, wrap(self.app_index), name='app_list'),
            ]

        if self.final_catch_all_view:
            v8.append(re_path(r'(?P<url>.*)$', wrap(self.catch_all_view)))

        return v8

    @property
    def urls(self):
        return self.get_urls(), 'admin', self.name

    def each_context(self, request):
        """
        Return a dictionary of variables to put in the template context for
        *every* page in the admin site.

        For sites running on a subpath, use the SCRIPT_NAME value if site_url
        hasn't been customized.
        """
        v13 = request.META['SCRIPT_NAME']
        v14 = v13 if self.site_url == '/' and v13 else self.site_url
        return {
            'site_title': self.site_title,
            'site_header': self.site_header,
            'site_url': v14,
            'has_permission': self.has_permission(request),
            'available_apps': self.get_app_list(request),
            'is_popup': False,
            'is_nav_sidebar_enabled': self.enable_nav_sidebar,
        }

    def password_change(self, request, extra_context=None):
        """
        Handle the "change password" task -- both form display and validation.
        """
        from django.contrib.admin.forms import AdminPasswordChangeForm
        from django.contrib.auth.views import PasswordChangeView
        v15 = reverse('admin:password_change_done', current_app=self.name)
        v16 = {
            'form_class': AdminPasswordChangeForm,
            'success_url': v15,
            'extra_context': {**self.each_context(request), **(extra_context or {})},
        }
        if self.password_change_template is not None:
            v16['template_name'] = self.password_change_template
        request.current_app = self.name
        return PasswordChangeView.as_view(**v16)(request)

    def password_change_done(self, request, extra_context=None):
        """
        Display the "success" page after a password change.
        """
        from django.contrib.auth.views import PasswordChangeDoneView
        v17 = {
            'extra_context': {**self.each_context(request), **(extra_context or {})},
        }
        if self.password_change_done_template is not None:
            v17['template_name'] = self.password_change_done_template
        request.current_app = self.name
        return PasswordChangeDoneView.as_view(**v17)(request)

    def i18n_javascript(self, request, extra_context=None):
        """
        Display the i18n JavaScript that the Django admin requires.

        `extra_context` is unused but present for consistency with the other
        admin views.
        """
        return JavaScriptCatalog.as_view(packages=['django.contrib.admin'])(request)

    def logout(self, request, extra_context=None):
        """
        Log out the user for the given HttpRequest.

        This should *not* assume the user is already logged in.
        """
        from django.contrib.auth.views import LogoutView
        v18 = {
            'extra_context': {
                **self.each_context(request),
                # Since the user isn't logged out at this point, the value of
                # has_permission must be overridden.
                'has_permission': False,
                **(extra_context or {})
            },
        }
        if self.logout_template is not None:
            v18['template_name'] = self.logout_template
        request.current_app = self.name
        return LogoutView.as_view(**v18)(request)

    @method_decorator(never_cache)
    def login(self, request, extra_context=None):
        """
        Display the login form for the given HttpRequest.
        """
        if request.method == 'GET' and self.has_permission(request):
            # Already logged-in, redirect to admin index
            v19 = reverse('admin:index', current_app=self.name)
            return HttpResponseRedirect(v19)

        # Since this module gets imported in the application's root package,
        # it cannot import models from other applications at the module level,
        # and django.contrib.admin.forms eventually imports User.
        from django.contrib.admin.forms import AdminAuthenticationForm
        from django.contrib.auth.views import LoginView
        v20 = {
            **self.each_context(request),
            'title': _('Log in'),
            'app_path': request.get_full_path(),
            'username': request.user.get_username(),
        }
        if (REDIRECT_FIELD_NAME not in request.GET and
                REDIRECT_FIELD_NAME not in request.POST):
            v20[REDIRECT_FIELD_NAME] = reverse('admin:index', current_app=self.name)
        v20.update(extra_context or {})

        v21 = {
            'extra_context': v20,
            'authentication_form': self.login_form or AdminAuthenticationForm,
            'template_name': self.login_template or 'admin/login.html',
        }
        request.current_app = self.name
        return LoginView.as_view(**v21)(request)

    def autocomplete_view(self, request):
        return AutocompleteJsonView.as_view(admin_site=self)(request)

    @no_append_slash
    def catch_all_view(self, request, url):
        if settings.APPEND_SLASH and not url.endswith('/'):
            urlconf = getattr(request, 'urlconf', None)
            path = '%s/' % request.path_info
            try:
                match = resolve(path, urlconf)
            except Resolver404:
                pass
            else:
                if getattr(match.func, 'should_append_slash', True):
                    return HttpResponsePermanentRedirect(path)
        raise Http404

    def _build_app_dict(self, request, label=None):
        """
        Build the app dictionary. The optional `label` parameter filters models
        of a specific app.
        """
        v22 = {}

        if label:
            v23 = {
                m: v31 for m, v31 in self._registry.items()
                if m._meta.app_label == label
            }
        else:
            v23 = self._registry

        for v24, v25 in v23.items():
            v26 = v24._meta.app_label

            v27 = v25.has_module_permission(request)
            if not v27:
                continue

            v28 = v25.get_model_perms(request)

            # Check whether user has any perm for this module.
            # If so, add the module to the model_list.
            if True not in v28.values():
                continue

            v29 = (v26, v24._meta.model_name)
            v30 = {
                'model': v24,
                'name': capfirst(v24._meta.verbose_name_plural),
                'object_name': v24._meta.object_name,
                'perms': v28,
                'admin_url': None,
                'add_url': None,
            }
            if v28.get('change') or v28.get('view'):
                v30['view_only'] = not v28.get('change')
                try:
                    v30['admin_url'] = reverse('admin:%s_%s_changelist' % v29, current_app=self.name)
                except NoReverseMatch:
                    pass
            if v28.get('add'):
                try:
                    v30['add_url'] = reverse('admin:%s_%s_add' % v29, current_app=self.name)
                except NoReverseMatch:
                    pass

            if v26 in v22:
                v22[v26]['models'].append(v30)
            else:
                v22[v26] = {
                    'name': apps.get_app_config(v26).verbose_name,
                    'app_label': v26,
                    'app_url': reverse(
                        'admin:app_list',
                        kwargs={'app_label': v26},
                        current_app=self.name,
                    ),
                    'has_module_perms': v27,
                    'models': [v30],
                }

        if label:
            return v22.get(label)
        return v22

    def get_app_list(self, request):
        """
        Return a sorted list of all the installed apps that have been
        registered in this site.
        """
        v32 = self._build_app_dict(request)

        # Sort the apps alphabetically.
        v33 = sorted(v32.values(), key=lambda x: x['name'].lower())

        # Sort the models alphabetically within each app.
        for v34 in v33:
            v34['models'].sort(key=lambda x: x['name'])

        return v33

    def index(self, request, extra_context=None):
        """
        Display the main admin index page, which lists all of the installed
        apps that have been registered in this site.
        """
        v35 = self.get_app_list(request)

        v36 = {
            **self.each_context(request),
            'title': self.index_title,
            'subtitle': None,
            'app_list': v35,
            **(extra_context or {}),
        }

        request.current_app = self.name

        return TemplateResponse(request, self.index_template or 'admin/index.html', v36)

    def app_index(self, request, app_label, extra_context=None):
        v37 = self._build_app_dict(request, app_label)
        if not v37:
            raise Http404('The requested admin page does not exist.')
        # Sort the models alphabetically within each app.
        v37['models'].sort(key=lambda x: x['name'])
        v38 = {
            **self.each_context(request),
            'title': _('%(app)s administration') % {'app': v37['name']},
            'subtitle': None,
            'app_list': [v37],
            'app_label': app_label,
            **(extra_context or {}),
        }

        request.current_app = self.name

        return TemplateResponse(request, self.app_index_template or [
            'admin/%s/app_index.html' % app_label,
            'admin/app_index.html'
        ], v38)


class DefaultAdminSite(LazyObject):
    def _setup(self):
        v39 = import_string(apps.get_app_config('admin').default_site)
        self._wrapped = v39()


# This global object represents the default admin site, for the common case.
# You can provide your own AdminSite using the (Simple)AdminConfig.default_site
# attribute. You can also instantiate AdminSite in your own code to create a
# custom admin site.
site = DefaultAdminSite()

)
