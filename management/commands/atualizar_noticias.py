import feedparser
import requests
from bs4 import BeautifulSoup
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import datetime, timedelta
from seu_app.models import Noticia, Estatistica

class Command(BaseCommand):
    help = 'Atualiza notícias sobre população em situação de rua'
    
    def handle(self, *args, **options):
        self.stdout.write('Iniciando atualização de notícias...')
        
        # Configurar fontes RSS
        fontes = [
            {
                'url': 'https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml',
                'fonte': 'Agência Brasil',
                'palavras_chave': ['situação de rua', 'moradores de rua', 'pessoas em situação de rua']
            },
            {
                'url': 'https://www.cnj.jus.br/feed/',
                'fonte': 'CNJ',
                'palavras_chave': ['pop rua', 'situação de rua', 'população em situação de rua']
            }
        ]
        
        for fonte in fontes:
            try:
                feed = feedparser.parse(fonte['url'])
                for entry in feed.entries[:10]:  # Últimas 10 notícias
                    titulo = entry.title.lower()
                    resumo = entry.summary.lower() if hasattr(entry, 'summary') else ''
                    
                    # Verificar se contém palavras-chave
                    for palavra in fonte['palavras_chave']:
                        if palavra in titulo or palavra in resumo:
                            # Salvar notícia
                            Noticia.objects.update_or_create(
                                link=entry.link,
                                defaults={
                                    'titulo': entry.title,
                                    'resumo': entry.summary[:200] + '...' if hasattr(entry, 'summary') else '',
                                    'fonte': fonte['fonte'],
                                    'data_publicacao': datetime(*entry.published_parsed[:6]) if hasattr(entry, 'published_parsed') else timezone.now(),
                                    'pais': 'Brasil',
                                    'icone': 'newspaper'
                                }
                            )
                            self.stdout.write(f'Notícia adicionada: {entry.title[:50]}...')
                            break
                            
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Erro na fonte {fonte["fonte"]}: {str(e)}'))
        
        self.stdout.write(self.style.SUCCESS('Atualização concluída!'))