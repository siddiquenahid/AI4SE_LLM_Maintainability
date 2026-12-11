from django.apps import apps
from django.core.exceptions import FieldDoesNotExist, PermissionDenied
from django.http import Http404, JsonResponse
from django.views.generic.list import BaseListView


class AutocompleteJsonView(BaseListView):
    """Handle AutocompleteWidget's AJAX requests for data."""
    paginate_by = 20
    admin_site = None

    def get(self, request, *args, **kwargs):
        """
        Return a JsonResponse with search results as defined in
        serialize_result(), by default:
        {
            results: [{id: "123" text: "foo"}],
            pagination: {more: true}
        }
        """
        self.term, self.model_admin, self.source_field, to_field_name = self.process_request(request)

        if not self.has_perm(request):
            raise PermissionDenied

        self.object_list = self.get_queryset()
        context = self.get_context_data()
        return JsonResponse({
            'results': [
                self.serialize_result(obj, to_field_name)
                for obj in context['object_list']
            ],
            'pagination': {'more': context['page_obj'].has_next()},
        })

    def serialize_result(self, obj, to_field_name):
        """
        Convert the provided model object to a dictionary that is added to the
        results list.
        """
        return {'id': str(getattr(obj, to_field_name)), 'text': str(obj)}

    def get_paginator(self, *args, **kwargs):
        """Use the ModelAdmin's paginator."""
        return self.model_admin.get_paginator(self.request, *args, **kwargs)

    def get_queryset(self):
        """Return queryset based on ModelAdmin.get_search_results()."""
        q = self.model_admin.get_queryset(self.request)
        q = q.complex_filter(self.source_field.get_limit_choices_to())
        q, flag = self.model_admin.get_search_results(self.request, q, self.term)
        if flag:
            q = q.distinct()
        return q

    def process_request(self, request):
        """
        Validate request integrity, extract and return request parameters.

        Since the subsequent view permission check requires the target model
        admin, which is determined here, raise PermissionDenied if the
        requested app, model or field are malformed.

        Raise Http404 if the target model admin is not configured properly with
        search_fields.
        """
        t1 = request.GET.get('term', '')
        try:
            a = request.GET['app_label']
            m = request.GET['model_name']
            f = request.GET['field_name']
        except KeyError as ex:
            raise PermissionDenied from ex

        # Retrieve objects from parameters.
        try:
            s = apps.get_model(a, m)
        except LookupError as ex:
            raise PermissionDenied from ex

        try:
            source_field = s._meta.get_field(f)
        except FieldDoesNotExist as ex:
            raise PermissionDenied from ex
        try:
            r = source_field.remote_field.model
        except AttributeError as ex:
            raise PermissionDenied from ex
        try:
            model_admin = self.admin_site._registry[r]
        except KeyError as ex:
            raise PermissionDenied from ex

        # Validate suitability of objects.
        if not model_admin.get_search_fields(request):
            raise Http404(
                '%s must have search_fields for the autocomplete_view.' %
                type(model_admin).__qualname__
            )

        to_field_name = getattr(source_field.remote_field, 'field_name', r._meta.pk.attname)
        to_field_name = r._meta.get_field(to_field_name).attname
        if not model_admin.to_field_allowed(request, to_field_name):
            raise PermissionDenied

        return t1, model_admin, source_field, to_field_name

    def has_perm(self, request, obj=None):
        """Check if user has permission to access the related model."""
        return self.model_admin.has_view_permission(request, obj=obj)
