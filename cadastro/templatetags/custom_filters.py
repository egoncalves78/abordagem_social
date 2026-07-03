# your_app/templatetags/custom_filters.py
from django import template
from datetime import date

register = template.Library()

@register.filter
def idade(birthdate):
    today = date.today()
    return today.year - birthdate.year - ((today.month, today.day) < (birthdate.month, birthdate.day))

from django import template
from datetime import date

register = template.Library()

@register.filter
def calcular_idade(value):
    if not value:
        return None
    today = date.today()
    return today.year - value.year - ((today.month, today.day) < (value.month, value.day))

from django import template

register = template.Library()

@register.filter
def mask_cpf_cnpj(value):
    # Verifica se o valor tem 11 dígitos (CPF) ou 14 dígitos (CNPJ)
    if value:
        value = ''.join(filter(str.isdigit, value))  # Remove qualquer caractere não numérico

        if len(value) == 11:  # CPF
            return f"{value[:3]}.{value[3:6]}.{value[6:9]}-{value[9:]}"
        elif len(value) == 14:  # CNPJ
            return f"{value[:2]}.{value[2:5]}.{value[5:8]}/{value[8:12]}-{value[12:]}"
    return value  # Retorna o valor original se não for CPF nem CNPJ válido
