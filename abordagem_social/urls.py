from django.urls import path
from cadastro import views
from django.contrib import admin
from django.urls import path, include
urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.pagina_inicial, name='pagina_inicial'),
    path('', include('cadastro.urls')),  # garante que as URLs do app sejam encontradas
    path('admin/', admin.site.urls),

    # outras URLs...
]
