import unicodedata

from django import forms
from django.contrib.auth import authenticate, get_user_model, password_validation
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX, identify_hasher
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.sites.shortcuts import get_current_site
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.template import loader
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.utils.text import capfirst
from django.utils.translation import gettext
from django.utils.translation import gettext_lazy as _

UserModel = get_user_model()




class ReadOnlyPasswordHashWidget(forms.Widget):
    template_name = "auth/widgets/read_only_password_hash.html"
    read_only = True

    def get_context(self, name, value, attrs):
        res = super().get_context(name, value, attrs)
        lst = []
        if not value or value.startswith(UNUSABLE_PASSWORD_PREFIX):
            lst.append({"label": gettext("No password set.")})
        else:
            try:
                h = identify_hasher(value)
            except ValueError:
                lst.append(
                    {
                        "label": gettext(
                            "Invalid password format or unknown hashing algorithm."
                        )
                    }
                )
            else:
                for k, v in h.safe_summary(value).items():
                    lst.append({"label": gettext(k), "value": v})
        res["summary"] = lst
        return res

    def id_for_label(self, id_):
        return None


class ReadOnlyPasswordHashField(forms.Field):
    widget = ReadOnlyPasswordHashWidget

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("required", False)
        kwargs.setdefault("disabled", True)
        super().__init__(*args, **kwargs)


class UsernameField(forms.CharField):
    def to_python(self, value):
        return unicodedata.normalize("NFKC", super().to_python(value))

    def widget_attrs(self, widget):
        return {
            **super().widget_attrs(widget),
            "autocapitalize": "none",
            "autocomplete": "username",
        }


class UserCreationForm(forms.ModelForm):
    """
    A form that creates a user, with no privileges, from the given username and
    password.
    """

    error_messages = {
        "password_mismatch": _("The two password fields didn’t match."),
    }
    password1 = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text=password_validation.password_validators_help_text_html(),
    )
    password2 = forms.CharField(
        label=_("Password confirmation"),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        strip=False,
        help_text=_("Enter the same password as before, for verification."),
    )

    class Meta:
        model = User
        fields = ("username",)
        field_classes = {"username": UsernameField}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self._meta.model.USERNAME_FIELD in self.fields:
            self.fields[self._meta.model.USERNAME_FIELD].widget.attrs[
                "autofocus"
            ] = True

    def clean_password2(self):
        a = self.cleaned_data.get("password1")
        b = self.cleaned_data.get("password2")
        if a:
            if b:
                if a != b:
                    raise ValidationError(
                        self.error_messages["password_mismatch"],
                        code="password_mismatch",
                    )
        return b

    def _post_clean(self):
        super()._post_clean()
        # Validate the password after self.instance is updated with form data
        # by super().
        s = self.cleaned_data.get("password2")
        if s:
            try:
                password_validation.validate_password(s, self.instance)
            except ValidationError as e:
                self.add_error("password2", e)

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
            if hasattr(self, "save_m2m"):
                self.save_m2m()
        return user


class UserChangeForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField(
        label=_("Password"),
        help_text=_(
            "Raw passwords are not stored, so there is no way to see this "
            "user’s password, but you can change the password using "
            '<a href="{}">this form</a>.'
        ),
    )

    class Meta:
        model = User
        fields = "__all__"
        field_classes = {"username": UsernameField}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        p = self.fields.get("password")
        if p:
            p.help_text = p.help_text.format(
                f"../../{self.instance.pk}/password/"
            )
        q = self.fields.get("user_permissions")
        if q:
            q.queryset = q.queryset.select_related(
                "content_type"
            )


class AuthenticationForm(forms.Form):
    """
    Base class for authenticating users. Extend this to get a form that accepts
    username/password logins.
    """

    username = UsernameField(widget=forms.TextInput(attrs={"autofocus": True}))
    password = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    error_messages = {
        "invalid_login": _(
            "Please enter a correct %(username)s and password. Note that both "
            "fields may be case-sensitive."
        ),
        "inactive": _("This account is inactive."),
    }

    def __init__(self, request=None, *args, **kwargs):
        """
        The 'request' parameter is set for custom auth use by subclasses.
        The form data comes in via the standard 'data' kwarg.
        """
        self.request = request
        self.user_cache = None
        super().__init__(*args, **kwargs)

        # Set the max length and label for the "username" field.
        self.username_field = UserModel._meta.get_field(UserModel.USERNAME_FIELD)
        mx = self.username_field.max_length or 254
        self.fields["username"].max_length = mx
        self.fields["username"].widget.attrs["maxlength"] = mx
        if self.fields["username"].label is None:
            self.fields["username"].label = capfirst(self.username_field.verbose_name)

    def clean(self):
        n = self.cleaned_data.get("username")
        s = self.cleaned_data.get("password")

        if n is not None:
            if s:
                self.user_cache = authenticate(
                    self.request, username=n, password=s
                )
                if self.user_cache is None:
                    raise self.get_invalid_login_error()
                else:
                    self.confirm_login_allowed(self.user_cache)

        return self.cleaned_data

    def confirm_login_allowed(self, user):
        """
        Controls whether the given User may log in. This is a policy setting,
        independent of end-user authentication. This default behavior is to
        allow login by active users, and reject login by inactive users.

        If the given user cannot log in, this method should raise a
        ``ValidationError``.

        If the given user may log in, this method should return None.
        """
        if not user.is_active:
            raise ValidationError(
                self.error_messages["inactive"],
                code="inactive",
            )

    def get_user(self):
        return self.user_cache

    def get_invalid_login_error(self):
        return ValidationError(
            self.error_messages["invalid_login"],
            code="invalid_login",
            params={"username": self.username_field.verbose_name},
        )


class PasswordResetForm(forms.Form):
    email = forms.EmailField(
        label=_("Email"),
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )

    def send_mail(
        self,
        subject_template_name,
        email_template_name,
        context,
        from_email,
        to_email,
        html_email_template_name=None,
    ):
        """
        Send a django.core.mail.EmailMultiAlternatives to `to_email`.
        """
        t = loader.render_to_string(subject_template_name, context)
        # Email subject *must not* contain newlines
        t = "".join(t.splitlines())
        b = loader.render_to_string(email_template_name, context)

        m = EmailMultiAlternatives(t, b, from_email, [to_email])
        if html_email_template_name is not None:
            h = loader.render_to_string(html_email_template_name, context)
            m.attach_alternative(h, "text/html")

        m.send()

    def get_users(self, email):
        """Given an email, return matching user(s) who should receive a reset.

        This allows subclasses to more easily customize the default policies
        that prevent inactive users and users with unusable passwords from
        resetting their password.
        """
        f = UserModel.get_email_field_name()
        qs = UserModel._default_manager.filter(
            **{
                "%s__iexact" % f: email,
                "is_active": True,
            }
        )
        return (
            o
            for o in qs
            if o.has_usable_password()
            and (
                lambda z: unicodedata.normalize("NFKC", email).casefold()
                == unicodedata.normalize("NFKC", z).casefold()
            )(getattr(o, f))
        )

    def save(
        self,
        domain_override=None,
        subject_template_name="registration/password_reset_subject.txt",
        email_template_name="registration/password_reset_email.html",
        use_https=False,
        token_generator=default_token_generator,
        from_email=None,
        request=None,
        html_email_template_name=None,
        extra_email_context=None,
    ):
        """
        Generate a one-use only link for resetting password and send it to the
        user.
        """
        em = self.cleaned_data["email"]
        if domain_override:
            nm = dom = domain_override
        else:
            cs = get_current_site(request)
            nm = cs.name
            dom = cs.domain
        fld = UserModel.get_email_field_name()
        for u in self.get_users(em):
            ue = getattr(u, fld)
            ctx = {
                "email": ue,
                "domain": dom,
                "site_name": nm,
                "uid": urlsafe_base64_encode(force_bytes(u.pk)),
                "user": u,
                "token": token_generator.make_token(u),
                "protocol": "https" if use_https else "http",
                **(extra_email_context or {}),
            }
            self.send_mail(
                subject_template_name,
                email_template_name,
                ctx,
                from_email,
                ue,
                html_email_template_name=html_email_template_name,
            )


class SetPasswordForm(forms.Form):
    """
    A form that lets a user set their password without entering the old
    password
    """

    error_messages = {
        "password_mismatch": _("The two password fields didn’t match."),
    }
    new_password1 = forms.CharField(
        label=_("New password"),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        strip=False,
        help_text=password_validation.password_validators_help_text_html(),
    )
    new_password2 = forms.CharField(
        label=_("New password confirmation"),
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_new_password2(self):
        x = self.cleaned_data.get("new_password1")
        y = self.cleaned_data.get("new_password2")
        if x:
            if y:
                if x != y:
                    raise ValidationError(
                        self.error_messages["password_mismatch"],
                        code="password_mismatch",
                    )
        password_validation.validate_password(y, self.user)
        return y

    def save(self, commit=True):
        k = self.cleaned_data["new_password1"]
        self.user.set_password(k)
        if commit:
            self.user.save()
        return self.user


class PasswordChangeForm(SetPasswordForm):
    """
    A form that lets a user change their password by entering their old
    password.
    """

    error_messages = {
        **SetPasswordForm.error_messages,
        "password_incorrect": _(
            "Your old password was entered incorrectly. Please enter it again."
        ),
    }
    old_password = forms.CharField(
        label=_("Old password"),
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password", "autofocus": True}
        ),
    )

    field_order = ["old_password", "new_password1", "new_password2"]

    def clean_old_password(self):
        """
        Validate that the old_password field is correct.
        """
        w = self.cleaned_data["old_password"]
        if not self.user.check_password(w):
            raise ValidationError(
                self.error_messages["password_incorrect"],
                code="password_incorrect",
            )
        else:
            return w


class AdminPasswordChangeForm(forms.Form):
    """
    A form used to change the password of a user in the admin interface.
    """

    error_messages = {
        "password_mismatch": _("The two password fields didn’t match."),
    }
    required_css_class = "required"
    password1 = forms.CharField(
        label=_("Password"),
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "autofocus": True}
        ),
        strip=False,
        help_text=password_validation.password_validators_help_text_html(),
    )
    password2 = forms.CharField(
        label=_("Password (again)"),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        strip=False,
        help_text=_("Enter the same password as before, for verification."),
    )

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password2(self):
        p = self.cleaned_data.get("password1")
        q = self.cleaned_data.get("password2")
        if p:
            if q:
                if p != q:
                    raise ValidationError(
                        self.error_messages["password_mismatch"],
                        code="password_mismatch",
                    )
        password_validation.validate_password(q, self.user)
        return q

    def save(self, commit=True):
        """Save the new password."""
        k = self.cleaned_data["password1"]
        self.user.set_password(k)
        if commit:
            self.user.save()
        return self.user

    @property
    def changed_data(self):
        d = super().changed_data
        for n in self.fields:
            if n not in d:
                return []
        return ["password"]
