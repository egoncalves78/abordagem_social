# cadastro/templatetags/group_tags.py
from django import template
from django.contrib.auth.models import Group

register = template.Library()

@register.filter(name='has_group')
def has_group(user, group_name):
    """
    Verifica se o usuário pertence a um grupo específico.
    Retorna True se o usuário estiver no grupo, False caso contrário.

    Uso no template:
        {% if user|has_group:"Administradores" %}
            <p>Conteúdo para administradores</p>
        {% endif %}

    Melhorias:
    - Retorna False se o usuário for None ou não estiver autenticado.
    - Suporta múltiplos grupos separados por vírgula.
    """
    if not user or not hasattr(user, "groups"):
        return False

    if ',' in group_name:
        # Permite verificar múltiplos grupos: retorna True se estiver em qualquer um
        groups = [name.strip() for name in group_name.split(',')]
        return user.groups.filter(name__in=groups).exists()

    return user.groups.filter(name=group_name).exists()
