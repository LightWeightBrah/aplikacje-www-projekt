from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from crm.me_view import MeAvatarView, MePasswordView, MeView
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView


class CrmTokenSerializer(TokenObtainPairSerializer):
    """Token JWT z dodatkowymi danymi (custom claims, Lab 7): kto to jest i jaką ma rolę –
    klient API wie to od razu z tokena, bez pytania /api/me/."""

    @classmethod
    def get_token(cls, user):
        from crm.roles import is_manager

        token = super().get_token(user)
        token["username"] = user.username
        token["full_name"] = user.get_full_name()
        token["role"] = "manager" if is_manager(user) else "agent"
        token["is_staff"] = user.is_staff
        return token


class LoginView(TokenObtainPairView):
    """Logowanie z limitem prób z jednego adresu IP – nikt z zewnątrz nie zgadnie hasła „na siłę”."""

    serializer_class = CrmTokenSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"


urlpatterns = [
    path("", RedirectView.as_view(url="/crm/")),  # goły adres serwera prowadzi do aplikacji
    path("admin/", admin.site.urls),
    path("api/", include("crm.urls")),
    path("crm/", include("crm.web_urls")),
    path("api/me/", MeView.as_view()),
    path("api/me/password/", MePasswordView.as_view()),
    path("api/me/avatar/", MeAvatarView.as_view()),
    path("api/token/", LoginView.as_view()),
    path("api/token/refresh/", TokenRefreshView.as_view()),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
]