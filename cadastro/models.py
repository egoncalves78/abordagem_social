from django.db import models
from django.utils.timezone import now
from datetime import date
import re
from django.core.exceptions import ValidationError
from validate_docbr import CPF
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _
from django.conf import settings

# -------------------------------
# Validação de CPF
# -------------------------------
cpf_validator = CPF()

def limpar_cpf(value):
    """Remove caracteres não numéricos do CPF"""
    return re.sub(r'\D', '', value)

def validar_cpf(value):
    """Valida se o CPF é válido"""
    if not value:
        return
    
    cpf_numeros = limpar_cpf(value)
    if not cpf_validator.validate(cpf_numeros):
        raise ValidationError(_("CPF inválido. Verifique os números informados."))

# -------------------------------
# Usuário
# -------------------------------
class Usuario(AbstractUser):
    USER_TYPES = [
        ('SEAS', 'SEAS'),
        ('CONVIDADO', 'Convidado'),
        ('REDE_SOCIOASSISTENCIAL', 'Rede Socioassistencial'),
    ]
    
    tipo_usuario = models.CharField(
        max_length=30,
        choices=USER_TYPES,
        default='CONVIDADO',
        verbose_name=_("Tipo de Usuário")
    )

    def __str__(self):
        return f"{self.username} ({self.get_tipo_usuario_display()})"

    class Meta:
        verbose_name = _("Usuário")
        verbose_name_plural = _("Usuários")

from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.timezone import now
from datetime import date

# Funções auxiliares (coloque no mesmo arquivo ou em utils.py)
def limpar_cpf(cpf):
    """Remove caracteres não numéricos do CPF."""
    return ''.join(filter(str.isdigit, cpf)) if cpf else cpf

def validar_cpf(value):
    """Validador simples de CPF (pode ser substituído por validador oficial)."""
    cpf = limpar_cpf(value)
    if len(cpf) not in [11, 0]:
        from django.core.exceptions import ValidationError
        raise ValidationError(_("CPF inválido"))
    return value


class Pessoa(models.Model):
    """Representa um indivíduo atendido pelo serviço socioassistencial (CREAS, etc)."""

    # -------------------------------
    # Choices
    # -------------------------------
    ESCOLARIDADE_CHOICES = [
        ('NAO_INFORMADO', _('Não Informado')),
        ('NAO_ALFABETIZADO', _('Não alfabetizado')),
        ('ALFABETIZADO_SEM_SERIE', _('Alfabetizado sem série concluída')),
        ('FUNDAMENTAL_INC', _('Fundamental Incompleto')),
        ('FUNDAMENTAL_COM', _('Fundamental Completo')),
        ('MEDIO_INC', _('Médio Incompleto')),
        ('MEDIO_COM', _('Médio Completo')),
        ('CURSO_TECNICO', _('Curso Técnico')),
        ('SUPERIOR_INC', _('Superior Incompleto')),
        ('SUPERIOR_COM', _('Superior Completo')),
        ('DOUTORADO', _('Doutorado')),
    ]

    ESTADO_CIVIL_CHOICES = [
        ('SOLTEIRO', _('Solteiro(a)')),
        ('CASADO', _('Casado(a)')),
        ('UN_EST', _('União Estável')),
        ('SEPARADO', _('Separado(a)')),
        ('DIVORCIADO', _('Divorciado(a)')),
        ('VIUVO', _('Viúvo(a)')),
        ('NAO_INF', _('Não informado')),
        ('OUTRO', _('Outro')),
    ]

    SEXO_CHOICES = [
        ('MASCULINO', _('Masculino')),
        ('FEMININO', _('Feminino')),
        ('OUTRO', _('Outro')),
        ('NAO_INFORMADO', _('Não Informado')),
    ]

    MOTIVOS_SITUACAO_RUA_CHOICES = [
        ('DESEMPREGO', _('Desemprego e dificuldades financeiras')),
        ('POBREZA_EXTREMA', _('Pobreza extrema')),
        ('TRABALHO_INFORMAL', _('Trabalho informal ou subemprego')),
        ('FALTA_HABITACAO', _('Falta de moradia adequada')),
        ('DESASTRES_DESPEJO', _('Desastres naturais ou despejo forçado')),
        ('FOME_INSEGURANCA_ALIMENTAR', _('Insegurança alimentar / fome')),
        ('ENDIVIDAMENTO', _('Endividamento ou dificuldades financeiras severas')),
        ('CONFLITOS_FAMILIARES', _('Conflitos familiares')),
        ('VIOLENCIA_DOMESTICA', _('Violência doméstica ou abuso')),
        ('LGBTFOBIA', _('Rejeição ou violência por identidade sexual/gênero')),
        ('REJEICAO_FAMILIAR', _('Abandono ou afastamento familiar')),
        ('ISOLAMENTO_SOCIAL', _('Isolamento social ou falta de redes de apoio')),
        ('VIOLENCIA_INSTITUCIONAL', _('Violência ou discriminação institucional')),
        ('DOENCA_FISICA', _('Problemas de saúde física crônicos')),
        ('DOENCA_MENTAL', _('Transtornos mentais ou psiquiátricos')),
        ('DEFICIENCIA', _('Pessoa com deficiência física, sensorial ou intelectual')),
        ('DEPENDENCIA_QUIMICA', _('Dependência química ou alcoolismo')),
        ('EGRESSO_PRISIONAL', _('Egresso do sistema prisional')),
        ('EGRESSO_ABRIGO', _('Egresso de abrigo ou acolhimento')),
        ('CRIMINALIDADE', _('Histórico criminal')),
        ('PROCESSOS_JUDICIAIS', _('Processos judiciais / restrições legais')),
        ('DESIGUALDADE_ACESSO_SERVICOS', _('Dificuldade de acesso a serviços públicos')),
        ('MIGRACAO_FORCADA', _('Migração ou deslocamento forçado')),
        ('DESASTRES_CLIMATICOS', _('Impacto de desastres climáticos')),
        ('OUTROS', _('Outros motivos não especificados')),
    ]

    # -------------------------------
    # Campos principais
    # -------------------------------
    nome_completo = models.CharField(max_length=255, verbose_name=_("Nome Completo"))
    apelido = models.CharField(max_length=100, blank=True, null=True, verbose_name=_("Apelido"))
    sexo = models.CharField(max_length=15, choices=SEXO_CHOICES, blank=True, null=True, verbose_name=_("Sexo"))
    data_nascimento = models.DateField(blank=True, null=True, verbose_name=_("Data de Nascimento"))
    cidade_origem = models.CharField(max_length=100, blank=True, null=True, verbose_name=_("Cidade de Origem"))

    tracos_fisicos = models.TextField(blank=True, null=True, verbose_name=_("Traços Físicos"))
    cpf = models.CharField(max_length=14, unique=True, blank=True, null=True,
                           verbose_name=_("CPF"), validators=[validar_cpf])
    nis = models.CharField(max_length=20, blank=True, null=True, verbose_name=_("NIS"))

    # Programas Sociais
    cadastro_unico = models.BooleanField(default=False, verbose_name=_("Cadastro Único"))
    bolsa_familia = models.BooleanField(default=False, verbose_name=_("Bolsa Família"))
    bpc_loas = models.BooleanField(default=False, verbose_name=_("BPC/LOAS"))

    escolaridade = models.CharField(max_length=25, choices=ESCOLARIDADE_CHOICES,
                                    blank=True, null=True, default='NAO_INFORMADO', verbose_name=_("Escolaridade"))

    estado_civil = models.CharField(max_length=15, choices=ESTADO_CIVIL_CHOICES,
                                    default='NAO_INF', verbose_name=_("Estado Civil"))

    motivos_situacao_rua = models.CharField(
        max_length=60,
        choices=MOTIVOS_SITUACAO_RUA_CHOICES,
        blank=True,
        null=True,
        verbose_name='Motivo da Situação de Rua'
    )


    observacoes = models.TextField(blank=True, null=True, verbose_name=_("Observações"))
    data_cadastro = models.DateField(default=now, verbose_name=_("Data de Cadastro"))
    data_abordagem = models.DateField(blank=True, null=True, verbose_name=_("Data da Abordagem"))
    foto = models.ImageField(upload_to='fotos/', blank=True, null=True, verbose_name=_("Foto"))

    # Contato Familiar
    contato_familiar_nome = models.CharField(max_length=255, blank=True, null=True,
                                             verbose_name=_("Nome do contato familiar"))
    contato_familiar = models.CharField(max_length=255, blank=True, null=True,
                                        verbose_name=_("Contato Familiar"))

    # -------------------------------
    # Métodos
    # -------------------------------
    def calcular_idade(self):
        from datetime import date
        today = date.today()
        idade = today.year - self.data_nascimento.year
        if (today.month, today.day) < (self.data_nascimento.month, self.data_nascimento.day):
            idade -= 1
        return idade

    def clean(self):
        """Validações adicionais do modelo."""
        super().clean()
        if self.cpf:
            self.cpf = limpar_cpf(self.cpf)

    def save(self, *args, **kwargs):
        """Garante que validações sejam aplicadas ao salvar."""
        self.clean()
        super().save(*args, **kwargs)

from django.utils.translation import gettext_lazy as _

def __str__(self):
    # Garante que sempre retorna algo legível, mesmo se nome ou motivo estiverem vazios
    nome = self.nome_completo or _("Sem nome cadastrado")
    if self.motivos_situacao_rua:
        motivo = self.get_motivos_situacao_rua_display()
        return f"{nome} — {motivo}"
    return nome


    class Meta:
        verbose_name = _("Pessoa")
        verbose_name_plural = _("Pessoas")
        ordering = ["nome_completo"]

# -------------------------------
# Abordagem
# -------------------------------

class Abordagem(models.Model):

    LOCAL_CHOICES = [
        ('AREA_RURAL', _('Área Rural')),
        ('CENTRO', _('Centro')),
        ('CONJUNTO_FLORESTA', _('Conjunto Floresta')),
        ('CONJUNTO_RESIDENCIAL_MAUA', _('Conjunto Residencial Mauá')),
        ('CONJUNTO_VALE_AZUL', _('Conjunto Vale Azul')),
        ('ECOVALLEY_ECOLOGIC_CITY', _('Ecovalley Ecologic City')),
        ('JARDIM_ALPHAVILLE', _('Jardim Alphaville')),
        ('JARDIM_ANA_ELISA', _('Jardim Ana Elisa')),
        ('JARDIM_AURORA', _('Jardim Aurora')),
        ('JARDIM_AURORA_II', _('Jardim Aurora II')),
        ('JARDIM_AURORA_III', _('Jardim Aurora III')),
        ('JARDIM_CALIFORNIA', _('Jardim Califórnia')),
        ('JARDIM_CAMPO_BELO', _('Jardim Campo Belo')),
        ('JARDIM_CANADA', _('Jardim Canadá')),
        ('JARDIM_CASTELO', _('Jardim Castelo')),
        ('JARDIM_COMETA', _('Jardim Cometa')),
        ('JARDIM_CRUZEIRO', _('Jardim Cruzeiro')),
        ('JARDIM_DAS_TORRES', _('Jardim das Torres')),
        ('JARDIM_DOM_BOSCO', _('Jardim Dom Bosco')),
        ('JARDIM_DOS_IPES', _('Jardim dos Ipês')),
        ('JARDIM_ESCALA', _('Jardim Escala')),
        ('JARDIM_ESPERANCA_I', _('Jardim Esperança I')),
        ('JARDIM_ESPERANCA_II', _('Jardim Esperança II')),
        ('JARDIM_ESPERANCA_III', _('Jardim Esperança III')),
        ('JARDIM_ESPERANCA_IV', _('Jardim Esperança IV')),
        ('JARDIM_ESPLANADA', _('Jardim Esplanada')),
        ('JARDIM_EUROPA', _('Jardim Europa')),
        ('JARDIM_FRANCA', _('Jardim França')),
        ('JARDIM_GRALHA_AZUL', _('Jardim Gralha Azul')),
        ('JARDIM_HIGIENOPOLIS', _('Jardim Higienópolis')),
        ('JARDIM_IBIRAPUERA', _('Jardim Ibirapuera')),
        ('JARDIM_IMPERIAL', _('Jardim Imperial')),
        ('JARDIM_INDEPENDENCIA', _('Jardim Independência')),
        ('JARDIM_INDEPENDENCIA_II', _('Jardim Independência II')),
        ('JARDIM_INDEPENDENCIA_III', _('Jardim Independência III')),
        ('JARDIM_IPANEMA', _('Jardim Ipanema')),
        ('JARDIM_ITALIA', _('Jardim Itália')),
        ('JARDIM_ITAMARATI', _('Jardim Itamarati')),
        ('JARDIM_JAQUELINE', _('Jardim Jaqueline')),
        ('JARDIM_KUSUMOTO', _('Jardim Kusumoto')),
        ('JARDIM_LEBLON', _('Jardim Leblon')),
        ('JARDIM_MERCURIO', _('Jardim Mercúrio')),
        ('JARDIM_MONTE_CARMELO', _('Jardim Monte Carmelo')),
        ('JARDIM_MONTE_LIBANO', _('Jardim Monte Líbano')),
        ('JARDIM_MONTEREY', _('Jardim Monterey')),
        ('JARDIM_MONTREAL', _('Jardim Montreal')),
        ('JARDIM_NOVA_INDEPENDENCIA', _('Jardim Nova Independência')),
        ('JARDIM_NOVA_INDEPENDENCIA_I', _('Jardim Nova Independência I')),
        ('JARDIM_NOVA_INDEPENDENCIA_II', _('Jardim Nova Independência II')),
        ('JARDIM_NOVA_PAULISTA', _('Jardim Nova Paulista')),
        ('JARDIM_NOVA_SARANDI_I', _('Jardim Nova Sarandi I')),
        ('JARDIM_NOVA_SARANDI_II', _('Jardim Nova Sarandi II')),
        ('JARDIM_NOVA_SARANDI_III', _('Jardim Nova Sarandi III')),
        ('JARDIM_NOVO_BERTIOGA', _('Jardim Novo Bertioga')),
        ('JARDIM_NOVO_MUNDO', _('Jardim Novo Mundo')),
        ('JARDIM_ORIENTAL', _('Jardim Oriental')),
        ('JARDIM_OURO_VERDE_II', _('Jardim Ouro Verde II')),
        ('JARDIM_OURO_VERDE_III', _('Jardim Ouro Verde III')),
        ('JARDIM_OURO_VERDE_IV', _('Jardim Ouro Verde IV')),
        ('JARDIM_PANORAMA', _('Jardim Panorama')),
        ('JARDIM_PERIMETRAL', _('Jardim Perimetral')),
        ('JARDIM_PRIMAVERA', _('Jardim Primavera')),
        ('JARDIM_PRIMAVERAO', _('Jardim Primaverão')),
        ('JARDIM_REAL_II', _('Jardim Real II')),
        ('JARDIM_RIO_DE_JANEIRO', _('Jardim Rio de Janeiro')),
        ('JARDIM_SAO_MIGUEL', _('Jardim São Miguel')),
        ('JARDIM_SAO_PAULO', _('Jardim São Paulo')),
        ('JARDIM_SAO_PAULO_II', _('Jardim São Paulo II')),
        ('JARDIM_SARANDI_I', _('Jardim Sarandi I')),
        ('JARDIM_TRIANGULO', _('Jardim Triângulo')),
        ('JARDIM_TROPICAL', _('Jardim Tropical')),
        ('JARDIM_UNIVERSAL', _('Jardim Universal')),
        ('JARDIM_VERAO', _('Jardim Verão')),
        ('NOVO_PANORAMA', _('Novo Panorama')),
        ('PARQUE_ALVAMAR', _('Parque Alvamar')),
        ('PARQUE_ALVAMAR_II', _('Parque Alvamar II')),
        ('PARQUE_DA_GAVEA', _('Parque da Gávea')),
        ('PARQUE_INDUSTRIAL', _('Parque Industrial')),
        ('PARQUE_INDUSTRIAL_IV', _('Parque Industrial IV')),
        ('PARQUE_PIONEIROS', _('Parque Pioneiros')),
        ('PARQUE_RESIDENCIAL_BELA_VISTA', _('Parque Residencial Bela Vista')),
        ('PARQUE_RESIDENCIAL_BELA_VISTA_I', _('Parque Residencial Bela Vista I')),
        ('PARQUE_RESIDENCIAL_BELA_VISTA_II', _('Parque Residencial Bela Vista II')),
        ('PARQUE_RESIDENCIAL_BOM_PASTOR', _('Parque Residencial Bom Pastor')),
        ('PARQUE_RESIDENCIAL_NOVA_ALIANÇA', _('Parque Residencial Nova Aliança')),
        ('PARQUE_RESIDENCIAL_NOVO_CENTRO', _('Parque Residencial Novo Centro')),
        ('PARQUE_RESIDENCIAL_SANTANA', _('Parque Residencial Santana')),
        ('PARQUE_SAO_PEDRO', _('Parque São Pedro')),
        ('RESIDENCIAL_GOVERNADOR_JOSE_RICHA', _('Residencial Governador Jose Richa')),
        ('RESIDENCIAL_JALMAR', _('Residencial Jalmar')),
        ('RESIDENCIAL_SAO_JOSE', _('Residencial São José')),
        ('RESIDENCIAL_SAO_JOSE_III', _('Residencial São José III')),
        ('JD. SANTA_TEREZA', _('Jd. Santa Tereza')),
        ('VERA_CRUZ', _('Vera Cruz')),
    ]


    data_abordagem = models.DateField(verbose_name=_("Data da Abordagem"))
    local_abordagem = models.CharField(
        max_length=50, 
        choices=LOCAL_CHOICES,
        verbose_name=_("Local da Abordagem")
    )
    numero_pessoas_atendidas = models.PositiveIntegerField(
        verbose_name=_("Número de Pessoas Atendidas")
    )
    observacoes = models.TextField(blank=True, null=True, verbose_name=_("Observações"))

    def __str__(self):
        return f'{_("Abordagem em")} {self.data_abordagem} - {self.get_local_abordagem_display()}'

    class Meta:
        verbose_name = _("Abordagem")
        verbose_name_plural = _("Abordagens")
        ordering = ['-data_abordagem']

from django.db import models
from django.utils.timezone import now
from django.utils.translation import gettext_lazy as _
from django.conf import settings

class Atendimento(models.Model):
    TIPO_ATENDIMENTO_CHOICES = [
        ('CREAS', _('Demanda de CREAS')),
        ('SEAS', _('Demanda de SEAS')),
        ('POPRUA', _('Demanda de Centro Pop')),
        ('OUTRO', _('Outro')),
    ]

    PRIORIDADE_CHOICES = [
        ('BAIXA', _('Baixa')),
        ('NORMAL', _('Normal')),
        ('ALTA', _('Alta')),
        ('URGENTE', _('Urgente')),
    ]

    data_atendimento = models.DateField(default=now, verbose_name=_("Data do Atendimento"))
    hora_atendimento = models.TimeField(null=True, blank=True, verbose_name=_("Hora do Atendimento"))
    responsavel = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name=_("Responsável")
    )
    status_atendimento = models.CharField(max_length=50, default='Pendente', verbose_name=_("Status do Atendimento"))
    prioridade = models.CharField(
        max_length=10,
        choices=PRIORIDADE_CHOICES,
        default='NORMAL',
        verbose_name=_("Prioridade")
    )
    duracao = models.DurationField(null=True, blank=True, verbose_name=_("Duração"))
    
    assunto = models.CharField(max_length=255, verbose_name=_("Assunto"), blank=True, null=True)
    descricao = models.TextField(verbose_name=_("Descrição"), blank=True, null=True)
    encaminhamento = models.TextField(null=True, blank=True, verbose_name=_("Encaminhamento"))
    encaminhamentos = models.TextField(blank=True, null=True, verbose_name=_("Encaminhamentos Realizados"))
    observacoes = models.TextField(blank=True, null=True, verbose_name=_("Observações"))

    pessoa = models.ForeignKey(
        'Pessoa',
        on_delete=models.CASCADE,
        related_name='atendimentos',
        verbose_name=_("Pessoa Atendida")
    )
    
    tipo_atendimento = models.CharField(
        max_length=10,
        choices=TIPO_ATENDIMENTO_CHOICES,
        verbose_name=_("Tipo de Atendimento")
    )

    class Meta:
        verbose_name = _("Atendimento")
        verbose_name_plural = _("Atendimentos")
        ordering = ['-data_atendimento']

    def __str__(self):
        return f"{self.pessoa.nome_completo} - {self.data_atendimento} - {self.get_tipo_atendimento_display()}"

from django.db import models
from django.utils.timezone import now

class AtendimentoAnexo(models.Model):
    atendimento = models.ForeignKey(
        Atendimento,
        on_delete=models.CASCADE,
        related_name="anexos",
        verbose_name="Atendimento"
    )
    arquivo = models.FileField(upload_to="anexos/")
    enviado_em = models.DateTimeField(default=now)

    def __str__(self):
        return f"Anexo {self.id} - {self.atendimento}"


# -------------------------------
# Abordagem Social (para relatórios)
# -------------------------------
class AbordagemSocial(models.Model):
    SEXO_CHOICES = [
        ('M', _('Masculino')),
        ('F', _('Feminino')),
    ]
    
    # Dados de referência
    mes = models.IntegerField(verbose_name=_("Mês"))  # 1 a 12
    ano = models.IntegerField(verbose_name=_("Ano"))  # Ex: 2025

    # Dados de pessoa abordada (K1)
    idade = models.IntegerField(verbose_name=_("Idade"))
    sexo = models.CharField(
        max_length=1, 
        choices=SEXO_CHOICES,
        verbose_name=_("Sexo")
    )

    # Situações identificadas (K2 a K6)
    trabalho_infantil = models.BooleanField(
        default=False, 
        verbose_name=_("Trabalho Infantil")
    )
    exploracao_sexual = models.BooleanField(
        default=False, 
        verbose_name=_("Exploração Sexual")
    )
    drogas_menores = models.BooleanField(
        default=False,
        verbose_name=_("Uso de Drogas (Menores)")
    )
    drogas_adultos = models.BooleanField(
        default=False,
        verbose_name=_("Uso de Drogas (Adultos)")
    )
    migrante = models.BooleanField(
        default=False,
        verbose_name=_("Migrante")
    )

    # Volume de abordagens (L1)
    quantidade_abordagens = models.PositiveIntegerField(
        default=1,
        verbose_name=_("Quantidade de Abordagens")
    )

    def __str__(self):
        return f"{self.idade} anos - {self.get_sexo_display()} - {self.mes}/{self.ano}"

    class Meta:
        verbose_name = _("Abordagem Social")
        verbose_name_plural = _("Abordagens Sociais")
        ordering = ['ano', 'mes']
        
        
from django.db import models
from django.conf import settings  # <- Import necessário

LOCAL_BUSCA_OPCOES = [
        ('AREA_RURAL', _('Área Rural')),
        ('CENTRO', _('Centro')),
        ('CONJUNTO_FLORESTA', _('Conjunto Floresta')),
        ('CONJUNTO_RESIDENCIAL_MAUA', _('Conjunto Residencial Mauá')),
        ('CONJUNTO_VALE_AZUL', _('Conjunto Vale Azul')),
        ('ECOVALLEY_ECOLOGIC_CITY', _('Ecovalley Ecologic City')),
        ('JARDIM_ALPHAVILLE', _('Jardim Alphaville')),
        ('JARDIM_ANA_ELISA', _('Jardim Ana Elisa')),
        ('JARDIM_AURORA', _('Jardim Aurora')),
        ('JARDIM_AURORA_II', _('Jardim Aurora II')),
        ('JARDIM_AURORA_III', _('Jardim Aurora III')),
        ('JARDIM_CALIFORNIA', _('Jardim Califórnia')),
        ('JARDIM_CAMPO_BELO', _('Jardim Campo Belo')),
        ('JARDIM_CANADA', _('Jardim Canadá')),
        ('JARDIM_CASTELO', _('Jardim Castelo')),
        ('JARDIM_COMETA', _('Jardim Cometa')),
        ('JARDIM_CRUZEIRO', _('Jardim Cruzeiro')),
        ('JARDIM_DAS_TORRES', _('Jardim das Torres')),
        ('JARDIM_DOM_BOSCO', _('Jardim Dom Bosco')),
        ('JARDIM_DOS_IPES', _('Jardim dos Ipês')),
        ('JARDIM_ESCALA', _('Jardim Escala')),
        ('JARDIM_ESPERANCA_I', _('Jardim Esperança I')),
        ('JARDIM_ESPERANCA_II', _('Jardim Esperança II')),
        ('JARDIM_ESPERANCA_III', _('Jardim Esperança III')),
        ('JARDIM_ESPERANCA_IV', _('Jardim Esperança IV')),
        ('JARDIM_ESPLANADA', _('Jardim Esplanada')),
        ('JARDIM_EUROPA', _('Jardim Europa')),
        ('JARDIM_FRANCA', _('Jardim França')),
        ('JARDIM_GRALHA_AZUL', _('Jardim Gralha Azul')),
        ('JARDIM_HIGIENOPOLIS', _('Jardim Higienópolis')),
        ('JARDIM_IBIRAPUERA', _('Jardim Ibirapuera')),
        ('JARDIM_IMPERIAL', _('Jardim Imperial')),
        ('JARDIM_INDEPENDENCIA', _('Jardim Independência')),
        ('JARDIM_INDEPENDENCIA_II', _('Jardim Independência II')),
        ('JARDIM_INDEPENDENCIA_III', _('Jardim Independência III')),
        ('JARDIM_IPANEMA', _('Jardim Ipanema')),
        ('JARDIM_ITALIA', _('Jardim Itália')),
        ('JARDIM_ITAMARATI', _('Jardim Itamarati')),
        ('JARDIM_JAQUELINE', _('Jardim Jaqueline')),
        ('JARDIM_KUSUMOTO', _('Jardim Kusumoto')),
        ('JARDIM_LEBLON', _('Jardim Leblon')),
        ('JARDIM_MERCURIO', _('Jardim Mercúrio')),
        ('JARDIM_MONTE_CARMELO', _('Jardim Monte Carmelo')),
        ('JARDIM_MONTE_LIBANO', _('Jardim Monte Líbano')),
        ('JARDIM_MONTEREY', _('Jardim Monterey')),
        ('JARDIM_MONTREAL', _('Jardim Montreal')),
        ('JARDIM_NOVA_INDEPENDENCIA', _('Jardim Nova Independência')),
        ('JARDIM_NOVA_INDEPENDENCIA_I', _('Jardim Nova Independência I')),
        ('JARDIM_NOVA_INDEPENDENCIA_II', _('Jardim Nova Independência II')),
        ('JARDIM_NOVA_PAULISTA', _('Jardim Nova Paulista')),
        ('JARDIM_NOVA_SARANDI_I', _('Jardim Nova Sarandi I')),
        ('JARDIM_NOVA_SARANDI_II', _('Jardim Nova Sarandi II')),
        ('JARDIM_NOVA_SARANDI_III', _('Jardim Nova Sarandi III')),
        ('JARDIM_NOVO_BERTIOGA', _('Jardim Novo Bertioga')),
        ('JARDIM_NOVO_MUNDO', _('Jardim Novo Mundo')),
        ('JARDIM_ORIENTAL', _('Jardim Oriental')),
        ('JARDIM_OURO_VERDE_II', _('Jardim Ouro Verde II')),
        ('JARDIM_OURO_VERDE_III', _('Jardim Ouro Verde III')),
        ('JARDIM_OURO_VERDE_IV', _('Jardim Ouro Verde IV')),
        ('JARDIM_PANORAMA', _('Jardim Panorama')),
        ('JARDIM_PERIMETRAL', _('Jardim Perimetral')),
        ('JARDIM_PRIMAVERA', _('Jardim Primavera')),
        ('JARDIM_PRIMAVERAO', _('Jardim Primaverão')),
        ('JARDIM_REAL_II', _('Jardim Real II')),
        ('JARDIM_RIO_DE_JANEIRO', _('Jardim Rio de Janeiro')),
        ('JARDIM_SAO_MIGUEL', _('Jardim São Miguel')),
        ('JARDIM_SAO_PAULO', _('Jardim São Paulo')),
        ('JARDIM_SAO_PAULO_II', _('Jardim São Paulo II')),
        ('JARDIM_SARANDI_I', _('Jardim Sarandi I')),
        ('JARDIM_TRIANGULO', _('Jardim Triângulo')),
        ('JARDIM_TROPICAL', _('Jardim Tropical')),
        ('JARDIM_UNIVERSAL', _('Jardim Universal')),
        ('JARDIM_VERAO', _('Jardim Verão')),
        ('NOVO_PANORAMA', _('Novo Panorama')),
        ('PARQUE_ALVAMAR', _('Parque Alvamar')),
        ('PARQUE_ALVAMAR_II', _('Parque Alvamar II')),
        ('PARQUE_DA_GAVEA', _('Parque da Gávea')),
        ('PARQUE_INDUSTRIAL', _('Parque Industrial')),
        ('PARQUE_INDUSTRIAL_IV', _('Parque Industrial IV')),
        ('PARQUE_PIONEIROS', _('Parque Pioneiros')),
        ('PARQUE_RESIDENCIAL_BELA_VISTA', _('Parque Residencial Bela Vista')),
        ('PARQUE_RESIDENCIAL_BELA_VISTA_I', _('Parque Residencial Bela Vista I')),
        ('PARQUE_RESIDENCIAL_BELA_VISTA_II', _('Parque Residencial Bela Vista II')),
        ('PARQUE_RESIDENCIAL_BOM_PASTOR', _('Parque Residencial Bom Pastor')),
        ('PARQUE_RESIDENCIAL_NOVA_ALIANÇA', _('Parque Residencial Nova Aliança')),
        ('PARQUE_RESIDENCIAL_NOVO_CENTRO', _('Parque Residencial Novo Centro')),
        ('PARQUE_RESIDENCIAL_SANTANA', _('Parque Residencial Santana')),
        ('PARQUE_SAO_PEDRO', _('Parque São Pedro')),
        ('RESIDENCIAL_GOVERNADOR_JOSE_RICHA', _('Residencial Governador Jose Richa')),
        ('RESIDENCIAL_JALMAR', _('Residencial Jalmar')),
        ('RESIDENCIAL_SAO_JOSE', _('Residencial São José')),
        ('RESIDENCIAL_SAO_JOSE_III', _('Residencial São José III')),
        ('JD. SANTA_TEREZA', _('Jd. Santa Tereza')),
        ('VERA_CRUZ', _('Vera Cruz')),
]

class BuscaAtiva(models.Model):
    # Dados da Busca Ativa
    data_abordagem = models.DateField(verbose_name="Data da Abordagem")
    horario = models.TimeField(verbose_name="Horário")
    local_busca_ativa = models.CharField(max_length=100, choices=LOCAL_BUSCA_OPCOES)
    observacoes = models.TextField(blank=True, null=True)

    # Dados do Abordado
    nome = models.CharField(max_length=150)
    nome_social = models.CharField(max_length=150, blank=True, null=True)

    # Informações da Abordagem
    motivo = models.TextField()
    demanda = models.TextField(blank=True, null=True)
    encaminhamentos = models.TextField(blank=True, null=True)

    # Equipe Responsável
    tecnico = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="buscas_tecnico"
    )
    educador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="buscas_educador",
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Busca Ativa"
        verbose_name_plural = "Buscas Ativas"
        ordering = ['-data_abordagem', '-horario']

    def __str__(self):
        return f"{self.nome} - {self.data_abordagem}"


# models.py
from django.db import models
from cadastro.models import Pessoa

class Familiar(models.Model):
    pessoa = models.ForeignKey(Pessoa, on_delete=models.CASCADE, related_name='familiares')
    nome = models.CharField(max_length=255, default='Sem nome')
    parentesco = models.CharField(max_length=100, blank=True, null=True)
    data_nascimento = models.DateField(blank=True, null=True)
    observacoes = models.TextField(blank=True, null=True)
    data_cadastro = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nome} ({self.parentesco})"


from django.db import models
from django.utils import timezone

class Noticia(models.Model):
    titulo = models.CharField(max_length=300)
    resumo = models.TextField()
    link = models.URLField(unique=True)
    fonte = models.CharField(max_length=100)
    data_publicacao = models.DateField()
    pais = models.CharField(max_length=50, default='Brasil')
    icone = models.CharField(max_length=50, default='newspaper')
    ativa = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-data_publicacao']
        verbose_name = 'Notícia'
        verbose_name_plural = 'Notícias'

    def __str__(self):
        return self.titulo

class Estatistica(models.Model):
    titulo = models.CharField(max_length=200)
    valor = models.CharField(max_length=50)
    descricao = models.TextField()
    fonte = models.CharField(max_length=100)
    data_referencia = models.DateField()
    cor = models.CharField(max_length=20, default='primary')
    
    class Meta:
        ordering = ['-data_referencia']
        verbose_name = 'Estatística'
        verbose_name_plural = 'Estatísticas'
class Encaminhamento(models.Model):
    STATUS_CHOICES = [
        ('pendente', '📋 Pendente'),
        ('andamento', '🔄 Em Andamento'),
        ('concluido', '✅ Concluído'),
        ('cancelado', '❌ Cancelado'),
    ]
    
    TIPO_REDE_CHOICES = [
        ('saude', '🏥 Saúde'),
        ('assistencia_social', '🤝 Assistência Social'),
        ('educacao', '📚 Educação'),
        ('habitacao', '🏠 Habitação'),
        ('trabalho', '💼 Trabalho e Renda'),
        ('cultura', '🎭 Cultura'),
        ('esporte', '⚽ Esporte e Lazer'),
        ('justica', '⚖️ Justiça'),
        ('direitos_humanos', '🕊️ Direitos Humanos'),
        ('outros', '📌 Outros'),
    ]
    
    pessoa = models.ForeignKey('Pessoa', on_delete=models.CASCADE, related_name='encaminhamentos')
    data_encaminhamento = models.DateField(auto_now_add=True)
    tipo_rede = models.CharField('Tipo de Rede', max_length=50, choices=TIPO_REDE_CHOICES)
    nome_servico = models.CharField('Nome do Serviço/Órgão', max_length=200)
    responsavel = models.CharField('Responsável pelo Encaminhamento', max_length=200)
    contato = models.CharField('Contato (Telefone/Email)', max_length=200, blank=True)
    endereco_servico = models.TextField('Endereço do Serviço', blank=True)
    motivo = models.TextField('Motivo do Encaminhamento')
    observacoes = models.TextField('Observações', blank=True)
    status = models.CharField('Status', max_length=20, choices=STATUS_CHOICES, default='pendente')
    data_atualizacao = models.DateTimeField(auto_now=True)
    usuario_responsavel = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    prazo_estimado = models.DateField('Prazo Estimado para Retorno', null=True, blank=True)
    retorno_servico = models.TextField('Retorno do Serviço', blank=True)
    data_retorno = models.DateField('Data de Retorno', null=True, blank=True)
    
    class Meta:
        ordering = ['-data_encaminhamento']
        verbose_name = 'Encaminhamento'
        verbose_name_plural = 'Encaminhamentos'
    
    def __str__(self):
        return f"{self.pessoa.nome} - {self.get_tipo_rede_display()} - {self.data_encaminhamento}"