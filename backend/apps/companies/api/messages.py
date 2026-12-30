from collections.abc import Mapping

from apps.accounts.api import messages as account_messages

ERRORS: dict[str, dict[str, str]] = {
    "name_too_long": {
        "es": "El nombre no puede tener más de %(max)d caracteres.",
        "pt-BR": "O nome não pode ter mais de %(max)d caracteres.",
        "en": "The name cannot be longer than %(max)d characters.",
    },
    "description_too_long": {
        "es": "La descripción no puede tener más de %(max)d caracteres.",
        "pt-BR": "A descrição não pode ter mais de %(max)d caracteres.",
        "en": "The description cannot be longer than %(max)d characters.",
    },
    "already_member": {
        "es": "Esta persona ya pertenece a la organización.",
        "pt-BR": "Esta pessoa já pertence à organização.",
        "en": "This person is already a member of the organization.",
    },
    "company_owner_required": {
        "es": "Solo el dueño de la organización puede invitar miembros.",
        "pt-BR": "Somente o proprietário da organização pode convidar membros.",
        "en": "Only the organization owner can invite members.",
    },
    "invitation_invalid": {
        "es": "Este enlace de invitación no es válido o ha caducado.",
        "pt-BR": "Este link de convite é inválido ou expirou.",
        "en": "This invitation link is invalid or has expired.",
    },
    "invitation_email_mismatch": {
        "es": "Esta invitación corresponde a otro correo electrónico.",
        "pt-BR": "Este convite pertence a outro endereço de e-mail.",
        "en": "This invitation belongs to a different email address.",
    },
}

_INVITATION_SENT: dict[str, str] = {
    "es": "La invitación fue enviada.",
    "pt-BR": "O convite foi enviado.",
    "en": "The invitation has been sent.",
}


def error_text(
    code: str, language: str, *, field: str = "", params: Mapping[str, object] | None = None
) -> str:
    texts = ERRORS.get(code)
    if texts is not None:
        text = texts[language]
        return text % dict(params) if params and "%(" in text else text
    return account_messages.error_text(code, language, field=field, params=params)


def invitation_sent_text(language: str) -> str:
    return _INVITATION_SENT[language]


def rate_limited_text(language: str, *, seconds: int) -> str:
    return account_messages.rate_limited_text(language, seconds=seconds)
