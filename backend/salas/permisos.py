from allauth.account.models import EmailAddress
from rest_framework.exceptions import NotAuthenticated
from rest_framework.permissions import SAFE_METHODS, BasePermission


def tiene_email_verificado(usuario):
    return EmailAddress.objects.filter(user=usuario, verified=True).exists()


class LeerLibreEscribirVerificado(BasePermission):
    message = "Verificá tu email para poder participar."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        if not request.user.is_authenticated:
            raise NotAuthenticated("Ingresá a tu cuenta para poder participar.")
        return tiene_email_verificado(request.user)