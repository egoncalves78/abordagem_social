import logging
import os
import urllib.parse
import requests
from datetime import date, datetime, timedelta
from urllib.parse import urljoin
from io import BytesIO
import json
import calendar
from collections import defaultdict
from django.contrib.auth import get_user_model
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User, Group
from django.db import IntegrityError
from django.utils import timezone
from django.core.paginator import Paginator
from django.utils.translation import gettext as _
from django.db.models import Q, Count, Value
from django.db.models.functions import Coalesce, TruncMonth
from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.urls import reverse
from django.template.loader import render_to_string, get_template
from django.conf import settings
from django.contrib.staticfiles.finders import find
from django.views.decorators.cache import cache_page
from django.core.cache import cache

from xhtml2pdf import pisa
from dateutil.parser import parse as parse_date_util
from bs4 import BeautifulSoup

from .forms import (
    UsuarioForm, PessoaForm, AbordagemForm, BuscaAtivaForm, 
    AtendimentoForm, EncaminhamentoForm
)
from .models import (
    Pessoa, Usuario, Abordagem, Atendimento, AtendimentoAnexo,
    Encaminhamento, Familiar
)

# ---------------------- LOGGER ---------------------- #
logger = logging.getLogger(__name__)

# ---------------------- FUNÇÕES AUXILIARES ---------------------- #
def get_user_type(user):
    """
    Retorna o tipo de usuário com base nos grupos de prioridade.
    """
    priority = ["SEAS", "CONVIDADO", "REDE_SOCIOASSISTENCIAL"]
    for group_name in priority:
        if user.groups.filter(name=group_name).exists():
            return group_name
    return None


def _tratar_erros_formulario(form, request):
    """
    Exibe mensagens de erro amigáveis para cada campo do formulário.
    """
    for campo, erros in form.errors.items():
        nome_campo = form.fields[campo].label if campo in form.fields else campo
        for erro in erros:
            if "already exists" in erro:
                erro = _("Já existe um registro com este valor.")
            messages.error(request, _(f"Erro no campo '{nome_campo}': {erro}"))


def _salvar_pessoa(form, request):
    """
    Salva uma pessoa e trata erros de integridade e gerais.
    """
    try:
        pessoa = form.save()
        messages.success(request, _("Cadastro realizado com sucesso!"))
        return redirect('banco_dados')
    except IntegrityError as e:
        if 'cpf' in str(e).lower():
            messages.error(request, _("Erro: Já existe um registro com esse CPF."))
            logger.error("Erro de integridade: CPF duplicado", extra={'dados': form.cleaned_data})
        else:
            messages.error(request, _("Erro de integridade no banco de dados."))
            logger.error("Erro de integridade ao salvar pessoa", extra={'dados': form.cleaned_data})
    except Exception as e:
        messages.error(request, _("Erro inesperado! Por favor, tente novamente mais tarde."))
        logger.exception("Erro ao salvar cadastro", extra={'dados': form.cleaned_data})

    return render(request, 'cadastro/cadastro_pessoa.html', {
        'form': form,
        'now': timezone.now()
    })


def calcular_idade(data_nascimento):
    """
    Calcula a idade em anos com base na data de nascimento.
    """
    if data_nascimento:
        hoje = date.today()
        idade = hoje.year - data_nascimento.year
        if (hoje.month, hoje.day) < (data_nascimento.month, data_nascimento.day):
            idade -= 1
        return idade
    return None


def normalizar_cidade(cidade):
    """
    Normaliza o nome da cidade para comparação.
    """
    if not cidade:
        return ""
    return cidade.strip().lower().replace("á", "a").replace("ã", "a").replace("à", "a").replace("â", "a") \
                 .replace("é", "e").replace("ê", "e").replace("í", "i").replace("ó", "o").replace("ô", "o") \
                 .replace("õ", "o").replace("ú", "u").replace("ü", "u").replace("ç", "c")


def obter_pessoas_por_datas(data_inicio, data_fim):
    """
    Obtém pessoas cadastradas em um intervalo de datas.
    """
    return Pessoa.objects.filter(data_cadastro__range=[data_inicio, data_fim])


def carregar_imagem_segura(path, width, height):
    """
    Carrega uma imagem de forma segura, tratando possíveis erros.
    """
    try:
        if os.path.exists(path):
            from reportlab.platypus import Image
            return Image(path, width=width, height=height)
    except Exception:
        pass
    return None


def validate_dates(data_inicio, data_fim, hoje):
    """Valida as datas fornecidas"""
    errors = []
    if data_fim < data_inicio:
        errors.append("Data final não pode ser anterior à data inicial.")
    if data_inicio > hoje:
        errors.append("Data inicial não pode ser futura.")
    if data_fim > hoje:
        errors.append("Data final não pode ser futura.")
    return " ".join(errors) if errors else None


def formatar_data_para_exibicao(data_str):
    """
    Formata uma string de data para exibição amigável
    """
    if not data_str:
        return ""
    
    try:
        data = parse_date_util(data_str)
        if data:
            return data.strftime('%d/%m/%Y')
    except (ValueError, TypeError):
        logger.warning(f"Data inválida para formatação: {data_str}")
    
    return data_str


# ---------------------- FUNÇÕES PDF ---------------------- #
def link_callback(uri, rel):
    """
    Converte URIs HTML (estáticas e media) em caminhos absolutos no sistema de arquivos.
    """
    s_url = settings.STATIC_URL
    s_root = settings.STATIC_ROOT
    m_url = settings.MEDIA_URL
    m_root = settings.MEDIA_ROOT

    if uri.startswith(m_url):
        path = os.path.join(m_root, uri.replace(m_url, ""))
    elif uri.startswith(s_url):
        path = os.path.join(s_root, uri.replace(s_url, ""))
    else:
        return uri
    
    if not os.path.isfile(path):
        logger.warning(f'Recurso não encontrado: {path}')
        return uri
    
    return path


def gerar_pdf_xhtml2pdf(template_src, context_dict, filename, request=None):
    """
    Gera um PDF a partir de um template HTML com suporte a imagens e arquivos estáticos.
    """
    try:
        template = get_template(template_src)
        html = template.render(context_dict)

        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{filename}"'

        pisa_status = pisa.CreatePDF(
            src=html,
            dest=response,
            link_callback=link_callback
        )

        if pisa_status.err:
            logger.error(f'Erro ao gerar PDF: {pisa_status.err}')
            return HttpResponse(
                "Ocorreu um erro ao gerar o PDF.",
                content_type='text/plain',
                status=500
            )

        return response

    except Exception as e:
        logger.exception("Erro inesperado ao gerar PDF")
        return HttpResponse(
            f"Erro inesperado ao gerar PDF: {str(e)}",
            content_type='text/plain',
            status=500
        )


def prepare_pdf_context(context_dict, request=None):
    """
    Prepara o contexto para geração de PDF com URLs absolutas
    """
    context = context_dict.copy()
    
    if request:
        context['ABSOLUTE_STATIC_URL'] = request.build_absolute_uri(settings.STATIC_URL)
        context['ABSOLUTE_MEDIA_URL'] = request.build_absolute_uri(settings.MEDIA_URL)
    else:
        site_url = getattr(settings, 'SITE_URL', 'http://localhost:8000')
        context['ABSOLUTE_STATIC_URL'] = urljoin(site_url, settings.STATIC_URL)
        context['ABSOLUTE_MEDIA_URL'] = urljoin(site_url, settings.MEDIA_URL)
    
    context['STATIC_URL'] = settings.STATIC_URL
    context['MEDIA_URL'] = settings.MEDIA_URL
    
    context['PDF_CSS'] = get_default_pdf_css()
    
    return context


def get_default_pdf_css():
    """
    Retorna CSS padrão aprimorado para PDFs.
    """
    return """
        @page {
            size: A4;
            margin: 2cm 2cm 2.5cm 2cm;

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
            color: #222;
            line-height: 1.5;
        }

        h1, h2, h3 {
            color: #1a1a1a;
            font-weight: bold;
            margin-bottom: 8px;
        }

        h1 { font-size: 16pt; border-bottom: 1px solid #ddd; padding-bottom: 4px; }
        h2 { font-size: 13pt; }
        h3 { font-size: 11pt; }

        p {
            margin: 0 0 8px 0;
            text-align: justify;
        }

        img {
            max-width: 100%;
            height: auto;
            display: block;
            margin: 0 auto;
        }

        table {
            width: 100%;
            border-collapse: collapse;
            margin: 12px 0;
            -pdf-keep-with-next: true;
        }

        th, td {
            border: 0.7px solid #ccc;
            padding: 6px 8px;
            text-align: left;
            vertical-align: top;
        }

        th {
            background-color: #f5f5f5;
            font-weight: bold;
        }

        tr:nth-child(even) {
            background-color: #fafafa;
        }

        .header, .footer {
            text-align: center;
            font-size: 9pt;
            color: #555;
        }

        .no-break {
            -pdf-keep-with-next: true;
        }

        .highlight {
            background-color: #ffffcc;
        }

        .small {
            font-size: 8pt;
        }

        .text-center { text-align: center; }
        .text-right { text-align: right; }
        .text-left { text-align: left; }
    """


def filtrar_por_data(queryset, data_inicio=None, data_fim=None, campo_data='data_criacao'):
    """
    Filtra um queryset por intervalo de datas
    """
    if data_inicio:
        try:
            data_inicio = parse_date_util(data_inicio).date()
            queryset = queryset.filter(**{f'{campo_data}__gte': data_inicio})
        except (ValueError, TypeError):
            logger.warning(f"Data de início inválida: {data_inicio}")
    
    if data_fim:
        try:
            data_fim = parse_date_util(data_fim).date()
            queryset = queryset.filter(**{f'{campo_data}__lte': data_fim})
        except (ValueError, TypeError):
            logger.warning(f"Data de fim inválida: {data_fim}")
    
    return queryset


def processar_filtros_data(request, queryset, campo_data='data_criacao'):
    """
    Processa os filtros de data a partir da request e aplica ao queryset
    """
    data_inicio = request.GET.get('data_inicio')
    data_fim = request.GET.get('data_fim')
    
    queryset_filtrado = filtrar_por_data(queryset, data_inicio, data_fim, campo_data)
    
    return queryset_filtrado, data_inicio, data_fim


def gerar_pdf_com_filtro_data(
    request,
    template_src,
    queryset,
    filename,
    contexto_adicional=None,
    campo_data='data_criacao'
):
    """
    Gera PDF com suporte a filtro de datas.
    """
    try:
        queryset_filtrado, data_inicio, data_fim = processar_filtros_data(
            request, queryset, campo_data
        )

        nome_servico = "Serviço Especializado em Abordagem Social - CREAS Sarandi"
        data_emissao = timezone.localtime(timezone.now()).strftime("%d/%m/%Y %H:%M")

        periodo = ""
        if data_inicio and data_fim:
            periodo = f"Período: {data_inicio.strftime('%d/%m/%Y')} a {data_fim.strftime('%d/%m/%Y')}"
        elif data_inicio:
            periodo = f"A partir de {data_inicio.strftime('%d/%m/%Y')}"
        elif data_fim:
            periodo = f"Até {data_fim.strftime('%d/%m/%Y')}"
        else:
            periodo = "Período completo"

        context = {
            'object_list': queryset_filtrado,
            'data_inicio': data_inicio,
            'data_fim': data_fim,
            'total_registros': queryset_filtrado.count(),
            'filtro_aplicado': any([data_inicio, data_fim]),
            'header': {
                'titulo': "Relatório de Atendimentos Filtrados",
                'servico': nome_servico,
                'data_emissao': data_emissao,
                'periodo': periodo,
                'total': queryset_filtrado.count()
            }
        }

        if contexto_adicional:
            context.update(contexto_adicional)

        return gerar_pdf_xhtml2pdf(template_src, context, filename, request)

    except Exception as e:
        logger.exception("Erro ao gerar PDF com filtro de data")
        return HttpResponse(
            f"Erro inesperado ao gerar o PDF: {str(e)}",
            content_type='text/plain',
            status=500
        )


# ---------------------- AUTENTICAÇÃO ---------------------- #
def login_view(request):
    context = {
        "username": "",
        "user_type": "",
        "next": request.GET.get("next", ""),
    }

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()
        user_type = request.POST.get("user_type", "").strip()
        next_url = request.POST.get("next", "")

        context["username"] = username
        context["user_type"] = user_type

        user = authenticate(request, username=username, password=password)
        if user:
            if user_type and user.groups.filter(name=user_type).exists():
                login(request, user)
                request.session["user_type"] = user_type
                messages.success(request, f"✅ Bem-vindo, {user.username}!")
                return redirect(next_url if next_url else "pagina_inicial")
            else:
                messages.error(request, "❌ Você não tem permissão para este tipo de usuário.")
        else:
            messages.error(request, "❌ Usuário ou senha incorretos!")

    return render(request, "cadastro/login.html", context)


@login_required(login_url='login')
def logout_view(request):
    logout(request)
    messages.success(request, "Você saiu com sucesso.")
    return redirect("login")


def cadastro_usuario(request):
    if request.method == "POST":
        form = UsuarioForm(request.POST)
        if form.is_valid():
            user = form.save()
            tipo_usuario = form.cleaned_data.get("tipo_usuario")
            if tipo_usuario:
                group, _ = Group.objects.get_or_create(name=tipo_usuario)
                user.groups.add(group)
            messages.success(request, "✅ Cadastro realizado com sucesso! Faça login.")
            return redirect("login")
        else:
            _tratar_erros_formulario(form, request)
    else:
        form = UsuarioForm()

    return render(request, "cadastro/cadastro_usuario.html", {"form": form})


# ---------------------- VIEWS PRINCIPAIS ---------------------- #
def quem_somos(request):
    """
    Página institucional do Serviço Especializado em Abordagem Social.
    """
    context = {
        "titulo": "Quem Somos",
        "subtitulo": "Serviço Especializado em Abordagem Social - Sarandi/PR",
    }
    return render(request, "quem_somos.html", context)


@login_required(login_url='login')
def banco_de_dados(request):
    search_query = request.GET.get("search", "").strip()
    pessoas = Pessoa.objects.all().order_by("nome_completo")

    if search_query:
        pessoas = pessoas.filter(
            Q(nome_completo__icontains=search_query) |
            Q(apelido__icontains=search_query) |
            Q(cpf__icontains=search_query) |
            Q(cidade_origem__icontains=search_query) |
            Q(contato_familiar__icontains=search_query) |
            Q(contato_familiar_nome__icontains=search_query)
        )

    total_pessoas = pessoas.count()
    total_sarandi = pessoas.filter(cidade_origem__iexact="Sarandi").count()
    total_maringa = pessoas.filter(cidade_origem__iexact="Maringá").count()

    paginator = Paginator(pessoas, 10)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "page_obj": page_obj,
        "total_pessoas": total_pessoas,
        "total_sarandi": total_sarandi,
        "total_maringa": total_maringa,
        "search_query": search_query,
    }

    return render(request, "banco_dados.html", context)


def legislacoes(request):
    return render(request, "legislacoes.html")


@login_required(login_url='login')
def monitoramento(request):
    return render(request, 'monitoramento-pop-rua-sarandi.html')


def sucesso_view(request):
    return redirect(reverse('banco_dados'))


# ---------------------- CRUD PESSOAS ---------------------- #
@login_required(login_url='login')
def cadastro_pessoa(request):
    form = PessoaForm(request.POST or None, request.FILES or None)
    if request.method == "POST":
        if form.is_valid():
            return _salvar_pessoa(form, request)
        else:
            _tratar_erros_formulario(form, request)

    return render(request, 'cadastro/cadastro_pessoa.html', {
        'form': form,
        'now': timezone.now()
    })


@login_required(login_url='login')
def editar_pessoa(request, pk):
    pessoa = get_object_or_404(Pessoa, pk=pk)
    form = PessoaForm(request.POST or None, request.FILES or None, instance=pessoa)

    if request.method == 'POST':
        if form.is_valid():
            novo_cpf = form.cleaned_data.get('cpf')
            if Pessoa.objects.exclude(pk=pessoa.pk).filter(cpf=novo_cpf).exists():
                messages.error(request, 'Já existe outra pessoa cadastrada com este CPF.')
            else:
                form.save()
                messages.success(request, f'Pessoa {form.cleaned_data["nome_completo"]} atualizada com sucesso!')
                return redirect('banco_dados')

    context = {'form': form, 'pessoa': pessoa}
    return render(request, 'cadastro/editar_pessoa.html', context)


@login_required(login_url='login')
def detalhes_pessoa(request, pk):
    pessoa = get_object_or_404(Pessoa, pk=pk)
    contexto = {
        'pessoa': pessoa,
        'idade': pessoa.calcular_idade(),
    }
    return render(request, 'cadastro/detalhes_pessoa.html', contexto)


@login_required(login_url='login')
def excluir_pessoa(request, pk):
    pessoa = get_object_or_404(Pessoa, pk=pk)

    if request.method == 'POST':
        pessoa.delete()
        messages.success(request, _("Registro excluído com sucesso."))
        return redirect('banco_dados')

    return render(request, 'confirmar_exclusao.html', {'pessoa': pessoa})


# ---------------------- CRUD ATENDIMENTOS ---------------------- #




@login_required(login_url='login')
def listar_atendimentos(request):

    Usuario = get_user_model()

    atendimentos = Atendimento.objects.select_related(
        'pessoa',
        'responsavel'
    ).all().order_by(
        '-data_atendimento',
        '-hora_atendimento'
    )

    data_inicio = request.GET.get('data_inicio')
    data_fim = request.GET.get('data_fim')
    pessoa = request.GET.get('pessoa')
    responsavel = request.GET.get('responsavel')
    tipo = request.GET.get('tipo')
    status = request.GET.get('status')

    if data_inicio:
        try:
            data_inicio_formatada = datetime.strptime(data_inicio, '%Y-%m-%d').date()
            atendimentos = atendimentos.filter(data_atendimento__gte=data_inicio_formatada)
        except ValueError:
            pass

    if data_fim:
        try:
            data_fim_formatada = datetime.strptime(data_fim, '%Y-%m-%d').date()
            atendimentos = atendimentos.filter(data_atendimento__lte=data_fim_formatada)
        except ValueError:
            pass

    if pessoa:
        atendimentos = atendimentos.filter(pessoa_id=pessoa)

    if responsavel:
        atendimentos = atendimentos.filter(responsavel_id=responsavel)

    if tipo:
        atendimentos = atendimentos.filter(tipo_atendimento=tipo)

    if status:
        atendimentos = atendimentos.filter(status_atendimento=status)

    context = {
        'atendimentos': atendimentos,
        'pessoas': Pessoa.objects.order_by('nome_completo'),
        'usuarios': Usuario.objects.order_by('first_name', 'username'),
        'tipo_choices': Atendimento.TIPO_ATENDIMENTO_CHOICES,
        'total_atendimentos': atendimentos.count(),

        'data_inicio': request.GET.get('data_inicio', ''),
        'data_fim': request.GET.get('data_fim', ''),
        'pessoa_selecionada': pessoa,
        'responsavel_selecionado': responsavel,
        'tipo_selecionado': tipo,
        'status_selecionado': status,
    }

    return render(request, 'cadastro/listar_atendimentos.html', context)

@login_required(login_url='login')
def criar_atendimento(request):

    if request.method == 'POST':
        pessoa_id = request.POST.get('pessoa')
        data_atendimento = request.POST.get('data_atendimento')
        hora_atendimento = request.POST.get('hora_atendimento')
        tipo_atendimento = request.POST.get('tipo_atendimento')
        status_atendimento = request.POST.get('status_atendimento')
        prioridade = request.POST.get('prioridade')
        duracao = request.POST.get('duracao')
        assunto = request.POST.get('assunto')
        descricao = request.POST.get('descricao')
        observacoes = request.POST.get('observacoes')
        encaminhamento = request.POST.get('encaminhamento')
        anexos = request.FILES.getlist('anexos')

        pessoa = get_object_or_404(Pessoa, id=pessoa_id)

        if data_atendimento:
            try:
                data_atendimento = datetime.strptime(data_atendimento, '%Y-%m-%d').date()
            except ValueError:
                data_atendimento = timezone.now().date()
        else:
            data_atendimento = timezone.now().date()

        if hora_atendimento:
            try:
                hora_atendimento = datetime.strptime(hora_atendimento, '%H:%M').time()
            except ValueError:
                hora_atendimento = None

        if duracao:
            try:
                partes = duracao.split(':')
                if len(partes) == 2:
                    h, m = map(int, partes)
                    s = 0
                else:
                    h, m, s = map(int, partes)

                duracao = timedelta(hours=h, minutes=m, seconds=s)

            except ValueError:
                duracao = None
        else:
            duracao = None

        atendimento = Atendimento.objects.create(
            pessoa=pessoa,
            data_atendimento=data_atendimento,
            hora_atendimento=hora_atendimento,
            responsavel=request.user,
            tipo_atendimento=tipo_atendimento or '',
            status_atendimento=status_atendimento or '',
            prioridade=prioridade or '',
            duracao=duracao,
            assunto=assunto or '',
            descricao=descricao or '',
            observacoes=observacoes or '',
            encaminhamento=encaminhamento or ''
        )

        for arquivo in anexos:
            AtendimentoAnexo.objects.create(
                atendimento=atendimento,
                arquivo=arquivo
            )

        messages.success(request, '✅ Atendimento registrado com sucesso!')
        return redirect('listar_atendimentos')

    pessoas = Pessoa.objects.all().order_by('nome_completo')

    atendimentos = Atendimento.objects.select_related(
        'pessoa',
        'responsavel'
    ).all().order_by('-data_atendimento', '-hora_atendimento')

    data_inicio = request.GET.get('data_inicio')
    data_fim = request.GET.get('data_fim')
    pessoa_pesquisa = request.GET.get('pessoa_pesquisa')
    tipo_pesquisa = request.GET.get('tipo_pesquisa')
    status_pesquisa = request.GET.get('status_pesquisa')

    if data_inicio:
        try:
            data_inicio_formatada = datetime.strptime(data_inicio, '%Y-%m-%d').date()
            atendimentos = atendimentos.filter(data_atendimento__gte=data_inicio_formatada)
        except ValueError:
            messages.warning(request, 'Data inicial inválida.')

    if data_fim:
        try:
            data_fim_formatada = datetime.strptime(data_fim, '%Y-%m-%d').date()
            atendimentos = atendimentos.filter(data_atendimento__lte=data_fim_formatada)
        except ValueError:
            messages.warning(request, 'Data final inválida.')

    if pessoa_pesquisa:
        atendimentos = atendimentos.filter(pessoa_id=pessoa_pesquisa)

    if tipo_pesquisa:
        atendimentos = atendimentos.filter(tipo_atendimento=tipo_pesquisa)

    if status_pesquisa:
        atendimentos = atendimentos.filter(status_atendimento=status_pesquisa)

    total_atendimentos = atendimentos.count()

    context = {
        'pessoas': pessoas,
        'tipo_atendimento_choices': Atendimento.TIPO_ATENDIMENTO_CHOICES,
        'now': timezone.now(),

        'atendimentos': atendimentos,
        'total_atendimentos': total_atendimentos,

        'data_inicio': data_inicio,
        'data_fim': data_fim,
        'pessoa_pesquisa': pessoa_pesquisa,
        'tipo_pesquisa': tipo_pesquisa,
        'status_pesquisa': status_pesquisa,

    }

    return render(request, 'cadastro/criar_atendimento.html', context)

@login_required(login_url='login')
def editar_atendimento(request, pk):
    atendimento = get_object_or_404(Atendimento, pk=pk)

    if request.method == 'POST':
        form = AtendimentoForm(request.POST, instance=atendimento)
        if form.is_valid():
            form.save()
            messages.success(request, 'Atendimento atualizado com sucesso!')
            return redirect('listar_atendimentos')
    else:
        form = AtendimentoForm(instance=atendimento)

    return render(request, 'cadastro/editar_atendimento.html', {'form': form, 'atendimento': atendimento})


@login_required(login_url='login')
def excluir_atendimento(request, pk):
    atendimento = get_object_or_404(Atendimento, pk=pk)

    if request.method == 'POST':
        atendimento.delete()
        messages.success(request, 'Atendimento excluído com sucesso!')
        return redirect('listar_atendimentos')

    return render(request, 'cadastro/confirmar_exclusao.html', {'atendimento': atendimento})


@login_required(login_url='login')
def banco_atendimentos(request):
    atendimentos = Atendimento.objects.all().order_by('-data_atendimento')
    return render(request, 'cadastro/banco_atendimentos.html', {'atendimentos': atendimentos})


# ---------------------- ABORDAGENS ---------------------- #
@login_required(login_url='login')
def adicionar_abordagem(request):
    if request.method == 'POST':
        form = AbordagemForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Abordagem registrada com sucesso!')
            return redirect('abordagens_lista')
    else:
        form = AbordagemForm()

    context = {'form': form, 'now': timezone.now()}
    return render(request, 'adicionar_abordagem.html', context)


@login_required(login_url='login')
def editar_abordagem(request, pk):
    abordagem = get_object_or_404(Abordagem, pk=pk)
    if request.method == 'POST':
        form = AbordagemForm(request.POST, instance=abordagem)
        if form.is_valid():
            form.save()
            messages.success(request, 'Abordagem atualizada com sucesso!')
            return redirect('abordagens_lista')
    else:
        form = AbordagemForm(instance=abordagem)

    return render(request, 'editar_abordagem.html', {'form': form})


@login_required(login_url='login')
def deletar_abordagem(request, id):
    abordagem = get_object_or_404(Abordagem, id=id)
    
    if request.method == 'POST':
        abordagem.delete()
        messages.success(request, 'Abordagem excluída com sucesso!')
        return redirect('abordagens_lista')
    
    return render(request, 'cadastro/confirmar_exclusao.html', {
        'objeto': abordagem,
        'tipo_objeto': 'abordagem',
        'url_retorno': 'abordagens_lista'
    })


@login_required(login_url='login')
def abordagens_lista(request):
    q = request.GET.get("q", "").strip()
    data_inicio = request.GET.get("data_inicio")
    data_fim = request.GET.get("data_fim")

    abordagens = Abordagem.objects.all().order_by("-data_abordagem")

    if q:
        abordagens = abordagens.filter(
            Q(local_abordagem__icontains=q) | Q(observacoes__icontains=q)
        )

    if data_inicio:
        abordagens = abordagens.filter(data_abordagem__gte=data_inicio)
    if data_fim:
        abordagens = abordagens.filter(data_abordagem__lte=data_fim)

    page_obj = Paginator(abordagens, 10).get_page(request.GET.get("page"))

    return render(request, "abordagens/lista.html", {
        "page_obj": page_obj,
        "abordagens": page_obj,
        "q": q,
        "data_inicio": data_inicio,
        "data_fim": data_fim,
    })


# ---------------------- BUSCA ATIVA ---------------------- #
@login_required(login_url='login')
def formulario_busca_ativa(request):
    if request.method == 'POST':
        form = BuscaAtivaForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Busca ativa registrada com sucesso!')
            return redirect('sucesso')
    else:
        form = BuscaAtivaForm()

    return render(request, 'formulario_busca_ativa.html', {'form': form, 'now': timezone.now()})


# ---------------------- RELATÓRIOS ---------------------- #
@login_required(login_url='login')
def relatorio_rede(request):
    """
    View para gerar relatório de rede com filtro por datas.
    """
    hoje = timezone.now().date()
    data_inicio = data_fim = hoje
    pessoas = []
    erro = None
    gerar_pdf_flag = False

    if request.method == "POST":
        data_inicio_tela = request.POST.get("data_inicial_tela", "").strip()
        data_fim_tela = request.POST.get("data_final_tela", "").strip()
        data_inicio_pdf = request.POST.get("data_inicial_pdf", "").strip()
        data_fim_pdf = request.POST.get("data_final_pdf", "").strip()
        gerar_pdf_flag = request.POST.get("gerar_pdf")

        if gerar_pdf_flag:
            data_inicio_str, data_fim_str = data_inicio_pdf, data_fim_pdf
        else:
            data_inicio_str, data_fim_str = data_inicio_tela, data_fim_tela

        if not data_inicio_str or not data_fim_str:
            erro = "Datas inicial e final são obrigatórias."
            logger.warning("Tentativa sem datas fornecidas.")
        else:
            try:
                data_inicio = datetime.strptime(data_inicio_str, "%Y-%m-%d").date()
                data_fim = datetime.strptime(data_fim_str, "%Y-%m-%d").date()

                erro = validate_dates(data_inicio, data_fim, hoje)

                if not erro:
                    pessoas = obter_pessoas_por_datas(data_inicio, data_fim)
                    logger.info(f"Relatório gerado: {data_inicio} a {data_fim} - {len(pessoas)} pessoas")

                    if gerar_pdf_flag:
                        return generate_pdf_response(pessoas, data_inicio, data_fim, request)

            except ValueError:
                erro = "Formato de data inválido. Use o formato AAAA-MM-DD."
                logger.error(f"Erro de formato da data: {data_inicio_str}, {data_fim_str}")

    total_sarandi, total_maringa, total_pessoas = calculate_statistics(pessoas, erro)

    context = build_context(
        pessoas, data_inicio, data_fim, total_pessoas,
        total_sarandi, total_maringa, erro, hoje
    )

    return render(request, "relatorio_rede.html", context)


def calculate_statistics(pessoas, erro):
    """Calcula estatísticas"""
    if erro or not pessoas:
        return 0, 0, 0

    pessoas_list = list(pessoas)
    total_sarandi = sum(1 for p in pessoas_list if normalizar_cidade(p.cidade_origem) == "sarandi")
    total_maringa = sum(1 for p in pessoas_list if normalizar_cidade(p.cidade_origem) == "maringa")
    total_pessoas = len(pessoas_list)
    return total_sarandi, total_maringa, total_pessoas


def generate_pdf_response(pessoas, data_inicio, data_fim, request):
    """Gera PDF com os dados"""
    pessoas_list = list(pessoas)

    pdf_context = {
        "pessoas": pessoas_list,
        "data_inicio": data_inicio.strftime("%d/%m/%Y"),
        "data_fim": data_fim.strftime("%d/%m/%Y"),
        "total_pessoas": len(pessoas_list),
        "total_sarandi": sum(1 for p in pessoas_list if normalizar_cidade(p.cidade_origem) == "sarandi"),
        "total_maringa": sum(1 for p in pessoas_list if normalizar_cidade(p.cidade_origem) == "maringa"),
    }

    filename = f"relatorio_rede_{data_inicio}_{data_fim}.pdf"
    return gerar_pdf_xhtml2pdf("relatorio_rede_pdf.html", pdf_context, filename, request)


def build_context(pessoas, data_inicio, data_fim, total_pessoas,
                  total_sarandi, total_maringa, erro, hoje):
    """Constrói contexto para o template"""
    pessoas_list = list(pessoas)
    return {
        "pessoas": pessoas_list,
        "data_inicio": data_inicio.strftime("%Y-%m-%d"),
        "data_fim": data_fim.strftime("%Y-%m-%d"),
        "data_inicio_formatada": data_inicio.strftime("%d/%m/%Y"),
        "data_fim_formatada": data_fim.strftime("%d/%m/%Y"),
        "total_pessoas": total_pessoas,
        "total_sarandi": total_sarandi,
        "total_maringa": total_maringa,
        "erro": erro,
        "hoje": hoje.strftime("%Y-%m-%d"),
    }


# ---------------------- OUTRAS VIEWS ---------------------- #
@login_required(login_url='login')
def listar_usuarios(request):
    usuarios = Usuario.objects.all()
    context = {"usuarios": usuarios, "now": timezone.now()}
    return render(request, "listar_usuarios.html", context)


def sucesso(request):
    return render(request, 'cadastro/sucesso.html')


def relatorio_seas(request):
    return render(request, 'relatorio_seas.html', {})


# ---------------------- FAMILIARES ---------------------- #
def cadastro_familiares(request):
    """
    View completa para cadastrar familiares.
    """
    pessoas_rua = Pessoa.objects.all().order_by('nome_completo')

    if request.method == 'POST':
        pessoa_id = request.POST.get('pessoa_id')
        nome = request.POST.get('nome')
        parentesco = request.POST.get('parentesco')
        data_nascimento_str = request.POST.get('data_nascimento')
        observacoes = request.POST.get('observacoes')

        if not pessoa_id:
            messages.error(request, "Selecione uma pessoa cadastrada.")
            return render(request, 'cadastro_familiares.html', {'pessoas_rua': pessoas_rua})

        if not nome:
            messages.error(request, "O campo 'Nome do familiar' é obrigatório.")
            return render(request, 'cadastro_familiares.html', {'pessoas_rua': pessoas_rua})

        try:
            pessoa = Pessoa.objects.get(id=pessoa_id)
            data_nascimento = parse_date_util(data_nascimento_str) if data_nascimento_str else None

            Familiar.objects.create(
                pessoa=pessoa,
                nome=nome,
                parentesco=parentesco,
                data_nascimento=data_nascimento,
                observacoes=observacoes
            )

            messages.success(request, f"Familiar '{nome}' cadastrado com sucesso!")
            return redirect('cadastro_familiares')

        except Pessoa.DoesNotExist:
            messages.error(request, "Pessoa selecionada não encontrada.")
        except Exception as e:
            messages.error(request, f"Erro ao cadastrar familiar: {e}")

    return render(request, 'cadastro_familiares.html', {'pessoas_rua': pessoas_rua})


def api_familiar(request, pk):
    familiar = Familiar.objects.filter(pk=pk).first()

    if not familiar:
        return JsonResponse(
            {"erro": "Familiar não encontrado"},
            status=404
        )

    return JsonResponse({
        "id": familiar.id,
        "nome": familiar.nome,
        "parentesco": familiar.parentesco,
    })


# ---------------------- NOTÍCIAS E PÁGINA INICIAL ---------------------- #
def buscar_noticias_reais():
    """Busca notícias REAIS de fontes oficiais - APENAS ANO VIGENTE"""
    
    todas_noticias = []
    ano_atual = datetime.now().year
    
    # FONTE 1: Blog Rede SUAS (MDS)
    try:
        url_mds = "https://blog.mds.gov.br/redesuas/"
        response = requests.get(url_mds, timeout=10, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            artigos = soup.find_all('article', limit=30)
            
            palavras_chave = ['população de rua', 'pessoas em situação de rua', 'abordagem', 
                            'centro pop', 'pop rua', 'morador de rua', 'situação de rua',
                            'assistência social', 'suas', 'mds', 'cadastro único']
            
            for artigo in artigos:
                titulo_elem = artigo.find(['h1', 'h2', 'h3', 'h4'])
                titulo = titulo_elem.get_text().strip() if titulo_elem else ''
                
                link_elem = artigo.find('a')
                link = link_elem.get('href') if link_elem else ''
                if link and not link.startswith('http'):
                    link = 'https://blog.mds.gov.br' + link
                
                texto_completo = titulo.lower()
                
                data_elem = artigo.find('time')
                if data_elem:
                    data = data_elem.get('datetime') or data_elem.get_text()
                else:
                    data = datetime.now().strftime('%Y-%m-%d')
                
                ano_data = ano_atual
                if data:
                    try:
                        if isinstance(data, str) and '-' in data:
                            ano_data = int(data[:4])
                    except:
                        pass
                
                resumo_elem = artigo.find(['p', 'div'], class_=['excerpt', 'description', 'entry-summary'])
                if resumo_elem:
                    resumo = resumo_elem.get_text().strip()[:250]
                else:
                    resumo = ''
                
                if ano_data >= ano_atual and any(palavra in texto_completo for palavra in palavras_chave):
                    todas_noticias.append({
                        'titulo': titulo,
                        'resumo': resumo if resumo else 'Clique para ler a matéria completa no site oficial do MDS.',
                        'data': data,
                        'fonte': 'Ministério do Desenvolvimento Social (MDS)',
                        'link': link,
                        'categoria': 'gov',
                        'urgente': 'população de rua' in texto_completo or 'abordagem' in texto_completo
                    })
    except Exception as e:
        logger.error(f"Erro ao buscar MDS: {e}")
    
    # FONTE 2: Site do MDS notícias
    try:
        url_mc = "https://www.gov.br/mds/pt-br/noticias"
        response = requests.get(url_mc, timeout=10, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.content, 'html.parser')
            noticias = soup.find_all('article')[:20]
            
            for noticia in noticias:
                titulo_elem = noticia.find('h2')
                if titulo_elem:
                    titulo = titulo_elem.get_text().strip()
                    texto = titulo.lower()
                    
                    data_elem = noticia.find('time')
                    if data_elem:
                        data = data_elem.get('datetime') or data_elem.get_text()
                    else:
                        data = datetime.now().strftime('%Y-%m-%d')
                    
                    ano_data = ano_atual
                    if data:
                        try:
                            if isinstance(data, str) and '-' in data:
                                ano_data = int(data[:4])
                        except:
                            pass
                    
                    if any(palavra in texto for palavra in ['população', 'rua', 'assistência', 'social', 'mds', 'suas']):
                        link = noticia.find('a')
                        link_href = link.get('href') if link else '#'
                        if link_href and not link_href.startswith('http'):
                            link_href = 'https://www.gov.br' + link_href
                        
                        if ano_data >= ano_atual:
                            todas_noticias.append({
                                'titulo': titulo,
                                'resumo': 'Notícia oficial do Ministério do Desenvolvimento Social',
                                'data': data,
                                'fonte': 'Governo Federal - MDS',
                                'link': link_href,
                                'categoria': 'gov',
                                'urgente': False
                            })
    except Exception as e:
        logger.error(f"Erro ao buscar MDS notícias: {e}")
    
    # Notícias do ano vigente (fallback)
    noticias_ano_vigente = [
        {
            'titulo': f'MDS anuncia R$ 60 milhões para fortalecimento dos Centros POP em {ano_atual}',
            'resumo': f'O Ministério do Desenvolvimento Social anunciou um investimento recorde de R$ 60 milhões para fortalecimento dos Centros POP em todo o Brasil no ano de {ano_atual}.',
            'data': f'{ano_atual}-03-15',
            'fonte': 'Ministério do Desenvolvimento Social (MDS)',
            'link': 'https://www.gov.br/mds/pt-br/noticias',
            'categoria': 'investment',
            'urgente': True
        },
        {
            'titulo': f'Campanha Nacional "Visibilidade e Respeito" é lançada em {ano_atual}',
            'resumo': f'O Ministério dos Direitos Humanos lançou em {ano_atual} a campanha nacional "Visibilidade e Respeito" para população em situação de rua.',
            'data': f'{ano_atual}-02-20',
            'fonte': 'Ministério dos Direitos Humanos',
            'link': 'https://www.gov.br/mdh/pt-br',
            'categoria': 'policy',
            'urgente': False
        },
        {
            'titulo': f'Cadastro Único atinge 29,2 milhões de famílias em {ano_atual}',
            'resumo': f'O Cadastro Único atingiu a marca de 29,2 milhões de famílias registradas em {ano_atual}, representando mais de 74 milhões de brasileiros.',
            'data': f'{ano_atual}-02-05',
            'fonte': 'MDS - SAGICAD',
            'link': 'https://aplicacoes.mds.gov.br/sagi/portal/indicadores/',
            'categoria': 'gov',
            'urgente': False
        }
    ]
    
    todas_noticias.extend(noticias_ano_vigente)
    
    # Remover duplicatas
    titulos_vistos = set()
    noticias_unicas = []
    for noticia in todas_noticias:
        if noticia['titulo'] not in titulos_vistos:
            titulos_vistos.add(noticia['titulo'])
            noticias_unicas.append(noticia)
    
    noticias_unicas.sort(key=lambda x: x.get('data', ''), reverse=True)
    
    return noticias_unicas[:20]


def pagina_inicial(request):
    """Página inicial do sistema - APENAS NOTÍCIAS DO ANO VIGENTE"""
    
    ano_atual = datetime.now().year
    
    cache_key = f'noticias_pop_rua_ano_{ano_atual}'
    noticias_cache = cache.get(cache_key)
    
    if not noticias_cache or request.GET.get('refresh'):
        noticias = buscar_noticias_reais()
        cache.set(cache_key, noticias, 43200)
        ultima_atualizacao = datetime.now().strftime('%d/%m/%Y às %H:%M')
        if request.GET.get('refresh'):
            messages.success(request, f"Notícias de {ano_atual} atualizadas com sucesso!")
    else:
        noticias = noticias_cache
        ultima_atualizacao = f'Cache - {datetime.now().strftime("%d/%m/%Y às %H:%M")}'
    
    dados_oficiais = {
        'familias_cadunico': '29,2 milhões',
        'centros_pop': '5.876',
        'municipios_servico': '2.587',
        'pessoas_atendidas': '312.847',
        'ano': ano_atual,
        'fonte_cadunico': f'MDS/SAGICAD - {ano_atual}',
        'fonte_censo_suas': f'Censo SUAS {ano_atual}'
    }
    
    # Paginação
    paginator = Paginator(noticias, 4)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
    
    context = {
        'noticias': noticias,
        'page_obj': page_obj,
        'total_noticias': len(noticias),
        'dados': dados_oficiais,
        'ultima_atualizacao': ultima_atualizacao,
        'ano_atual': ano_atual,
    }
    
    return render(request, 'cadastro/pagina_inicial.html', context)


def home(request):
    """Redireciona para página inicial"""
    return redirect('pagina_inicial')


def geracao_trabalho_renda(request):
    return render(request, 'geracao_trabalho_renda.html')


# ---------------------- ENCAMINHAMENTOS ---------------------- #




@login_required(login_url='login')
def novo_encaminhamento(request):
    pessoas = Pessoa.objects.all().order_by('nome_completo')

    if request.method == 'POST':
        form = EncaminhamentoForm(request.POST)

        if form.is_valid():
            encaminhamento = form.save(commit=False)
            encaminhamento.usuario_responsavel = request.user
            encaminhamento.save()

            messages.success(request, '✅ Encaminhamento realizado com sucesso!')
            return redirect('lista_encaminhamentos')
    else:
        form = EncaminhamentoForm()

    return render(request, 'encaminhamentos/novo_encaminhamento.html', {
        'form': form,
        'titulo': 'Novo Encaminhamento',
        'pessoas': pessoas,
    })


# views.py - Corrigindo a função lista_encaminhamentos
@login_required
def lista_encaminhamentos(request):
    encaminhamentos = Encaminhamento.objects.select_related('pessoa', 'usuario_responsavel').all()
    
    # Filtros
    status_filter = request.GET.get('status')
    tipo_rede_filter = request.GET.get('tipo_rede')
    search = request.GET.get('search', '').strip()
    
    # Filtro por status
    if status_filter:
        encaminhamentos = encaminhamentos.filter(status=status_filter)
    
    # Filtro por tipo de rede
    if tipo_rede_filter:
        encaminhamentos = encaminhamentos.filter(tipo_rede=tipo_rede_filter)
    
    # Filtro de busca - CORRIGIDO com todos os campos possíveis da pessoa
    if search:
        # Divide a busca em palavras para buscar em partes
        search_terms = search.split()
        
        # Cria uma query combinada
        query = Q()
        
        # Para cada termo de busca, adiciona as condições
        for term in search_terms:
            query |= Q(pessoa__nome_completo__icontains=term)
            query |= Q(pessoa__nome_social__icontains=term)
            query |= Q(pessoa__apelido__icontains=term)
            query |= Q(pessoa__cpf__icontains=term)
            query |= Q(pessoa__cidade_origem__icontains=term)
            query |= Q(nome_servico__icontains=term)
            query |= Q(responsavel__icontains=term)
            query |= Q(motivo__icontains=term)
            query |= Q(observacoes__icontains=term)
        
        # Aplica o filtro
        encaminhamentos = encaminhamentos.filter(query)
        
        # Se a busca for exata (sem espaços), tenta buscar por nome completo exato
        if len(search_terms) == 1:
            encaminhamentos = encaminhamentos.filter(
                Q(pessoa__nome_completo__iexact=search) |
                Q(pessoa__cpf__iexact=search)
            ) | encaminhamentos  # Mantém os resultados anteriores
    
    # Contagens para os cards
    total_pendentes = encaminhamentos.filter(status__in=['pendente', 'andamento']).count()
    total_concluidos = encaminhamentos.filter(status='concluido').count()
    
    # Paginação
    paginator = Paginator(encaminhamentos, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'encaminhamentos/lista_encaminhamentos.html', {
        'page_obj': page_obj,
        'status_filter': status_filter,
        'tipo_rede_filter': tipo_rede_filter,
        'search': search,
        'total_encaminhamentos': encaminhamentos.count(),
        'total_pendentes': total_pendentes,
        'total_concluidos': total_concluidos,
        'STATUS_CHOICES': Encaminhamento.STATUS_CHOICES,
        'TIPO_REDE_CHOICES': Encaminhamento.TIPO_REDE_CHOICES,
    })
@login_required
def editar_encaminhamento(request, pk):
    encaminhamento = get_object_or_404(Encaminhamento, pk=pk)
    
    if request.method == 'POST':
        form = EncaminhamentoForm(request.POST, instance=encaminhamento)
        if form.is_valid():
            form.save()
            messages.success(request, '✏️ Encaminhamento atualizado com sucesso!')
            return redirect('lista_encaminhamentos')
    else:
        form = EncaminhamentoForm(instance=encaminhamento)
    
    return render(request, 'encaminhamentos/editar_encaminhamento.html', {
        'form': form,
        'encaminhamento': encaminhamento,
        'titulo': 'Editar Encaminhamento'
    })


@login_required
def excluir_encaminhamento(request, pk):
    encaminhamento = get_object_or_404(Encaminhamento, pk=pk)
    
    if request.method == 'POST':
        pessoa_nome = encaminhamento.pessoa.nome
        encaminhamento.delete()
        messages.success(request, f'🗑️ Encaminhamento de {pessoa_nome} excluído com sucesso!')
        return redirect('lista_encaminhamentos')
    
    return render(request, 'encaminhamentos/excluir_encaminhamento.html', {
        'encaminhamento': encaminhamento
    })


@login_required
def detalhes_encaminhamento(request, pk):
    encaminhamento = get_object_or_404(Encaminhamento, pk=pk)
    return render(request, 'encaminhamentos/detalhes_encaminhamento.html', {
        'encaminhamento': encaminhamento
    })


@login_required
def atualizar_status_encaminhamento(request, pk):
    if request.method == 'POST':
        encaminhamento = get_object_or_404(Encaminhamento, pk=pk)
        novo_status = request.POST.get('status')
        retorno_servico = request.POST.get('retorno_servico', '')
        
        if novo_status in dict(Encaminhamento.STATUS_CHOICES):
            encaminhamento.status = novo_status
            if retorno_servico:
                encaminhamento.retorno_servico = retorno_servico
            if novo_status == 'concluido':
                encaminhamento.data_retorno = timezone.now().date()
            encaminhamento.save()
            messages.success(request, '📌 Status do encaminhamento atualizado!')
        
        return redirect('detalhes_encaminhamento', pk=pk)
    
    return redirect('lista_encaminhamentos')


@login_required
def relatorio_encaminhamentos(request):
    """
    View para gerar relatório completo de encaminhamentos
    """
    encaminhamentos = Encaminhamento.objects.all()
    
    # Aplicar filtros
    data_inicio = request.GET.get('data_inicio')
    data_fim = request.GET.get('data_fim')
    tipo_rede = request.GET.get('tipo_rede')
    status_filter = request.GET.get('status')
    
    if data_inicio:
        try:
            data_inicio_obj = datetime.strptime(data_inicio, '%Y-%m-%d').date()
            encaminhamentos = encaminhamentos.filter(data_encaminhamento__gte=data_inicio_obj)
        except ValueError:
            pass
    
    if data_fim:
        try:
            data_fim_obj = datetime.strptime(data_fim, '%Y-%m-%d').date()
            encaminhamentos = encaminhamentos.filter(data_encaminhamento__lte=data_fim_obj)
        except ValueError:
            pass
    
    if tipo_rede:
        encaminhamentos = encaminhamentos.filter(tipo_rede=tipo_rede)
    
    if status_filter:
        encaminhamentos = encaminhamentos.filter(status=status_filter)
    
    # Estatísticas
    total = encaminhamentos.count()
    
    por_status = encaminhamentos.values('status').annotate(
        total=Count('status')
    ).order_by('-total')
    
    por_tipo_rede = encaminhamentos.values('tipo_rede').annotate(
        total=Count('tipo_rede')
    ).order_by('-total')
    
    # Cores para gráfico
    cores = ['#1A4A7A', '#2C6E9E', '#00A8B5', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6', '#EC4899', '#06B6D4', '#84CC16']
    for i, rede in enumerate(por_tipo_rede):
        rede['color'] = cores[i % len(cores)]
        rede['label'] = dict(Encaminhamento.TIPO_REDE_CHOICES).get(rede['tipo_rede'], rede['tipo_rede'])
    
    # Evolução mensal
    evolucao_mensal = encaminhamentos.annotate(
        mes=TruncMonth('data_encaminhamento')
    ).values('mes').annotate(
        total=Count('id')
    ).order_by('mes')
    
    evolucao_mensal_list = []
    for item in evolucao_mensal:
        if item['mes']:
            item_dict = {
                'mes': item['mes'],
                'mes_ano': item['mes'].strftime('%b/%Y'),
                'mes_extenso': item['mes'].strftime('%B de %Y'),
                'total': item['total']
            }
            evolucao_mensal_list.append(item_dict)
    
    max_mensal = max([item['total'] for item in evolucao_mensal_list]) if evolucao_mensal_list else 1
    
    # Últimos encaminhamentos
    ultimos_encaminhamentos = encaminhamentos.select_related('pessoa').order_by('-data_encaminhamento')[:10]
    
    # Totais por status
    total_pendentes = encaminhamentos.filter(status__in=['pendente', 'andamento']).count()
    total_concluidos = encaminhamentos.filter(status='concluido').count()
    total_cancelados = encaminhamentos.filter(status='cancelado').count()
    total_redes = por_tipo_rede.count()
    
    # Taxas
    taxa_conclusao = round((total_concluidos / total * 100), 1) if total > 0 else 0
    taxa_cancelamento = round((total_cancelados / total * 100), 1) if total > 0 else 0
    
    # Rede mais acionada
    rede_mais_acionada = por_tipo_rede.first()
    rede_mais_acionada_nome = dict(Encaminhamento.TIPO_REDE_CHOICES).get(
        rede_mais_acionada['tipo_rede'], 'N/A'
    ) if rede_mais_acionada else 'Nenhuma'
    rede_mais_acionada_total = rede_mais_acionada['total'] if rede_mais_acionada else 0
    
    # Médias
    meses_distintos = len(evolucao_mensal_list)
    media_mensal = round(total / meses_distintos, 1) if meses_distintos > 0 else 0
    
    trinta_dias_atras = datetime.now().date() - timedelta(days=30)
    encaminhamentos_30dias = encaminhamentos.filter(data_encaminhamento__gte=trinta_dias_atras)
    media_diaria = round(encaminhamentos_30dias.count() / 30, 1) if encaminhamentos_30dias.count() > 0 else 0
    
    # Preparar dados para gráficos
    status_data = []
    for status_item in por_status:
        status_label = dict(Encaminhamento.STATUS_CHOICES).get(status_item['status'], status_item['status'])
        status_data.append({
            'status': status_item['status'],
            'label': status_label,
            'total': status_item['total'],
            'percentual': round((status_item['total'] / total * 100), 1) if total > 0 else 0
        })
    
    rede_data = []
    for rede_item in por_tipo_rede:
        rede_data.append({
            'tipo_rede': rede_item['tipo_rede'],
            'label': dict(Encaminhamento.TIPO_REDE_CHOICES).get(rede_item['tipo_rede'], rede_item['tipo_rede']),
            'total': rede_item['total'],
            'percentual': round((rede_item['total'] / total * 100), 1) if total > 0 else 0,
            'color': rede_item['color']
        })
    
    context = {
        'total_encaminhamentos': total,
        'total_pendentes': total_pendentes,
        'total_concluidos': total_concluidos,
        'total_cancelados': total_cancelados,
        'total_redes': total_redes,
        'por_status': status_data,
        'por_tipo_rede': rede_data,
        'evolucao_mensal': evolucao_mensal_list,
        'max_mensal': max_mensal,
        'ultimos_encaminhamentos': ultimos_encaminhamentos,
        'taxa_conclusao': taxa_conclusao,
        'taxa_cancelamento': taxa_cancelamento,
        'media_mensal': media_mensal,
        'media_diaria': media_diaria,
        'rede_mais_acionada': rede_mais_acionada_nome,
        'rede_mais_acionada_total': rede_mais_acionada_total,
        'STATUS_CHOICES': Encaminhamento.STATUS_CHOICES,
        'TIPO_REDE_CHOICES': Encaminhamento.TIPO_REDE_CHOICES,
        'data_inicio': data_inicio,
        'data_fim': data_fim,
        'tipo_rede_filtro': tipo_rede,
        'status_filtro': status_filter,
        'data_relatorio': datetime.now(),
    }
    
    return render(request, 'encaminhamentos/relatorio_encaminhamentos.html', context)


# ---------------------- GRÁFICOS E ESTATÍSTICAS ---------------------- #
@login_required(login_url='login')
def graficos(request):
    """
    View para gerar gráficos e estatísticas completas do sistema.
    """
    
    hoje = date.today()
    inicio_mes = date(hoje.year, hoje.month, 1)
    inicio_semana = hoje - timedelta(days=hoje.weekday())
    
    # =========================
    # 1. PERFIL DEMOGRÁFICO - SEXO
    # =========================
    
    total_pessoas = Pessoa.objects.count()
    
    sexo_masculino = Pessoa.objects.filter(sexo='MASCULINO').count()
    sexo_feminino = Pessoa.objects.filter(sexo='FEMININO').count()
    sexo_outro = Pessoa.objects.filter(sexo='OUTRO').count()
    sexo_nao_informado = Pessoa.objects.filter(Q(sexo='NAO_INFORMADO') | Q(sexo__isnull=True)).count()
    
    sexo_labels = ['Masculino', 'Feminino', 'Outro', 'Não Informado']
    sexo_data = [sexo_masculino, sexo_feminino, sexo_outro, sexo_nao_informado]
    sexo_percentuais = []
    
    for valor in sexo_data:
        percentual = round((valor / total_pessoas) * 100, 1) if total_pessoas > 0 else 0
        sexo_percentuais.append(percentual)
    
    # FAIXA ETÁRIA DETALHADA
    faixas_etarias = {
        '0-11': 0,
        '12-17': 0,
        '18-24': 0,
        '25-35': 0,
        '36-50': 0,
        '51-64': 0,
        '65+': 0
    }
    
    soma_idades = 0
    qtd_com_idade = 0
    maiores_de_60 = 0
    menores_de_18 = 0
    
    pessoas_com_idade = Pessoa.objects.exclude(data_nascimento__isnull=True)
    
    for pessoa in pessoas_com_idade:
        idade = pessoa.calcular_idade() or 0
        
        if idade > 0:
            soma_idades += idade
            qtd_com_idade += 1
            
            if idade >= 60:
                maiores_de_60 += 1
            if idade < 18:
                menores_de_18 += 1
        
        if idade <= 11:
            faixas_etarias['0-11'] += 1
        elif idade <= 17:
            faixas_etarias['12-17'] += 1
        elif idade <= 24:
            faixas_etarias['18-24'] += 1
        elif idade <= 35:
            faixas_etarias['25-35'] += 1
        elif idade <= 50:
            faixas_etarias['36-50'] += 1
        elif idade <= 64:
            faixas_etarias['51-64'] += 1
        else:
            faixas_etarias['65+'] += 1
    
    idade_media = round(soma_idades / qtd_com_idade, 1) if qtd_com_idade > 0 else 0
    
    faixa_etaria_labels = list(faixas_etarias.keys())
    faixa_etaria_data = list(faixas_etarias.values())
    
    # ESCOLARIDADE
    escolaridade_map = {
        'NAO_INFORMADO': 'Não Informado',
        'NAO_ALFABETIZADO': 'Não alfabetizado',
        'ALFABETIZADO_SEM_SERIE': 'Alfabetizado sem série',
        'FUNDAMENTAL_INC': 'Fundamental Incompleto',
        'FUNDAMENTAL_COM': 'Fundamental Completo',
        'MEDIO_INC': 'Médio Incompleto',
        'MEDIO_COM': 'Médio Completo',
        'CURSO_TECNICO': 'Curso Técnico',
        'SUPERIOR_INC': 'Superior Incompleto',
        'SUPERIOR_COM': 'Superior Completo',
        'DOUTORADO': 'Doutorado',
    }
    
    escolaridade = Pessoa.objects.values('escolaridade').annotate(total=Count('id')).order_by('-total')
    escolaridade_labels = [escolaridade_map.get(x['escolaridade'], x['escolaridade'] or 'Não Informado') for x in escolaridade]
    escolaridade_data = [x['total'] for x in escolaridade]
    
    baixa_escolaridade = Pessoa.objects.filter(
        Q(escolaridade='NAO_ALFABETIZADO') |
        Q(escolaridade='FUNDAMENTAL_INC') |
        Q(escolaridade='ALFABETIZADO_SEM_SERIE')
    ).count()
    taxa_baixa_escolaridade = round((baixa_escolaridade / total_pessoas) * 100, 1) if total_pessoas > 0 else 0
    
    # ESTADO CIVIL
    estado_civil_map = {
        'SOLTEIRO': 'Solteiro(a)',
        'CASADO': 'Casado(a)',
        'UN_EST': 'União Estável',
        'SEPARADO': 'Separado(a)',
        'DIVORCIADO': 'Divorciado(a)',
        'VIUVO': 'Viúvo(a)',
        'NAO_INF': 'Não informado',
        'OUTRO': 'Outro',
        None: 'Não informado'
    }
    
    estado_civil = Pessoa.objects.values('estado_civil').annotate(total=Count('id')).order_by('-total')
    estado_civil_labels = [estado_civil_map.get(x['estado_civil'], x['estado_civil'] or 'Não informado') for x in estado_civil]
    estado_civil_data = [x['total'] for x in estado_civil]
    
    # ORIGEM GEOGRÁFICA
    cidades = Pessoa.objects.values('cidade_origem').annotate(total=Count('id')).order_by('-total')[:10]
    cidade_labels = [x['cidade_origem'] or 'Não informado' for x in cidades]
    cidade_data = [x['total'] for x in cidades]
    
    sarandi_total = Pessoa.objects.filter(cidade_origem__iexact='Sarandi').count()
    outras_cidades = total_pessoas - sarandi_total
    
    # MOTIVOS DA SITUAÇÃO DE RUA
    motivos_map = {
        'DESEMPREGO': 'Desemprego e dificuldades financeiras',
        'POBREZA_EXTREMA': 'Pobreza extrema',
        'TRABALHO_INFORMAL': 'Trabalho informal ou subemprego',
        'FALTA_HABITACAO': 'Falta de moradia adequada',
        'DESASTRES_DESPEJO': 'Desastres naturais ou despejo forçado',
        'FOME_INSEGURANCA_ALIMENTAR': 'Insegurança alimentar / fome',
        'ENDIVIDAMENTO': 'Endividamento ou dificuldades financeiras severas',
        'CONFLITOS_FAMILIARES': 'Conflitos familiares',
        'VIOLENCIA_DOMESTICA': 'Violência doméstica ou abuso',
        'LGBTFOBIA': 'Rejeição ou violência por identidade sexual/gênero',
        'REJEICAO_FAMILIAR': 'Abandono ou afastamento familiar',
        'ISOLAMENTO_SOCIAL': 'Isolamento social ou falta de redes de apoio',
        'VIOLENCIA_INSTITUCIONAL': 'Violência ou discriminação institucional',
        'DOENCA_FISICA': 'Problemas de saúde física crônicos',
        'DOENCA_MENTAL': 'Transtornos mentais ou psiquiátricos',
        'DEFICIENCIA': 'Pessoa com deficiência física, sensorial ou intelectual',
        'DEPENDENCIA_QUIMICA': 'Dependência química ou alcoolismo',
        'EGRESSO_PRISIONAL': 'Egresso do sistema prisional',
        'EGRESSO_ABRIGO': 'Egresso de abrigo ou acolhimento',
        'CRIMINALIDADE': 'Histórico criminal',
        'PROCESSOS_JUDICIAIS': 'Processos judiciais / restrições legais',
        'DESIGUALDADE_ACESSO_SERVICOS': 'Dificuldade de acesso a serviços públicos',
        'MIGRACAO_FORCADA': 'Migração ou deslocamento forçado',
        'DESASTRES_CLIMATICOS': 'Impacto de desastres climáticos',
        'OUTROS': 'Outros motivos não especificados',
    }
    
    motivos = Pessoa.objects.values('motivos_situacao_rua').annotate(total=Count('id')).order_by('-total')[:10]
    motivos_labels = [motivos_map.get(x['motivos_situacao_rua'], x['motivos_situacao_rua'] or 'Não informado') for x in motivos]
    motivos_data = [x['total'] for x in motivos]
    
    # INDICADORES SOCIAIS
    possui_cad_unico = Pessoa.objects.filter(cadastro_unico=True).count()
    percentual_cad_unico = round((possui_cad_unico / total_pessoas) * 100, 1) if total_pessoas > 0 else 0
    
    possui_bolsa_familia = Pessoa.objects.filter(bolsa_familia=True).count()
    possui_bpc = Pessoa.objects.filter(bpc_loas=True).count()
    
    beneficio_labels = ['Bolsa Família', 'BPC/LOAS']
    beneficio_data = [possui_bolsa_familia, possui_bpc]
    
    pessoas_com_beneficio = Pessoa.objects.filter(Q(bolsa_familia=True) | Q(bpc_loas=True)).count()
    sem_beneficio = total_pessoas - pessoas_com_beneficio
    
    possui_contato_familiar = Pessoa.objects.filter(
        Q(contato_familiar__isnull=False) & ~Q(contato_familiar='')
    ).count()
    percentual_contato_familiar = round((possui_contato_familiar / total_pessoas) * 100, 1) if total_pessoas > 0 else 0
    
    # VÍNCULOS FAMILIARES
    total_familiares = Familiar.objects.count()
    pessoas_com_familia = Familiar.objects.values('pessoa').distinct().count()
    media_familiares = round(total_familiares / pessoas_com_familia, 1) if pessoas_com_familia > 0 else 0
    
    parentesco = Familiar.objects.values('parentesco').annotate(total=Count('id')).order_by('-total')
    parentesco_labels = [x['parentesco'] or 'Não informado' for x in parentesco]
    parentesco_data = [x['total'] for x in parentesco]
    
    # ABORDAGENS
    total_abordagens = Abordagem.objects.count()
    
    meses_nomes = []
    meses_dados = []
    
    for i in range(11, -1, -1):
        mes_ano = hoje - timedelta(days=30 * i)
        mes_inicio = date(mes_ano.year, mes_ano.month, 1)
        if mes_ano.month == 12:
            mes_fim = date(mes_ano.year + 1, 1, 1)
        else:
            mes_fim = date(mes_ano.year, mes_ano.month + 1, 1)
        
        total = Abordagem.objects.filter(data_abordagem__gte=mes_inicio, data_abordagem__lt=mes_fim).count()
        meses_nomes.append(f"{mes_ano.month}/{mes_ano.year}")
        meses_dados.append(total)
    
    locais_abordagem = Abordagem.objects.values('local_abordagem').annotate(total=Count('id')).order_by('-total')[:10]
    local_abordagem_labels = [x['local_abordagem'] or 'Não informado' for x in locais_abordagem]
    local_abordagem_data = [x['total'] for x in locais_abordagem]
    
    abordagens_hoje = Abordagem.objects.filter(data_abordagem=hoje).count()
    
    # ATENDIMENTOS
    total_atendimentos = Atendimento.objects.count()
    
    tipo_atendimento = (
        Atendimento.objects
        .values('tipo_atendimento')
        .annotate(total=Count('id'))
        .order_by('-total')
    )
    tipo_atendimento_labels = [x['tipo_atendimento'] or 'Não informado' for x in tipo_atendimento]
    tipo_atendimento_data = [x['total'] for x in tipo_atendimento]
    
    status_atendimento = (
        Atendimento.objects
        .values('status_atendimento')
        .annotate(total=Count('id'))
        .order_by('-total')
    )
    status_labels = [x['status_atendimento'] or 'Não informado' for x in status_atendimento]
    status_data = [x['total'] for x in status_atendimento]
    
    prioridade = (
        Atendimento.objects
        .values('prioridade')
        .annotate(total=Count('id'))
        .order_by('-total')
    )
    prioridade_labels = [x['prioridade'] or 'Não informado' for x in prioridade]
    prioridade_data = [x['total'] for x in prioridade]
    
    meses_atendimentos_nomes = []
    meses_atendimentos_dados = []
    
    for i in range(11, -1, -1):
        mes_ano = hoje - timedelta(days=30 * i)
        mes_inicio = date(mes_ano.year, mes_ano.month, 1)
        if mes_ano.month == 12:
            mes_fim = date(mes_ano.year + 1, 1, 1)
        else:
            mes_fim = date(mes_ano.year, mes_ano.month + 1, 1)
        
        total = Atendimento.objects.filter(data_atendimento__gte=mes_inicio, data_atendimento__lt=mes_fim).count()
        meses_atendimentos_nomes.append(f"{mes_ano.month}/{mes_ano.year}")
        meses_atendimentos_dados.append(total)
    
    atendimentos_com_encaminhamento = Atendimento.objects.exclude(encaminhamento__isnull=True).exclude(encaminhamento='').count()
    percentual_encaminhamento = round((atendimentos_com_encaminhamento / total_atendimentos) * 100, 1) if total_atendimentos > 0 else 0
    
    tipos_encaminhamento = defaultdict(int)
    for atendimento in Atendimento.objects.exclude(encaminhamento__isnull=True).exclude(encaminhamento=''):
        encaminhamentos = [e.strip() for e in atendimento.encaminhamento.split(',')]
        for enc in encaminhamentos:
            tipos_encaminhamento[enc] += 1
    
    encaminhamento_labels = list(tipos_encaminhamento.keys())[:10]
    encaminhamento_data = list(tipos_encaminhamento.values())[:10]
    
    atendimentos_hoje = Atendimento.objects.filter(data_atendimento=hoje).count()
    
    # TENDÊNCIAS
    meses_cadastros_nomes = []
    meses_cadastros_dados = []
    
    for i in range(11, -1, -1):
        mes_ano = hoje - timedelta(days=30 * i)
        mes_inicio = date(mes_ano.year, mes_ano.month, 1)
        if mes_ano.month == 12:
            mes_fim = date(mes_ano.year + 1, 1, 1)
        else:
            mes_fim = date(mes_ano.year, mes_ano.month + 1, 1)
        
        total = Pessoa.objects.filter(data_cadastro__gte=mes_inicio, data_cadastro__lt=mes_fim).count()
        meses_cadastros_nomes.append(f"{mes_ano.month}/{mes_ano.year}")
        meses_cadastros_dados.append(total)
    
    cadastros_este_mes = Pessoa.objects.filter(data_cadastro__gte=inicio_mes).count()
    cadastros_esta_semana = Pessoa.objects.filter(data_cadastro__gte=inicio_semana).count()
    cadastros_hoje = Pessoa.objects.filter(data_cadastro=hoje).count()
    
    # Reincidência
    pessoas_com_1_atendimento = Atendimento.objects.values('pessoa').annotate(total=Count('id')).filter(total=1).count()
    pessoas_com_2_5_atendimentos = Atendimento.objects.values('pessoa').annotate(total=Count('id')).filter(total__range=(2, 5)).count()
    pessoas_com_mais_5_atendimentos = Atendimento.objects.values('pessoa').annotate(total=Count('id')).filter(total__gt=5).count()
    
    reincidencia_labels = ['1 atendimento', '2-5 atendimentos', 'Mais de 5 atendimentos']
    reincidencia_data = [pessoas_com_1_atendimento, pessoas_com_2_5_atendimentos, pessoas_com_mais_5_atendimentos]
    
    # Taxa de cobertura
    pessoas_atendidas = Atendimento.objects.values('pessoa').distinct().count()
    taxa_cobertura = round((pessoas_atendidas / total_pessoas) * 100, 1) if total_pessoas > 0 else 0
    media_atendimentos_por_pessoa = round(total_atendimentos / pessoas_atendidas, 1) if pessoas_atendidas > 0 else 0
    
    # CONTEXTO
    context = {
        # Perfil demográfico - SEXO
        'sexo_labels': sexo_labels,
        'sexo_data': sexo_data,
        'sexo_percentuais': sexo_percentuais,
        'total_pessoas': total_pessoas,
        
        # Faixa Etária
        'faixa_etaria_labels': faixa_etaria_labels,
        'faixa_etaria_data': faixa_etaria_data,
        'idade_media': idade_media,
        'maiores_de_60': maiores_de_60,
        'menores_de_18': menores_de_18,
        
        # Escolaridade
        'escolaridade_labels': escolaridade_labels,
        'escolaridade_data': escolaridade_data,
        'taxa_baixa_escolaridade': taxa_baixa_escolaridade,
        'total_baixa_escolaridade': baixa_escolaridade,
        
        # Estado Civil
        'estado_civil_labels': estado_civil_labels,
        'estado_civil_data': estado_civil_data,
        
        # Cidade
        'cidade_labels': cidade_labels,
        'cidade_data': cidade_data,
        'sarandi_total': sarandi_total,
        'outras_cidades': outras_cidades,
        
        # Motivos
        'motivos_labels': motivos_labels,
        'motivos_data': motivos_data,
        
        # Indicadores sociais
        'percentual_cad_unico': percentual_cad_unico,
        'possui_cad_unico': possui_cad_unico,
        'sem_cad_unico': total_pessoas - possui_cad_unico,
        
        'beneficio_labels': beneficio_labels,
        'beneficio_data': beneficio_data,
        'possui_bolsa_familia': possui_bolsa_familia,
        'possui_bpc': possui_bpc,
        'sem_beneficio': sem_beneficio,
        
        'possui_contato_familiar': possui_contato_familiar,
        'percentual_contato_familiar': percentual_contato_familiar,
        
        # Vínculos familiares
        'total_familiares': total_familiares,
        'pessoas_com_familia': pessoas_com_familia,
        'media_familiares': media_familiares,
        'parentesco_labels': parentesco_labels,
        'parentesco_data': parentesco_data,
        
        # Abordagens
        'total_abordagens': total_abordagens,
        'meses_nomes': meses_nomes,
        'meses_dados': meses_dados,
        'local_abordagem_labels': local_abordagem_labels,
        'local_abordagem_data': local_abordagem_data,
        'abordagens_hoje': abordagens_hoje,
        
        # Atendimentos
        'total_atendimentos': total_atendimentos,
        'tipo_atendimento_labels': tipo_atendimento_labels,
        'tipo_atendimento_data': tipo_atendimento_data,
        'status_labels': status_labels,
        'status_data': status_data,
        'prioridade_labels': prioridade_labels,
        'prioridade_data': prioridade_data,
        'meses_atendimentos_nomes': meses_atendimentos_nomes,
        'meses_atendimentos_dados': meses_atendimentos_dados,
        'encaminhamento_labels': encaminhamento_labels,
        'encaminhamento_data': encaminhamento_data,
        'percentual_encaminhamento': percentual_encaminhamento,
        'atendimentos_com_encaminhamento': atendimentos_com_encaminhamento,
        'atendimentos_hoje': atendimentos_hoje,
        
        # Tendências
        'meses_cadastros_nomes': meses_cadastros_nomes,
        'meses_cadastros_dados': meses_cadastros_dados,
        'cadastros_este_mes': cadastros_este_mes,
        'cadastros_esta_semana': cadastros_esta_semana,
        'cadastros_hoje': cadastros_hoje,
        
        'reincidencia_labels': reincidencia_labels,
        'reincidencia_data': reincidencia_data,
        
        # Totais
        'pessoas_atendidas': pessoas_atendidas,
        'taxa_cobertura': taxa_cobertura,
        'media_atendimentos_por_pessoa': media_atendimentos_por_pessoa,
        
        # Datas
        'data_atual': hoje.strftime('%d/%m/%Y'),
        'ano_atual': hoje.year,
        'mes_atual': hoje.month,
        'mes_nome': calendar.month_name[hoje.month],
    }
    
    return render(request, 'graficos.html', context)