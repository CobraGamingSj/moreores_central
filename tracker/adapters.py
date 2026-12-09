import logging

from allauth.account.models import EmailAddress
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib.auth import get_user_model
from django.db.models import Q

logger = logging.getLogger(__name__)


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
        extra_data = sociallogin.account.extra_data or {}
        verified_claim = extra_data.get("email_verified", extra_data.get("verified_email"))
        if verified_claim is True or str(verified_claim).strip().casefold() in {"true", "1"}:
            google_email = str(extra_data.get("email", "")).strip().casefold()
            if google_email:
                verified_emails.add(google_email)
        if not verified_emails:
            logger.warning("Google sign-in returned no verified email; account link unchanged.")
            return

        user_model = get_user_model()
        email_matches = Q()
        for email in verified_emails:
            email_matches |= Q(email__iexact=email)
        candidate_ids = set(user_model.objects.filter(
            email_matches,
            is_staff=True,
            is_superuser=True,
        ).values_list("pk", flat=True))
        candidate_ids.update(EmailAddress.objects.filter(
            email_matches,
            verified=True,
            user__is_staff=True,
            user__is_superuser=True,
        ).values_list("user_id", flat=True))
        if len(candidate_ids) != 1:
            logger.warning("Google sign-in email did not resolve to exactly one administrator; account link unchanged.")
            return

        admin_user = user_model.objects.get(pk=candidate_ids.pop())
        matched_email = next(
            (email for email in verified_emails if admin_user.email and email == admin_user.email.strip().casefold()),
            None,
        )
        if not matched_email:
            matched_email = EmailAddress.objects.filter(
                user=admin_user,
                verified=True,
            ).filter(email_matches).values_list("email", flat=True).first()
        if not matched_email:
            logger.warning("Matching administrator has no verified address record; account link unchanged.")
            return

        sociallogin.user = admin_user
        account = sociallogin.account
        if not account.pk:
            sociallogin.connect(request, admin_user)
            sociallogin._did_authenticate_by_email = None
        elif account.user_id != admin_user.pk:
            account.user = admin_user
            account.save(update_fields=["user"])
        self._ensure_verified_email(admin_user, matched_email)
        logger.info("Linked Google social account to administrator id=%s.", admin_user.pk)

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
