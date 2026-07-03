from django.contrib import admin
from django.utils.translation import gettext_lazy as _
from datetime import datetime
from .models import Pessoa, Abordagem, Atendimento, Usuario, AbordagemSocial

# ---------------------------
# Admin Pessoa
# ---------------------------
@admin.register(Pessoa)
class PessoaAdmin(admin.ModelAdmin):
    list_display = (
        'nome_completo',
        'cpf_formatado',
        'idade_display',
        'cidade_origem',
        'sexo_display',
        'estado_civil_display',
        'escolaridade_display',
        'data_cadastro',
        'tracos_fisicos_display',
    )
    
    list_filter = (
        'sexo',
        'estado_civil',
        'escolaridade',
        'cadastro_unico',
        'bolsa_familia',
        'bpc_loas',
        'data_cadastro',
        ('motivos_situacao_rua', admin.ChoicesFieldListFilter),
    )
    
    search_fields = (
        'nome_completo', 'apelido', 'cpf', 'nis',
        'cidade_origem', 'contato_familiar_nome'
    )
    
    readonly_fields = ('data_cadastro', 'idade_display')
    
    fieldsets = (
        (_('Informações Pessoais'), {
            'fields': (
                'nome_completo', 'apelido', 'sexo',
                'data_nascimento', 'idade_display', 'estado_civil',
                'cpf', 'nis'
            )
        }),
        (_('Aparência e Identificação'), {
            'fields': ('tracos_fisicos', 'foto')
        }),
        (_('Origem e Situação'), {
            'fields': ('cidade_origem', 'motivos_situacao_rua', 'escolaridade')
        }),
        (_('Benefícios e Programas Sociais'), {
            'fields': ('cadastro_unico', 'bolsa_familia', 'bpc_loas')
        }),
        (_('Contatos e Informações Adicionais'), {
            'fields': ('contato_familiar', 'contato_familiar_nome', 'data_abordagem', 'observacoes', 'data_cadastro')
        }),
    )
    
    @admin.display(description=_('CPF'))
    def cpf_formatado(self, obj):
        if obj.cpf and len(obj.cpf) == 11:
            return f"{obj.cpf[:3]}.{obj.cpf[3:6]}.{obj.cpf[6:9]}-{obj.cpf[9:]}"
        return "-"
    
    @admin.display(description=_('Idade'))
    def idade_display(self, obj):
        idade = obj.calcular_idade() if hasattr(obj, 'calcular_idade') else None
        return f"{idade} anos" if idade is not None else "-"
    
    @admin.display(description=_('Sexo'))
    def sexo_display(self, obj):
        return obj.get_sexo_display() if obj.sexo else "-"
    
    @admin.display(description=_('Estado Civil'))
    def estado_civil_display(self, obj):
        return obj.get_estado_civil_display() if obj.estado_civil else "-"
    
    @admin.display(description=_('Escolaridade'))
    def escolaridade_display(self, obj):
        return obj.get_escolaridade_display() if obj.escolaridade else "-"
    
    @admin.display(description=_('Traços Físicos'))
    def tracos_fisicos_display(self, obj):
        if obj.tracos_fisicos:
            return (obj.tracos_fisicos[:50] + "...") if len(obj.tracos_fisicos) > 50 else obj.tracos_fisicos
        return "-"

# ---------------------------
# Admin Abordagem
# ---------------------------
@admin.register(Abordagem)
class AbordagemAdmin(admin.ModelAdmin):
    list_display = ('data_abordagem', 'local_abordagem_display', 'numero_pessoas_atendidas')
    list_filter = ('data_abordagem', 'local_abordagem')
    search_fields = ('observacoes',)
    date_hierarchy = 'data_abordagem'
    
    @admin.display(description=_('Local da Abordagem'))
    def local_abordagem_display(self, obj):
        return obj.get_local_abordagem_display() if obj.local_abordagem else "-"

# ---------------------------
# Admin Atendimento
# ---------------------------
@admin.register(Atendimento)
class AtendimentoAdmin(admin.ModelAdmin):
    list_display = ('pessoa', 'data_atendimento', 'tipo_atendimento_display', 'encaminhamentos_resumo')
    list_filter = ('data_atendimento', 'tipo_atendimento')
    search_fields = ('pessoa__nome_completo', 'observacoes', 'encaminhamentos')
    date_hierarchy = 'data_atendimento'
    raw_id_fields = ('pessoa',)
    
    @admin.display(description=_('Tipo de Atendimento'))
    def tipo_atendimento_display(self, obj):
        return obj.get_tipo_atendimento_display() if obj.tipo_atendimento else "-"
    
    @admin.display(description=_('Encaminhamentos'))
    def encaminhamentos_resumo(self, obj):
        if obj.encaminhamentos:
            return (obj.encaminhamentos[:50] + "...") if len(obj.encaminhamentos) > 50 else obj.encaminhamentos
        return "-"

# ---------------------------
# Admin Usuario
# ---------------------------
@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'tipo_usuario_display', 'is_active', 'is_staff', 'date_joined')
    list_filter = ('tipo_usuario', 'is_active', 'is_staff', 'is_superuser', 'date_joined')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    readonly_fields = ('date_joined', 'last_login')
    
    @admin.display(description=_('Tipo de Usuário'))
    def tipo_usuario_display(self, obj):
        return obj.get_tipo_usuario_display() if obj.tipo_usuario else "-"

# ---------------------------
# Admin Abordagem Social
# ---------------------------
@admin.register(AbordagemSocial)
class AbordagemSocialAdmin(admin.ModelAdmin):
    list_display = (
        'mes_ano_display', 'idade', 'sexo_display', 'trabalho_infantil',
        'exploracao_sexual', 'drogas_menores', 'drogas_adultos', 'migrante',
        'quantidade_abordagens'
    )
    
    list_filter = (
        'ano', 'mes', 'sexo', 'trabalho_infantil', 'exploracao_sexual',
        'drogas_menores', 'drogas_adultos', 'migrante'
    )
    
    @admin.display(description=_('Período'))
    def mes_ano_display(self, obj):
        try:
            return datetime(obj.ano, obj.mes, 1).strftime("%m/%Y")
        except Exception:
            return f"{obj.mes}/{obj.ano}"
    
    @admin.display(description=_('Sexo'))
    def sexo_display(self, obj):
        return obj.get_sexo_display() if obj.sexo else "-"

# ---------------------------
# Configurações Globais do Admin
# ---------------------------
admin.site.site_header = _("Sistema de Cadastro Social")
admin.site.site_title = _("Administração do Sistema")
admin.site.index_title = _("Painel de Administração")
