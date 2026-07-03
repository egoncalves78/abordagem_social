# myapp/templatetags/idade_filter.py
from django import template
from datetime import date, datetime

register = template.Library()

@register.filter
def idade(value):
    """
    Calcula a idade com base em uma data de nascimento.
    
    Aceita:
    - datetime.date
    - datetime.datetime
    - strings no formato 'YYYY-MM-DD'
    
    Retorna:
    - idade como inteiro
    - None se o valor for inválido ou ausente

    Uso no template:
        {{ user.data_nascimento|idade }}
    """
    if not value:
        return None

    # Converter string para date
    if isinstance(value, str):
        try:
            value = datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            return None

    # Garantir que seja um objeto date
    if not isinstance(value, date):
        return None

    today = date.today()
    age = today.year - value.year - ((today.month, today.day) < (value.month, value.day))
    return age
