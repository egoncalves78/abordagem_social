from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """
    Retorna o valor de uma chave em um dicionário.
    Retorna 0 por padrão se a chave não existir ou se o objeto não for um dicionário.

    Uso no template:
        {{ my_dict|get_item:"minha_chave" }}
    """
    try:
        # Se for lista/tupla de chaves separadas por vírgula, pega a primeira existente
        if isinstance(key, str) and ',' in key:
            for k in key.split(','):
                k = k.strip()
                if k in dictionary:
                    return dictionary[k]
            return 0
        # Caso padrão
        return dictionary.get(key, 0)
    except (AttributeError, TypeError):
        return 0  # Retorna 0 se não for um dicionário
