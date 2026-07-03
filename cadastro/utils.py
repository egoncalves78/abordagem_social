# utils.py
import os
import logging
from urllib.parse import urlparse
from django.http import HttpResponse
from django.template.loader import get_template
from django.contrib.staticfiles.finders import find
from django.conf import settings
from xhtml2pdf import pisa

logger = logging.getLogger(__name__)

# -------------------------------
# CONSTANTES
# -------------------------------
CIDADES_MAP = {
    'sarandi': 'Sarandi',
    'maringa': 'Maringá',
    'maringá': 'Maringá',
    'paicandu': 'Paicandu',
    'mandaguari': 'Mandaguari',
    'mandaguaçu': 'Mandaguaçu',
    'astorga': 'Astorga',
    'rolândia': 'Rolândia',
    'apon': 'Apon',
    # Adicione outras cidades da região conforme necessário
}

# -------------------------------
# FUNÇÃO DE NORMALIZAÇÃO DE CIDADE
# -------------------------------
def normalizar_cidade(nome_cidade, default="Outra"):
    """
    Normaliza o nome da cidade para comparação e exibição padronizada.
    
    Args:
        nome_cidade (str): Nome da cidade a ser normalizada
        default (str): Valor padrão se a cidade não for reconhecida
    
    Returns:
        str: Nome normalizado da cidade ou valor padrão
    """
    if not nome_cidade or not isinstance(nome_cidade, str):
        return default
    
    # Remove espaços extras e converte para minúsculo
    cidade_limpa = nome_cidade.strip().lower()
    
    # Remove acentos para comparação mais precisa
    cidade_sem_acento = _remover_acentos(cidade_limpa)
    
    # Busca no mapa de cidades
    for chave, valor in CIDADES_MAP.items():
        # Verifica se a chave está contida no nome da cidade
        # ou se o nome da cidade está contido na chave
        if chave in cidade_sem_acento or cidade_sem_acento in chave:
            return valor
    
    # Se não encontrou, retorna o valor padrão
    return default


def _remover_acentos(texto):
    """
    Remove acentos de uma string para comparação.
    """
    import unicodedata
    if not texto:
        return texto
    
    # Normaliza para forma NFD e remove caracteres de acentuação
    texto_normalizado = unicodedata.normalize('NFD', texto)
    return ''.join(c for c in texto_normalizado if unicodedata.category(c) != 'Mn')


def obter_lista_cidades():
    """
    Retorna a lista de cidades disponíveis para uso em formulários.
    
    Returns:
        list: Lista de tuplas (valor, label) para campos de escolha
    """
    cidades_unicas = list(set(CIDADES_MAP.values()))
    cidades_unicas.sort()
    return [(cidade, cidade) for cidade in cidades_unicas] + [('Outra', 'Outra')]


# -------------------------------
# FUNÇÃO DE GERAÇÃO DE PDF (MELHORADA)
# -------------------------------
def gerar_pdf_xhtml2pdf(template_src, context_dict, filename, inline=False, extra_context=None):
    """
    Gera PDF usando xhtml2pdf com melhor tratamento de erros e recursos.
    
    Args:
        template_src (str): Caminho do template HTML
        context_dict (dict): Contexto do template
        filename (str): Nome do arquivo PDF
        inline (bool): Se True, exibe no navegador; se False, força download
        extra_context (dict): Contexto adicional para o template
    
    Returns:
        HttpResponse: Resposta com o PDF ou mensagem de erro
    """
    try:
        # Prepara o contexto completo
        context = _preparar_contexto_pdf(context_dict, extra_context)
        
        # Renderiza o template
        template = get_template(template_src)
        html = template.render(context)
        
        # Cria resposta HTTP
        response = HttpResponse(content_type='application/pdf')
        disposition = 'inline' if inline else 'attachment'
        response['Content-Disposition'] = f'{disposition}; filename="{filename}"'
        response['Content-Length'] = len(html.encode('utf-8'))
        
        # Gera o PDF
        pisa_status = pisa.CreatePDF(
            html,
            dest=response,
            encoding='UTF-8',
            link_callback=_link_callback
        )
        
        if pisa_status.err:
            logger.error(f"Erro ao gerar PDF {filename}: {pisa_status.err}")
            return _erro_pdf_response(f'Erro ao gerar PDF: {pisa_status.err}', status=500)
        
        logger.info(f"PDF gerado com sucesso: {filename}")
        return response
        
    except Exception as e:
        logger.exception(f"Exceção ao gerar PDF {filename}: {e}")
        return _erro_pdf_response(f'Erro ao gerar PDF: {str(e)}', status=500)


def _preparar_contexto_pdf(context_dict, extra_context=None):
    """
    Prepara o contexto do PDF com informações adicionais úteis.
    """
    context = context_dict.copy() if context_dict else {}
    
    # Adiciona URLs absolutas se disponíveis
    if hasattr(settings, 'SITE_URL'):
        context['SITE_URL'] = settings.SITE_URL
    else:
        context['SITE_URL'] = 'http://localhost:8000'
    
    context['STATIC_URL'] = settings.STATIC_URL
    context['MEDIA_URL'] = settings.MEDIA_URL
    
    # Adiciona data e hora atuais
    from django.utils import timezone
    context['data_hora_atual'] = timezone.localtime(timezone.now())
    context['data_atual'] = context['data_hora_atual'].date()
    
    # Adiciona CSS padrão para PDF
    context['PDF_CSS'] = _get_default_pdf_css()
    
    # Mescla contexto adicional
    if extra_context:
        context.update(extra_context)
    
    return context


def _get_default_pdf_css():
    """
    Retorna CSS padrão para PDFs.
    """
    return """
    @page {
        size: A4;
        margin: 2cm 2cm 2cm 2cm;
        
        @frame footer {
            -pdf-frame-content: footerContent;
            bottom: 1cm;
            margin-left: 2cm;
            margin-right: 2cm;
            height: 1cm;
        }
    }
    
    body {
        font-family: "DejaVu Sans", "Helvetica", "Arial", sans-serif;
        font-size: 10pt;
        color: #333;
        line-height: 1.6;
    }
    
    h1 { font-size: 18pt; color: #1a1a1a; border-bottom: 2px solid #ddd; padding-bottom: 8px; }
    h2 { font-size: 14pt; color: #1a1a1a; margin-top: 16px; }
    h3 { font-size: 12pt; color: #1a1a1a; margin-top: 12px; }
    
    table {
        width: 100%;
        border-collapse: collapse;
        margin: 12px 0;
    }
    
    th, td {
        border: 1px solid #ccc;
        padding: 6px 8px;
        text-align: left;
        vertical-align: top;
    }
    
    th {
        background-color: #f0f0f0;
        font-weight: bold;
    }
    
    .text-center { text-align: center; }
    .text-right { text-align: right; }
    .text-left { text-align: left; }
    
    .header { font-size: 14pt; font-weight: bold; text-align: center; }
    .footer { font-size: 8pt; color: #666; text-align: center; }
    .small { font-size: 8pt; }
    .highlight { background-color: #ffffcc; }
    """


def _link_callback(uri, rel):
    """
    Callback para converter URIs em caminhos absolutos.
    Suporta URLs externas (http/https) e arquivos locais.
    """
    try:
        # Se for URL externa, retorna a própria URI
        if uri.startswith(('http://', 'https://')):
            return uri
        
        # Remove parâmetros de query e fragmentos
        parsed = urlparse(uri)
        clean_uri = parsed.path
        
        # Tenta encontrar o arquivo
        path = _encontrar_arquivo(clean_uri)
        if path and os.path.isfile(path):
            return path
        
        # Fallback: tenta encontrar com o nome original
        if clean_uri.startswith('/'):
            clean_uri = clean_uri[1:]
        
        for base_dir in [settings.STATIC_ROOT, settings.MEDIA_ROOT]:
            if base_dir:
                test_path = os.path.join(base_dir, clean_uri)
                if os.path.isfile(test_path):
                    return test_path
        
        logger.warning(f"Arquivo não encontrado para PDF: {uri}")
        return uri
        
    except Exception as e:
        logger.exception(f"Erro no link_callback para {uri}: {e}")
        return uri


def _encontrar_arquivo(uri):
    """
    Tenta encontrar um arquivo usando o finder do Django.
    """
    try:
        # Tenta achar via static finder
        if uri.startswith(settings.STATIC_URL):
            rel_path = uri.replace(settings.STATIC_URL, '', 1)
            found = find(rel_path)
            if found:
                return found
        
        # Tenta achar via media
        if uri.startswith(settings.MEDIA_URL):
            rel_path = uri.replace(settings.MEDIA_URL, '', 1)
            media_path = os.path.join(settings.MEDIA_ROOT, rel_path)
            if os.path.isfile(media_path):
                return media_path
        
        return None
    except Exception:
        return None


def _erro_pdf_response(mensagem, status=500):
    """
    Retorna uma resposta de erro amigável.
    """
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Erro ao Gerar PDF</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; }}
            .error {{ 
                color: #721c24; 
                background: #f8d7da; 
                padding: 20px; 
                border-radius: 5px;
                border: 1px solid #f5c6cb;
                margin: 20px 0;
            }}
            .button {{
                background: #007bff;
                color: white;
                padding: 10px 20px;
                text-decoration: none;
                border-radius: 5px;
                display: inline-block;
            }}
            .button:hover {{ background: #0056b3; }}
        </style>
    </head>
    <body>
        <h1>Erro ao Gerar PDF</h1>
        <div class="error">{mensagem}</div>
        <p>
            <a href="javascript:history.back()" class="button">Voltar</a>
        </p>
    </body>
    </html>
    """
    return HttpResponse(html, status=status)


# -------------------------------
# FUNÇÃO PARA GERAR PDF A PARTIR DE QUERYSET
# -------------------------------
def gerar_pdf_queryset(template_src, queryset, filename, request=None, 
                       contexto_adicional=None, inline=False, campo_data='data_criacao'):
    """
    Gera um PDF a partir de um queryset com suporte a filtros de data.
    
    Args:
        template_src: Caminho do template
        queryset: Queryset a ser renderizado
        filename: Nome do arquivo PDF
        request: Objeto request (opcional)
        contexto_adicional: Contexto extra (opcional)
        inline: Exibir no navegador ou download
        campo_data: Nome do campo de data para filtro
    
    Returns:
        HttpResponse: PDF gerado
    """
    try:
        # Aplica filtros de data se houver request
        data_inicio = None
        data_fim = None
        
        if request:
            data_inicio = request.GET.get('data_inicio')
            data_fim = request.GET.get('data_fim')
            
            if data_inicio:
                try:
                    from dateutil.parser import parse
                    data_inicio = parse(data_inicio).date()
                    queryset = queryset.filter(**{f'{campo_data}__gte': data_inicio})
                except:
                    pass
            
            if data_fim:
                try:
                    from dateutil.parser import parse
                    data_fim = parse(data_fim).date()
                    queryset = queryset.filter(**{f'{campo_data}__lte': data_fim})
                except:
                    pass
        
        # Prepara o contexto
        context = {
            'object_list': queryset,
            'total_registros': queryset.count(),
            'data_inicio': data_inicio,
            'data_fim': data_fim,
        }
        
        if contexto_adicional:
            context.update(contexto_adicional)
        
        # Gera o PDF
        return gerar_pdf_xhtml2pdf(template_src, context, filename, inline)
        
    except Exception as e:
        logger.exception(f"Erro ao gerar PDF a partir de queryset: {e}")
        return _erro_pdf_response(f'Erro ao gerar relatório: {str(e)}')


# -------------------------------
# FUNÇÃO PARA FORMATAR DATA
# -------------------------------
def formatar_data(data, formato="%d/%m/%Y"):
    """
    Formata uma data para exibição.
    
    Args:
        data: Objeto date ou datetime
        formato (str): Formato de saída
    
    Returns:
        str: Data formatada ou string vazia
    """
    if not data:
        return ""
    
    try:
        if hasattr(data, 'strftime'):
            return data.strftime(formato)
        return str(data)
    except Exception:
        return str(data)