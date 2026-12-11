import json

from django import forms
from django.contrib.admin.utils import (
    display_for_field, flatten_fieldsets, help_text_for_field, label_for_field,
    lookup_field, quote,
)
from django.core.exceptions import ObjectDoesNotExist
from django.db.models.fields.related import (
    ForeignObjectRel, ManyToManyRel, OneToOneField,
)
from django.forms.utils import flatatt
from django.template.defaultfilters import capfirst, linebreaksbr
from django.urls import NoReverseMatch, reverse
from django.utils.html import conditional_escape, format_html
from django.utils.safestring import mark_safe
from django.utils.translation import gettext, gettext_lazy as _

ACTION_CHECKBOX_NAME = '_selected_action'


class ActionForm(forms.Form):
    action = forms.ChoiceField(label=_('Action:'))
    select_across = forms.BooleanField(
        label='',
        required=False,
        initial=0,
        widget=forms.HiddenInput({'class': 'select-across'}),
    )


checkbox = forms.CheckboxInput({'class': 'action-select'}, lambda value: False)


class AdminForm:
    def __init__(self, form, fieldsets, prepopulated_fields, readonly_fields=None, model_admin=None):
        self.form, self.fieldsets = form, fieldsets
        self.prepopulated_fields = [{
            'field': form[k],
            'dependencies': [form[item] for item in v]
        } for k, v in prepopulated_fields.items()]
        self.model_admin = model_admin
        if readonly_fields is None:
            readonly_fields = ()
        self.readonly_fields = readonly_fields

    def __repr__(self):
        return (
            f'<{self.__class__.__qualname__}: '
            f'form={self.form.__class__.__qualname__} '
            f'fieldsets={self.fieldsets!r}>'
        )

    def __iter__(self):
        for x, y in self.fieldsets:
            yield Fieldset(
                self.form, x,
                readonly_fields=self.readonly_fields,
                model_admin=self.model_admin,
                **y
            )

    @property
    def errors(self):
        return self.form.errors

    @property
    def non_field_errors(self):
        return self.form.non_field_errors

    @property
    def media(self):
        res = self.form.media
        for g in self:
            res = res + g.media
        return res


class Fieldset:
    def __init__(self, form, name=None, readonly_fields=(), fields=(), classes=(),
                 description=None, model_admin=None):
        self.form = form
        self.name, self.fields = name, fields
        self.classes = ' '.join(classes)
        self.description = description
        self.model_admin = model_admin
        self.readonly_fields = readonly_fields

    @property
    def media(self):
        if 'collapse' in self.classes:
            return forms.Media(js=['admin/js/collapse.js'])
        return forms.Media()

    def __iter__(self):
        for x in self.fields:
            yield Fieldline(self.form, x, self.readonly_fields, model_admin=self.model_admin)


class Fieldline:
    def __init__(self, form, field, readonly_fields=None, model_admin=None):
        self.form = form  # A django.forms.Form instance
        if not hasattr(field, "__iter__") or isinstance(field, str):
            self.fields = [field]
        else:
            self.fields = field
        self.has_visible_field = not all(
            x in self.form.fields and self.form.fields[x].widget.is_hidden
            for x in self.fields
        )
        self.model_admin = model_admin
        if readonly_fields is None:
            readonly_fields = ()
        self.readonly_fields = readonly_fields

    def __iter__(self):
        for n, x in enumerate(self.fields):
            if x in self.readonly_fields:
                yield AdminReadonlyField(self.form, x, is_first=(n == 0), model_admin=self.model_admin)
            else:
                yield AdminField(self.form, x, is_first=(n == 0))

    def errors(self):
        return mark_safe(
            '\n'.join(
                self.form[x].errors.as_ul() for x in self.fields if x not in self.readonly_fields
            ).strip('\n')
        )


class AdminField:
    def __init__(self, form, field, is_first):
        self.field = form[field]  # A django.forms.BoundField instance
        self.is_first = is_first  # Whether this field is first on the line
        self.is_checkbox = isinstance(self.field.field.widget, forms.CheckboxInput)
        self.is_readonly = False

    def label_tag(self):
        lst = []
        s = conditional_escape(self.field.label)
        if self.is_checkbox:
            lst.append('vCheckboxLabel')

        if self.field.field.required:
            lst.append('required')
        if not self.is_first:
            lst.append('inline')
        d = {'class': ' '.join(lst)} if lst else {}
        # checkboxes should not have a label suffix as the checkbox appears
        # to the left of the label.
        return self.field.label_tag(
            contents=mark_safe(s), attrs=d,
            label_suffix='' if self.is_checkbox else None,
        )

    def errors(self):
        return mark_safe(self.field.errors.as_ul())


class AdminReadonlyField:
    def __init__(self, form, field, is_first, model_admin=None):
        # Make self.field look a little bit like a field. This means that
        # {{ field.name }} must be a useful class name to identify the field.
        # For convenience, store other field-related data here too.
        if callable(field):
            s = field.__name__ if field.__name__ != '<lambda>' else ''
        else:
            s = field

        if form._meta.labels and s in form._meta.labels:
            val = form._meta.labels[s]
        else:
            val = label_for_field(field, form._meta.model, model_admin, form=form)

        if form._meta.help_texts and s in form._meta.help_texts:
            tmp = form._meta.help_texts[s]
        else:
            tmp = help_text_for_field(s, form._meta.model)

        if field in form.fields:
            flag = form.fields[field].widget.is_hidden
        else:
            flag = False

        self.field = {
            'name': s,
            'label': val,
            'help_text': tmp,
            'field': field,
            'is_hidden': flag,
        }
        self.form = form
        self.model_admin = model_admin
        self.is_first = is_first
        self.is_checkbox = False
        self.is_readonly = True
        self.empty_value_display = model_admin.get_empty_value_display()

    def label_tag(self):
        d = {}
        if not self.is_first:
            d["class"] = "inline"
        val = self.field['label']
        return format_html('<label{}>{}{}</label>', flatatt(d), capfirst(val), self.form.label_suffix)

    def get_admin_url(self, remote_field, remote_obj):
        url_name = 'admin:%s_%s_change' % (
            remote_field.model._meta.app_label,
            remote_field.model._meta.model_name,
        )
        try:
            url = reverse(
                url_name,
                args=[quote(remote_obj.pk)],
                current_app=self.model_admin.admin_site.name,
            )
            return format_html('<a href="{}">{}</a>', url, remote_obj)
        except NoReverseMatch:
            return str(remote_obj)

    def contents(self):
        from django.contrib.admin.templatetags.admin_list import _boolean_icon
        k, o, model_admin = self.field['field'], self.form.instance, self.model_admin
        try:
            x, y, v = lookup_field(k, o, model_admin)
        except (AttributeError, ValueError, ObjectDoesNotExist):
            res = self.empty_value_display
        else:
            if k in self.form.fields:
                w = self.form[k].field.widget
                # This isn't elegant but suffices for contrib.auth's
                # ReadOnlyPasswordHashWidget.
                if getattr(w, 'read_only', False):
                    return w.render(k, v)
            if x is None:
                if getattr(y, 'boolean', False):
                    res = _boolean_icon(v)
                else:
                    if hasattr(v, "__html__"):
                        res = v
                    else:
                        res = linebreaksbr(v)
            else:
                if isinstance(x.remote_field, ManyToManyRel) and v is not None:
                    res = ", ".join(map(str, v.all()))
                elif (
                    isinstance(x.remote_field, (ForeignObjectRel, OneToOneField)) and
                    v is not None
                ):
                    res = self.get_admin_url(x.remote_field, v)
                else:
                    res = display_for_field(v, x, self.empty_value_display)
                res = linebreaksbr(res)
        return conditional_escape(res)


class InlineAdminFormSet:
    """
    A wrapper around an inline formset for use in the admin system.
    """
    def __init__(self, inline, formset, fieldsets, prepopulated_fields=None,
                 readonly_fields=None, model_admin=None, has_add_permission=True,
                 has_change_permission=True, has_delete_permission=True,
                 has_view_permission=True):
        self.opts = inline
        self.formset = formset
        self.fieldsets = fieldsets
        self.model_admin = model_admin
        if readonly_fields is None:
            readonly_fields = ()
        self.readonly_fields = readonly_fields
        if prepopulated_fields is None:
            prepopulated_fields = {}
        self.prepopulated_fields = prepopulated_fields
        self.classes = ' '.join(inline.classes) if inline.classes else ''
        self.has_add_permission = has_add_permission
        self.has_change_permission = has_change_permission
        self.has_delete_permission = has_delete_permission
        self.has_view_permission = has_view_permission

    def __iter__(self):
        if self.has_change_permission:
            r = self.readonly_fields
        else:
            r = self.readonly_fields + flatten_fieldsets(self.fieldsets)

        for t, o in zip(self.formset.initial_forms, self.formset.get_queryset()):
            u = self.opts.get_view_on_site_url(o)
            yield InlineAdminForm(
                self.formset, t, self.fieldsets, self.prepopulated_fields,
                o, r, model_admin=self.opts,
                view_on_site_url=u,
            )
        for t in self.formset.extra_forms:
            yield InlineAdminForm(
                self.formset, t, self.fieldsets, self.prepopulated_fields,
                None, self.readonly_fields, model_admin=self.opts,
            )
        if self.has_add_permission:
            yield InlineAdminForm(
                self.formset, self.formset.empty_form,
                self.fieldsets, self.prepopulated_fields, None,
                self.readonly_fields, model_admin=self.opts,
            )

    def fields(self):
        p = getattr(self.formset, "fk", None)
        e = self.formset.empty_form
        a = e._meta.labels or {}
        b = e._meta.help_texts or {}
        for n, s in enumerate(flatten_fieldsets(self.fieldsets)):
            if p and p.name == s:
                continue
            if not self.has_change_permission or s in self.readonly_fields:
                obj = e.fields.get(s)
                flag = False
                if obj is not None:
                    flag = obj.widget.is_hidden
                yield {
                    'name': s,
                    'label': a.get(s) or label_for_field(
                        s,
                        self.opts.model,
                        self.opts,
                        form=e,
                    ),
                    'widget': {'is_hidden': flag},
                    'required': False,
                    'help_text': b.get(s) or help_text_for_field(s, self.opts.model),
                }
            else:
                obj = e.fields[s]
                val = obj.label
                if val is None:
                    val = label_for_field(s, self.opts.model, self.opts, form=e)
                yield {
                    'name': s,
                    'label': val,
                    'widget': obj.widget,
                    'required': obj.required,
                    'help_text': obj.help_text,
                }

    def inline_formset_data(self):
        n = self.opts.verbose_name
        return json.dumps({
            'name': '#%s' % self.formset.prefix,
            'options': {
                'prefix': self.formset.prefix,
                'addText': gettext('Add another %(verbose_name)s') % {
                    'verbose_name': capfirst(n),
                },
                'deleteText': gettext('Remove'),
            }
        })

    @property
    def forms(self):
        return self.formset.forms

    @property
    def non_form_errors(self):
        return self.formset.non_form_errors

    @property
    def media(self):
        res = self.opts.media + self.formset.media
        for g in self:
            res = res + g.media
        return res


class InlineAdminForm(AdminForm):
    """
    A wrapper around an inline form for use in the admin system.
    """
    def __init__(self, formset, form, fieldsets, prepopulated_fields, original,
                 readonly_fields=None, model_admin=None, view_on_site_url=None):
        self.formset = formset
        self.model_admin = model_admin
        self.original = original
        self.show_url = original and view_on_site_url is not None
        self.absolute_url = view_on_site_url
        super().__init__(form, fieldsets, prepopulated_fields, readonly_fields, model_admin)

    def __iter__(self):
        for x, y in self.fieldsets:
            yield InlineFieldset(
                self.formset, self.form, x, self.readonly_fields,
                model_admin=self.model_admin, **y
            )

    def needs_explicit_pk_field(self):
        return (
            # Auto fields are editable, so check for auto or non-editable pk.
            self.form._meta.model._meta.auto_field or not self.form._meta.model._meta.pk.editable or
            # Also search any parents for an auto field. (The pk info is
            # propagated to child models so that does not need to be checked
            # in parents.)
            any(x._meta.auto_field or not x._meta.model._meta.pk.editable
                for x in self.form._meta.model._meta.get_parent_list())
        )

    def pk_field(self):
        return AdminField(self.form, self.formset._pk_field.name, False)

    def fk_field(self):
        p = getattr(self.formset, "fk", None)
        if p:
            return AdminField(self.form, p.name, False)
        else:
            return ""

    def deletion_field(self):
        from django.forms.formsets import DELETION_FIELD_NAME
        return AdminField(self.form, DELETION_FIELD_NAME, False)

    def ordering_field(self):
        from django.forms.formsets import ORDERING_FIELD_NAME
        return AdminField(self.form, ORDERING_FIELD_NAME, False)


class InlineFieldset(Fieldset):
    def __init__(self, formset, *args, **kwargs):
        self.formset = formset
        super().__init__(*args, **kwargs)

    def __iter__(self):
        p = getattr(self.formset, "fk", None)
        for x in self.fields:
            if not p or p.name != x:
                yield Fieldline(self.form, x, self.readonly_fields, model_admin=self.model_admin)


class AdminErrorList(forms.utils.ErrorList):
    """Store errors for the form/formsets in an add/change view."""
    def __init__(self, form, inline_formsets):
        super().__init__()

        if form.is_bound:
            self.extend(form.errors.values())
            for t in inline_formsets:
                self.extend(t.non_form_errors())
                for u in t.errors:
                    self.extend(u.values())
