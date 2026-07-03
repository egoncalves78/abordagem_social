# signals.py
import logging
from django.contrib.auth.models import Group, User
from django.db.models.signals import post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)

DEFAULT_GROUP_NAME = 'visitantes'  # Grupo padrão configurável

@receiver(post_save, sender=User)
def add_to_default_group(sender, instance, created, **kwargs):
    """
    Adiciona automaticamente novos usuários ao grupo padrão.
    """
    if created:
        try:
            # Obtém ou cria o grupo padrão
            default_group, _ = Group.objects.get_or_create(name=DEFAULT_GROUP_NAME)
            
            # Adiciona o usuário ao grupo, evitando duplicidade
            if not instance.groups.filter(name=default_group.name).exists():
                instance.groups.add(default_group)
                logger.info(f"Usuário '{instance.username}' adicionado ao grupo '{DEFAULT_GROUP_NAME}' automaticamente.")
        except Exception as e:
            logger.error(f"Erro ao adicionar usuário '{instance.username}' ao grupo '{DEFAULT_GROUP_NAME}': {e}")
