# forms.py
from django import forms
from django.utils.timezone import now
from datetime import datetime
from django.core.exceptions import ValidationError
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import get_user_model

from .models import (
    Pessoa, Abordagem, Atendimento, Usuario, BuscaAtiva, 
    Encaminhamento, Familiar
)
from .models import validar_cpf, limpar_cpf

# --------------------------------
# CONSTANTES E UTILITÁRIOS
# --------------------------------
class FormMixin:
    """Mixin com validações comuns para formulários."""
    
    def validar_data_futura(self, data, campo_nome):
        """Valida se a data não é futura."""
        if data and data > now().date():
            raise forms.ValidationError(f"A {campo_nome} não pode ser no futuro.")
        return data
    
    def validar_data_intervalo(self, data_inicio, data_fim):
        """Valida se data_inicio não é maior que data_fim."""
        if data_inicio and data_fim and data_inicio > data_fim:
            raise forms.ValidationError("A data de início não pode ser maior que a data fim.")
        return data_inicio, data_fim


# --------------------------------
# FORMULÁRIO DE PESSOA
# --------------------------------
class PessoaForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Pessoa
        fields = '__all__'
        widgets = {
            'data_nascimento': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'data_cadastro': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'data_abordagem': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'observacoes': forms.Textarea(attrs={'rows': 4, 'class': 'form-control'}),
            'tracos_fisicos': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'estado_civil': forms.Select(attrs={'class': 'form-select'}),
            'sexo': forms.Select(attrs={'class': 'form-select'}),
            'escolaridade': forms.Select(attrs={'class': 'form-select'}),
            'motivos_situacao_rua': forms.Select(attrs={'class': 'form-select'}),
            'foto': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'nome_completo': 'Nome Completo',
            'nome_social': 'Nome Social',
            'apelido': 'Apelido',
            'cpf': 'CPF',
            'nis': 'NIS',
            'data_nascimento': 'Data de Nascimento',
            'sexo': 'Sexo',
            'estado_civil': 'Estado Civil',
            'escolaridade': 'Escolaridade',
            'cidade_origem': 'Cidade de Origem',
            'motivos_situacao_rua': 'Motivos da Situação de Rua',
            'contato_familiar_nome': 'Nome do Contato Familiar',
            'contato_familiar': 'Contato Familiar',
            'cadastro_unico': 'Cadastro Único',
            'bolsa_familia': 'Bolsa Família',
            'bpc_loas': 'BPC/LOAS',
            'data_cadastro': 'Data de Cadastro',
            'data_abordagem': 'Data da Abordagem',
            'observacoes': 'Observações',
            'tracos_fisicos': 'Traços Físicos',
            'foto': 'Foto',
        }
        help_texts = {
            'cpf': 'Digite apenas números. Ex: 12345678901',
            'nis': 'Número de Identificação Social',
            'contato_familiar': 'Telefone para contato com familiar',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk and 'data_cadastro' not in self.initial:
            self.initial['data_cadastro'] = now().date()
        
        # Marca campos obrigatórios com asterisco
        for field_name, field in self.fields.items():
            if field.required:
                field.label = f"{field.label} *"

    def clean_cpf(self):
        cpf = self.cleaned_data.get('cpf')
        if cpf:
            cpf_limpo = limpar_cpf(cpf)
            try:
                validar_cpf(cpf_limpo)
            except ValidationError as e:
                raise forms.ValidationError(str(e))
            
            queryset = Pessoa.objects.filter(cpf=cpf_limpo)
            if self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)
            
            if queryset.exists():
                raise forms.ValidationError("Este CPF já está cadastrado.")
            
            return cpf_limpo
        return cpf

    def clean_data_nascimento(self):
        data = self.cleaned_data.get('data_nascimento')
        return self.validar_data_futura(data, "data de nascimento")

    def clean_data_cadastro(self):
        data = self.cleaned_data.get('data_cadastro')
        return self.validar_data_futura(data, "data de cadastro")

    def clean_data_abordagem(self):
        data = self.cleaned_data.get('data_abordagem')
        return self.validar_data_futura(data, "data da abordagem")


# --------------------------------
# FORMULÁRIO DE ABORDAGEM
# --------------------------------
class AbordagemForm(FormMixin, forms.ModelForm):
    data_abordagem = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        initial=now().date,
        label="Data da Abordagem"
    )

    class Meta:
        model = Abordagem
        fields = ['data_abordagem', 'local_abordagem', 'numero_pessoas_atendidas', 'observacoes']
        widgets = {
            'local_abordagem': forms.Select(attrs={'class': 'form-select'}),
            'numero_pessoas_atendidas': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
                'placeholder': 'Quantas pessoas foram atendidas?'
            }),
            'observacoes': forms.Textarea(attrs={
                'rows': 4,
                'class': 'form-control',
                'placeholder': 'Detalhes relevantes sobre a abordagem...'
            }),
        }
        labels = {
            'data_abordagem': 'Data da Abordagem',
            'local_abordagem': 'Local da Abordagem',
            'numero_pessoas_atendidas': 'Número de Pessoas Atendidas',
            'observacoes': 'Observações',
        }

    def clean_data_abordagem(self):
        data = self.cleaned_data.get('data_abordagem')
        return self.validar_data_futura(data, "data da abordagem")

    def clean_numero_pessoas_atendidas(self):
        numero = self.cleaned_data.get('numero_pessoas_atendidas')
        if numero and numero < 1:
            raise forms.ValidationError("O número de pessoas atendidas deve ser pelo menos 1.")
        return numero


# --------------------------------
# FORMULÁRIO DE BUSCA ATIVA
# --------------------------------
class BuscaAtivaForm(FormMixin, forms.ModelForm):
    class Meta:
        model = BuscaAtiva
        fields = [
            'data_abordagem', 'horario', 'local_busca_ativa', 'observacoes',
            'nome', 'nome_social',
            'motivo', 'demanda', 'encaminhamentos',
            'tecnico', 'educador'
        ]
        widgets = {
            'data_abordagem': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'horario': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time',
            }),
            'local_busca_ativa': forms.Select(attrs={'class': 'form-select'}),
            'observacoes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Informações relevantes sobre a abordagem...'
            }),
            'nome': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nome completo'
            }),
            'nome_social': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nome social (se houver)'
            }),
            'motivo': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Motivo da abordagem'
            }),
            'demanda': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Demanda apresentada pelo abordado'
            }),
            'encaminhamentos': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Encaminhamentos realizados durante a abordagem'
            }),
            'tecnico': forms.Select(attrs={'class': 'form-select'}),
            'educador': forms.Select(attrs={'class': 'form-select'}),
        }
        labels = {
            'data_abordagem': 'Data da Abordagem',
            'horario': 'Horário',
            'local_busca_ativa': 'Local da Busca Ativa',
            'observacoes': 'Observações',
            'nome': 'Nome Completo',
            'nome_social': 'Nome Social',
            'motivo': 'Motivo da Abordagem',
            'demanda': 'Demanda Apresentada',
            'encaminhamentos': 'Encaminhamentos Realizados',
            'tecnico': 'Técnico Responsável',
            'educador': 'Orientador Social',
        }
        help_texts = {
            'observacoes': 'Informações adicionais sobre a abordagem.',
            'demanda': 'Descreva a demanda apresentada pelo abordado.',
            'encaminhamentos': 'Indique encaminhamentos realizados durante a abordagem.'
        }

    def clean_data_abordagem(self):
        data = self.cleaned_data.get('data_abordagem')
        return self.validar_data_futura(data, "data da abordagem")


# --------------------------------
# FORMULÁRIOS DE RELATÓRIO
# --------------------------------
class FiltroRelatorioForm(FormMixin, forms.Form):
    data_inicio = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        label="Data Início",
        required=True,
    )
    data_fim = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        label="Data Fim",
        required=True,
    )

    def clean(self):
        cleaned_data = super().clean()
        data_inicio = cleaned_data.get('data_inicio')
        data_fim = cleaned_data.get('data_fim')
        
        if data_inicio and data_fim:
            cleaned_data['data_inicio'], cleaned_data['data_fim'] = self.validar_data_intervalo(data_inicio, data_fim)
            data_inicio = self.validar_data_futura(data_inicio, "data de início")
            data_fim = self.validar_data_futura(data_fim, "data fim")
        
        return cleaned_data


class GerarPdfForm(forms.Form):
    data_inicio = forms.CharField(
        max_length=10,
        required=True,
        label="Data Início",
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'dd/mm/aaaa'
        })
    )
    data_fim = forms.CharField(
        max_length=10,
        required=True,
        label="Data Fim",
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'dd/mm/aaaa'
        })
    )

    def clean_data_inicio(self):
        return self._validar_data(self.cleaned_data['data_inicio'], "Data Início")

    def clean_data_fim(self):
        return self._validar_data(self.cleaned_data['data_fim'], "Data Fim")

    def _validar_data(self, data_str, campo_nome):
        try:
            data = datetime.strptime(data_str, "%d/%m/%Y").date()
            if data > now().date():
                raise ValidationError(f"{campo_nome} não pode ser no futuro.")
            return data
        except ValueError:
            raise ValidationError(f"{campo_nome} inválida. Use o formato dd/mm/yyyy.")

    def clean(self):
        cleaned_data = super().clean()
        data_inicio = cleaned_data.get('data_inicio')
        data_fim = cleaned_data.get('data_fim')

        if data_inicio and data_fim and data_inicio > data_fim:
            raise ValidationError("A data de início não pode ser maior que a data fim.")

        return cleaned_data


class RelatorioForm(FormMixin, forms.Form):
    data_inicio = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        label='Data de Início',
        required=True,
    )
    data_fim = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        label='Data de Fim',
        required=True,
    )
    tipo_relatorio = forms.ChoiceField(
        choices=[
            ('', 'Selecione o tipo...'),
            ('pessoas', 'Relatório de Pessoas'),
            ('atendimentos', 'Relatório de Atendimentos'),
            ('abordagens', 'Relatório de Abordagens'),
            ('encaminhamentos', 'Relatório de Encaminhamentos'),
        ],
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='Tipo de Relatório'
    )

    def clean(self):
        cleaned_data = super().clean()
        data_inicio = cleaned_data.get('data_inicio')
        data_fim = cleaned_data.get('data_fim')
        
        if data_inicio and data_fim:
            cleaned_data['data_inicio'], cleaned_data['data_fim'] = self.validar_data_intervalo(data_inicio, data_fim)
            data_inicio = self.validar_data_futura(data_inicio, "data de início")
            data_fim = self.validar_data_futura(data_fim, "data fim")
        
        return cleaned_data


# --------------------------------
# FORMULÁRIO DE ATENDIMENTO
# --------------------------------
class AtendimentoForm(FormMixin, forms.ModelForm):
    # Usando as choices do modelo
    prioridade = forms.ChoiceField(
        choices=Atendimento.PRIORIDADE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        initial='NORMAL',
        label="Prioridade"
    )
    
    data_atendimento = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        initial=now,
        label="Data do Atendimento"
    )
    
    tipo_atendimento = forms.ChoiceField(
        choices=Atendimento.TIPO_ATENDIMENTO_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label="Tipo de Atendimento"
    )
    
    pessoa = forms.ModelChoiceField(
        queryset=Pessoa.objects.all().order_by('nome_completo'),
        widget=forms.Select(attrs={'class': 'form-select'}),
        label="Pessoa Atendida",
        empty_label="Selecione uma pessoa..."
    )
    
    status_atendimento = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        initial='Pendente',
        label="Status do Atendimento",
        required=False,
        help_text="Status atual do atendimento (Pendente, Em Andamento, Concluído, Cancelado)"
    )
    
    duracao = forms.CharField(
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'HH:MM:SS (ex: 01:30:00)'
        }),
        required=False,
        label="Duração",
        help_text="Formato: HH:MM:SS"
    )
    
    observacoes = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Descreva as observações do atendimento...'
        }),
        required=False,
        label="Observações"
    )
    
    encaminhamentos = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Descreva os encaminhamentos realizados...'
        }),
        required=False,
        label="Encaminhamentos Realizados"
    )

    class Meta:
        model = Atendimento
        fields = [
            'data_atendimento',
            'hora_atendimento',
            'pessoa',
            'tipo_atendimento',
            'status_atendimento',
            'prioridade',
            'duracao',
            'assunto',
            'descricao',
            'observacoes',
            'encaminhamentos',
        ]
        labels = {
            'data_atendimento': 'Data do Atendimento',
            'hora_atendimento': 'Hora do Atendimento',
            'pessoa': 'Pessoa Atendida',
            'tipo_atendimento': 'Tipo de Atendimento',
            'status_atendimento': 'Status',
            'prioridade': 'Prioridade',
            'duracao': 'Duração',
            'assunto': 'Assunto',
            'descricao': 'Descrição',
            'observacoes': 'Observações',
            'encaminhamentos': 'Encaminhamentos',
        }
        widgets = {
            'hora_atendimento': forms.TimeInput(attrs={
                'type': 'time',
                'class': 'form-control'
            }),
            'assunto': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Assunto principal do atendimento'
            }),
            'descricao': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Descrição detalhada do atendimento'
            }),
        }

    def clean_data_atendimento(self):
        data = self.cleaned_data.get('data_atendimento')
        return self.validar_data_futura(data, "data de atendimento")
    
    def clean_duracao(self):
        duracao = self.cleaned_data.get('duracao')
        if duracao:
            try:
                # Tenta converter para timedelta
                from datetime import timedelta
                partes = duracao.split(':')
                if len(partes) == 3:
                    h, m, s = map(int, partes)
                    return timedelta(hours=h, minutes=m, seconds=s)
                elif len(partes) == 2:
                    h, m = map(int, partes)
                    return timedelta(hours=h, minutes=m)
                else:
                    raise ValidationError("Formato inválido. Use HH:MM:SS ou HH:MM")
            except ValueError:
                raise ValidationError("Formato inválido. Use números. Ex: 01:30:00")
        return duracao


# --------------------------------
# FORMULÁRIO DE FAMILIAR
# --------------------------------
class FamiliarForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Familiar
        fields = ['pessoa', 'nome', 'parentesco', 'data_nascimento', 'observacoes']
        widgets = {
            'pessoa': forms.Select(attrs={'class': 'form-select'}),
            'nome': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nome completo do familiar'}),
            'parentesco': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Pai, Mãe, Irmão...'}),
            'data_nascimento': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Observações sobre o familiar'}),
        }
        labels = {
            'pessoa': 'Pessoa Referência',
            'nome': 'Nome do Familiar',
            'parentesco': 'Parentesco',
            'data_nascimento': 'Data de Nascimento',
            'observacoes': 'Observações',
        }

    def clean_data_nascimento(self):
        data = self.cleaned_data.get('data_nascimento')
        return self.validar_data_futura(data, "data de nascimento")


# --------------------------------
# FORMULÁRIOS DE USUÁRIO
# --------------------------------
class UsuarioForm(UserCreationForm):
    tipo_usuario = forms.ChoiceField(
        choices=Usuario.USER_TYPES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label="Tipo de Usuário"
    )
    
    class Meta:
        model = Usuario
        fields = ["username", "email", "first_name", "last_name", "tipo_usuario", "password1", "password2"]
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'tipo_usuario': 'Tipo de Usuário',
            'first_name': 'Nome',
            'last_name': 'Sobrenome',
            'username': 'Nome de Usuário',
            'email': 'E-mail',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password1'].help_text = (
            "A senha deve conter pelo menos 8 caracteres, "
            "não pode ser muito comum e não pode conter apenas números."
        )
        self.fields['username'].help_text = (
            "Obrigatório. 150 caracteres ou menos. "
            "Letras, números e @/./+/-/_ apenas."
        )
        self.fields['password1'].widget.attrs['class'] = 'form-control'
        self.fields['password2'].widget.attrs['class'] = 'form-control'

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email:
            queryset = Usuario.objects.filter(email=email)
            if self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)
            
            if queryset.exists():
                raise forms.ValidationError("Este email já está cadastrado.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data.get('email')
        if commit:
            user.save()
        return user


class UsuarioEditForm(forms.ModelForm):
    tipo_usuario = forms.ChoiceField(
        choices=Usuario.USER_TYPES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label="Tipo de Usuário"
    )

    class Meta:
        model = Usuario
        fields = ["username", "email", "first_name", "last_name", "tipo_usuario", "is_active"]
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'tipo_usuario': 'Tipo de Usuário',
            'first_name': 'Nome',
            'last_name': 'Sobrenome',
            'is_active': 'Usuário Ativo',
        }

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email:
            queryset = Usuario.objects.filter(email=email)
            if self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)
            
            if queryset.exists():
                raise forms.ValidationError("Este email já está cadastrado.")
        return email


# --------------------------------
# FORMULÁRIO DE ENCAMINHAMENTO
# --------------------------------
class EncaminhamentoForm(FormMixin, forms.ModelForm):
    class Meta:
        model = Encaminhamento
        fields = [
            'pessoa', 'tipo_rede', 'nome_servico', 'responsavel',
            'contato', 'endereco_servico', 'motivo', 'observacoes',
            'prazo_estimado', 'status'
        ]
        widgets = {
            'pessoa': forms.Select(attrs={'class': 'form-control'}),
            'tipo_rede': forms.Select(attrs={'class': 'form-control'}),
            'nome_servico': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ex: CRAS Centro, UBS Jardim...'
            }),
            'responsavel': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nome do profissional responsável'
            }),
            'contato': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '(44) 99999-9999 / email@dominio.com'
            }),
            'endereco_servico': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Endereço completo do serviço'
            }),
            'motivo': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Descreva detalhadamente o motivo do encaminhamento'
            }),
            'observacoes': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Informações adicionais relevantes'
            }),
            'prazo_estimado': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date'
            }),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }
        labels = {
            'pessoa': 'Pessoa Encaminhada',
            'tipo_rede': 'Tipo de Rede',
            'nome_servico': 'Nome do Serviço',
            'responsavel': 'Responsável pelo Encaminhamento',
            'contato': 'Contato do Serviço',
            'endereco_servico': 'Endereço do Serviço',
            'motivo': 'Motivo do Encaminhamento',
            'observacoes': 'Observações',
            'prazo_estimado': 'Prazo Estimado',
            'status': 'Status',
        }
        help_texts = {
            'contato': 'Telefone e/ou e-mail do serviço',
            'prazo_estimado': 'Data prevista para retorno/desfecho',
        }

    def clean_prazo_estimado(self):
        data = self.cleaned_data.get('prazo_estimado')
        if data:
            return self.validar_data_futura(data, "prazo estimado")
        return data