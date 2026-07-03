from django.apps import AppConfig

class CadastroConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'cadastro'
    verbose_name = "Cadastro Social"  # Nome amigável no Django Admin

    def ready(self):
        """
        Método chamado quando o app é carregado.
        Ideal para registrar signals ou executar inicializações do app.
        """
        # Exemplo: importar signals
        # from . import signals
        pass
