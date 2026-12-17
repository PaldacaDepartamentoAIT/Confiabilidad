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
}


def error_text(
    code: str, language: str, *, field: str = "", params: Mapping[str, object] | None = None
) -> str:
    texts = ERRORS.get(code)
    if texts is not None:
        text = texts[language]
        return text % dict(params) if params and "%(" in text else text
    return account_messages.error_text(code, language, field=field, params=params)
