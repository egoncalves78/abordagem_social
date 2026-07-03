from django import template

register = template.Library()

@register.filter
def index(sequence, position):
    """
    Retorna o item de uma sequência na posição indicada.
    Aceita posições negativas e retorna '' caso a posição seja inválida ou a sequência não seja indexável.
    
    Uso no template:
        {{ lista|index:0 }}
        {{ lista|index:-1 }}
    """
    try:
        pos = int(position)
        return sequence[pos]
    except (IndexError, TypeError, ValueError):
        return ''  # Retorna vazio se houver problema

@register.filter(name='add_class')
def add_class(field, css_classes):
    """
    Adiciona uma ou mais classes CSS a um campo de formulário.
    Permite múltiplas classes separadas por espaço.

    Uso no template:
        {{ form.campo|add_class:"form-control" }}
        {{ form.campo|add_class:"form-control rounded mb-2" }}
    """
    if hasattr(field, 'field'):
        existing_classes = field.field.widget.attrs.get('class', '')
        combined_classes = f"{existing_classes} {css_classes}".strip()
        return field.as_widget(attrs={"class": combined_classes})
    return field  # Retorna o campo original se não for um campo de formulário
