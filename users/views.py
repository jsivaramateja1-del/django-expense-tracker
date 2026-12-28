from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.views import View

from expenses.services import give_starter_pack

from .forms import RememberLoginForm, SignupForm


class RememberLoginView(LoginView):
    """Django's LoginView + a 'Remember me' checkbox (Day 16 Level 3)."""
    template_name = "registration/login.html"
    authentication_form = RememberLoginForm

    def form_valid(self, form):
        response = super().form_valid(form)
        if form.cleaned_data.get("remember"):
            # stay logged in for 30 days
            self.request.session.set_expiry(60 * 60 * 24 * 30)
        else:
            # expire when the browser closes
            self.request.session.set_expiry(0)
        return response


class SignupView(View):
    """Signup page: create the user, give the starter pack, log them in."""

    def get(self, request):
        return render(request, "registration/signup.html", {"form": SignupForm()})

    def post(self, request):
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            give_starter_pack(user)          # Day 14 starter pack (atomic)
            login(request, user)             # auto login after signup
            return redirect("/expenses/")
        return render(request, "registration/signup.html", {"form": form})
