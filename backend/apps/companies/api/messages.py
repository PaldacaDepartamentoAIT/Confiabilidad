from collections.abc import Mapping

from apps.accounts.api import messages as account_messages

ERRORS: dict[str, dict[str, str]] = {
    "name_too_long": {
        "es": "El nombre no puede tener más de %(max)d caracteres.",
        "pt-BR": "O nome não pode ter mais de %(max)d caracteres.",
        "en": "The name cannot be longer than %(max)d characters.",
    },
    "duplicate_property_name": {
        "es": "Ya existe una propiedad con este nombre.",
        "pt-BR": "Já existe uma propriedade com este nome.",
        "en": "A property with this name already exists.",
    },
    "unknown_property_type": {
        "es": "Tipo de propiedad no válido.",
        "pt-BR": "Tipo de propriedade inválido.",
        "en": "Unknown property type.",
    },
    "value_too_long": {
        "es": "El valor no puede tener más de %(max)d caracteres.",
        "pt-BR": "O valor não pode ter mais de %(max)d caracteres.",
        "en": "The value cannot be longer than %(max)d characters.",
    },
    "invalid_int": {
        "es": "Introduce un número entero válido.",
        "pt-BR": "Informe um número inteiro válido.",
        "en": "Enter a valid integer.",
    },
    "int_out_of_range": {
        "es": "El entero debe estar entre -2147483648 y 2147483647.",
        "pt-BR": "O número inteiro deve estar entre -2147483648 e 2147483647.",
        "en": "Integer must be between -2147483648 and 2147483647.",
    },
    "invalid_float": {
        "es": "Introduce un número decimal finito válido.",
        "pt-BR": "Informe um número decimal finito válido.",
        "en": "Enter a valid finite decimal number.",
    },
    "invalid_email": {
        "es": "Introduce una dirección de correo válida.",
        "pt-BR": "Informe um endereço de e-mail válido.",
        "en": "Enter a valid email address.",
    },
    "invalid_url": {
        "es": "Introduce una URL absoluta válida.",
        "pt-BR": "Informe uma URL absoluta válida.",
        "en": "Enter a valid absolute URL.",
    },
    "url_scheme_not_allowed": {
        "es": "La URL debe usar el esquema http o https.",
        "pt-BR": "A URL deve usar o esquema http ou https.",
        "en": "URL scheme must be http or https.",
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
