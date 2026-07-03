# urls.py
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views

from . import views

# ---------------------- CONSTANTES ---------------------- #
APP_NAME = 'seas'

# ---------------------- URLS ---------------------- #
urlpatterns = [
    # ==================== AUTENTICAÇÃO ====================
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('cadastro_usuario/', views.cadastro_usuario, name='cadastro_usuario'),
    
    # ==================== PÁGINAS PRINCIPAIS ====================
    path('', views.pagina_inicial, name='pagina_inicial'),
    path('quem-somos/', views.quem_somos, name='quem_somos'),
    path('legislacoes/', views.legislacoes, name='legislacoes'),
    path('monitoramento/', views.monitoramento, name='monitoramento'),
    
    # ==================== GESTÃO DE PESSOAS ====================
    # CRUD Completo
    path('cadastro/', views.cadastro_pessoa, name='cadastro_pessoa'),
    path('banco_dados/', views.banco_de_dados, name='banco_dados'),
    path('detalhes/<int:pk>/', views.detalhes_pessoa, name='detalhes_pessoa'),
    path('editar/<int:pk>/', views.editar_pessoa, name='editar_pessoa'),
    path('excluir/<int:pk>/', views.excluir_pessoa, name='excluir_pessoa'),
    
    # ==================== FAMILIARES ====================
    path('cadastro_familiares/', views.cadastro_familiares, name='cadastro_familiares'),
    path('api/familiar/<int:pk>/', views.api_familiar, name='api_familiar'),
    
    # ==================== ATENDIMENTOS ====================
    path('atendimentos/', views.listar_atendimentos, name='listar_atendimentos'),
    path('atendimentos/criar/', views.criar_atendimento, name='criar_atendimento'),
    path('atendimentos/editar/<int:pk>/', views.editar_atendimento, name='editar_atendimento'),
    path('atendimentos/excluir/<int:pk>/', views.excluir_atendimento, name='excluir_atendimento'),
    path('banco_atendimentos/', views.banco_atendimentos, name='banco_atendimentos'),
    
    # ==================== ABORDAGENS ====================
    path('abordagens/', views.abordagens_lista, name='abordagens_lista'),
    path('abordagens/adicionar/', views.adicionar_abordagem, name='adicionar_abordagem'),
    path('abordagens/editar/<int:id>/', views.editar_abordagem, name='editar_abordagem'),
    path('abordagens/deletar/<int:id>/', views.deletar_abordagem, name='deletar_abordagem'),
    
    # ==================== BUSCA ATIVA ====================
    path('busca-ativa/', views.formulario_busca_ativa, name='formulario_busca_ativa'),
    
    # ==================== ENCAMINHAMENTOS ====================
    path('encaminhamentos/', views.lista_encaminhamentos, name='lista_encaminhamentos'),
    path('encaminhamentos/novo/', views.novo_encaminhamento, name='novo_encaminhamento'),
    path('encaminhamentos/editar/<int:pk>/', views.editar_encaminhamento, name='editar_encaminhamento'),
    path('encaminhamentos/excluir/<int:pk>/', views.excluir_encaminhamento, name='excluir_encaminhamento'),
    path('encaminhamentos/detalhes/<int:pk>/', views.detalhes_encaminhamento, name='detalhes_encaminhamento'),
    path('encaminhamentos/atualizar-status/<int:pk>/', views.atualizar_status_encaminhamento, name='atualizar_status_encaminhamento'),
    path('encaminhamentos/relatorio/', views.relatorio_encaminhamentos, name='relatorio_encaminhamentos'),
    
    # ==================== RELATÓRIOS ====================
    path('relatorio_rede/', views.relatorio_rede, name='relatorio_rede'),
    path('relatorio_seas/', views.relatorio_seas, name='relatorio_seas'),
    path('relatorio_encaminhamentos/', views.relatorio_encaminhamentos, name='relatorio_encaminhamentos'),
    
    # ==================== GRÁFICOS E ESTATÍSTICAS ====================
    path('graficos/', views.graficos, name='graficos'),
    
    # ==================== GERAÇÃO DE TRABALHO E RENDA ====================
    path('geracao_trabalho_renda/', views.geracao_trabalho_renda, name='geracao_trabalho_renda'),
    
    # ==================== GESTÃO DE USUÁRIOS ====================
    path('listar_usuarios/', views.listar_usuarios, name='listar_usuarios'),
    
    # ==================== UTILITÁRIOS ====================
    path('sucesso/', views.sucesso_view, name='sucesso'),
    path('sucesso/', views.sucesso, name='sucesso_view'),
]

# ==================== MEDIA FILES (DESENVOLVIMENTO) ====================
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)