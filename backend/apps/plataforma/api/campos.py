"""Campos de entrada próprios da API da plataforma."""

from typing import Any

from rest_framework import serializers


class CentavosEstritoField(serializers.IntegerField):
    """`IntegerField` que recusa texto, número com casas e booleano (ADR 0047; M-1 da
    Segurança, #836). O valor do corpo só serve para conferir o preço, nunca para gravar."""

    default_error_messages = {"invalid": "Envie o valor em centavos, como número inteiro."}

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("min_value", 0)
        super().__init__(**kwargs)

    def to_internal_value(self, data: Any) -> int:
        if isinstance(data, bool) or not isinstance(data, int):
            self.fail("invalid")
        return int(super().to_internal_value(data))
