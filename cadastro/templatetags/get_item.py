from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key, default=0):
    """
    Retorna o valor de uma chave em um dicionário.
    Se a chave não existir ou se o objeto não for um dicionário, retorna o valor padrão (default).

    Uso no template:
        {{ my_dict|get_item:"minha_chave" }}
        {{ my_dict|get_item:"minha_chave"|default_if_none:10 }}
    """
    try:
        return dictionary.get(key, default)
    except (AttributeError, TypeError):
        return default
