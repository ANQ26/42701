from django.urls import path
from . import views

app_name = 'budgets'

urlpatterns = [
    path('', views.BudgetListView.as_view(), name='budget-list'),
    path('create/', views.BudgetCreateView.as_view(), name='budget-create'),
    path('summary/', views.BudgetSummaryView.as_view(), name='budget-summary'),
    path('warnings/', views.BudgetWarningListView.as_view(), name='budget-warning-list'),
    path('warnings/<int:pk>/resolve/', views.BudgetWarningResolveView.as_view(), name='budget-warning-resolve'),
    path('transactions/', views.BudgetTransactionListView.as_view(), name='budget-transaction-list'),
    path('transactions/<int:pk>/', views.BudgetTransactionListView.as_view(), name='budget-transaction-detail'),
    path('<int:pk>/', views.BudgetDetailView.as_view(), name='budget-detail'),
]
