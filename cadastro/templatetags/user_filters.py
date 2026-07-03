from django import template

register = template.Library()

@register.filter(name='has_group')
def has_group(user, group_names):
    """
    Verifica se o usuário pertence a um ou mais grupos.

    Uso no template:
        {% if user|has_group:"Admin" %}
            <p>Conteúdo para admins</p>
        {% endif %}

        {% if user|has_group:"Admin,Moderador" %}
            <p>Conteúdo para admins ou moderadores</p>
        {% endif %}
    """
    if not user or not hasattr(user, "groups"):
        return False

    # Suporta múltiplos grupos separados por vírgula
    groups = [name.strip() for name in group_names.split(',')]
    return user.groups.filter(name__in=groups).exists()
