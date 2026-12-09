from allauth.account.models import EmailAddress
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib.auth import get_user_model
from django.db.models import Q


class CentralSocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        super().pre_social_login(request, sociallogin)
        if sociallogin.account.provider != "google":
            return

        verified_emails = {
            address.email.strip().casefold()
            for address in sociallogin.email_addresses
            if address.verified and address.email.strip()
        }
        if not verified_emails:
            return

        user_model = get_user_model()
        email_matches = Q()
        for email in verified_emails:
            email_matches |= Q(email__iexact=email)
        admin_users = user_model.objects.filter(
            email_matches,
            is_staff=True,
            is_superuser=True,
        )
        candidates = list(admin_users)
        if len(candidates) != 1:
            return

        admin_user = candidates[0]
        matched_email = admin_user.email.strip().casefold()
        if matched_email not in verified_emails:
            return
        if sociallogin.user == admin_user:
            self._ensure_verified_email(admin_user, matched_email)
            return

        sociallogin.user = admin_user
        account = sociallogin.account
        if account.pk:
            account.user = admin_user
            account.save(update_fields=["user"])
            self._ensure_verified_email(admin_user, matched_email)
        elif not getattr(sociallogin, "_did_authenticate_by_email", None):
            sociallogin.connect(request, admin_user)
            sociallogin._did_authenticate_by_email = None
            self._ensure_verified_email(admin_user, matched_email)
        else:
            self._ensure_verified_email(admin_user, matched_email)

    @staticmethod
    def _ensure_verified_email(user, email):
        address, _ = EmailAddress.objects.get_or_create(
            user=user,
            email__iexact=email,
            defaults={
                "email": email,
                "verified": True,
                "primary": not EmailAddress.objects.filter(user=user, primary=True).exists(),
            },
        )
        if not address.verified:
            address.verified = True
            address.save(update_fields=["verified"])
