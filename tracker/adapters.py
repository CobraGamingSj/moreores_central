import logging

from allauth.account.models import EmailAddress
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib.auth import get_user_model
from django.db import transaction

logger = logging.getLogger(__name__)


def _email_identity(email):
    normalized = email.strip().casefold()
    local_part, separator, domain = normalized.rpartition("@")
    if not separator:
        return normalized
    if domain == "gmail.com":
        local_part = local_part.replace(".", "")
    return f"{local_part}@{domain}"


class CentralSocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        super().pre_social_login(request, sociallogin)
        if sociallogin.account.provider != "google":
            return

        verified_emails = {
            address.email.strip()
            for address in sociallogin.email_addresses
            if address.verified and address.email.strip()
        }
        extra_data = sociallogin.account.extra_data or {}
        verified_claim = extra_data.get("email_verified", extra_data.get("verified_email"))
        if verified_claim is True or str(verified_claim).strip().casefold() in {"true", "1"}:
            google_email = str(extra_data.get("email", "")).strip()
            if google_email:
                verified_emails.add(google_email)
        if not verified_emails:
            logger.warning("Google sign-in returned no verified email; account link unchanged.")
            return

        email_identities = {_email_identity(email) for email in verified_emails}
        user_model = get_user_model()
        candidate_ids = {
            user_id
            for user_id, email in user_model.objects.filter(is_staff=True).values_list("pk", "email")
            if email and _email_identity(email) in email_identities
        }
        candidate_ids.update(
            user_id
            for user_id, email in EmailAddress.objects.filter(
                verified=True,
                user__is_staff=True,
            ).values_list("user_id", "email")
            if _email_identity(email) in email_identities
        )
        if len(candidate_ids) != 1:
            logger.warning(
                "Google sign-in email matched %s staff accounts; account link unchanged.",
                len(candidate_ids),
            )
            return

        admin_user = user_model.objects.get(pk=candidate_ids.pop())
        admin_emails = [admin_user.email]
        admin_emails.extend(
            EmailAddress.objects.filter(user=admin_user, verified=True).values_list("email", flat=True)
        )
        matched_email = next(
            (
                email
                for email in verified_emails
                if any(admin_email and _email_identity(email) == _email_identity(admin_email) for admin_email in admin_emails)
            ),
            None,
        )
        if not matched_email:
            logger.warning("Matching administrator has no verified address record; account link unchanged.")
            return

        account = sociallogin.account
        previous_user = account.user if account.pk else sociallogin.user
        with transaction.atomic():
            if previous_user and previous_user.pk and previous_user.pk != admin_user.pk:
                self._move_verified_email(previous_user, admin_user, matched_email)
            sociallogin.user = admin_user
            if not account.pk:
                sociallogin.connect(request, admin_user)
                sociallogin._did_authenticate_by_email = None
            elif account.user_id != admin_user.pk:
                account.user = admin_user
                account.save(update_fields=["user"])
            self._ensure_verified_email(admin_user, matched_email)
        logger.info("Linked Google social account to administrator id=%s.", admin_user.pk)

    @staticmethod
    def _move_verified_email(source_user, target_user, email):
        source_address = EmailAddress.objects.filter(
            user=source_user,
            email__iexact=email,
            verified=True,
        ).first()
        if not source_address:
            return

        target_address = EmailAddress.objects.filter(
            user=target_user,
            email__iexact=source_address.email,
        ).first()
        if target_address:
            other_primary = EmailAddress.objects.filter(
                user=target_user,
                primary=True,
            ).exclude(pk=target_address.pk).exists()
            target_address.verified = target_address.verified or source_address.verified
            target_address.primary = target_address.primary or (source_address.primary and not other_primary)
            source_address.delete()
            target_address.save(update_fields=["verified", "primary"])
            return

        has_primary = EmailAddress.objects.filter(user=target_user, primary=True).exists()
        source_address.user = target_user
        if has_primary:
            source_address.primary = False
        source_address.save(update_fields=["user", "primary"])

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
