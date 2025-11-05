from django.urls import path
from .views import signup_view, login_view, papers_view, paper_detail_view

urlpatterns = [
    # مسیر برای ثبت نام کاربر
    path('signup', signup_view, name='signup'),
    path('login', login_view, name='login'),
    path('papers', papers_view, name='papers'),
    path('papers/<str:paper_id>', paper_detail_view, name='paper_detail'),
]