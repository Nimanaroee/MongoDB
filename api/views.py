from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from datetime import datetime
import json
import re
from .user_actions import create_user, find_user_by_username, check_user_password, find_user_by_id, check_user_validation
from .paper_actions import create_paper, check_papers_exist, search_papers, find_paper_by_id, check_paper_validation
from .citation_actions import count_citations_for_paper
from .redis_connection import redis_client

@csrf_exempt 
def signup_view(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'wrong method!'}, status=405)

    try:
        data = json.loads(request.body)
        username = data.get('username')
        name = data.get('name')
        email = data.get('email')
        password = data.get('password')
        department = data.get('department')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'invalid JSON format'}, status=400)

    if not all([username, name, email, password, department]):
        return JsonResponse({'error': 'missing required fields'}, status=400)
    
    if not re.match(r'^\w{3,20}$', username):
        return JsonResponse({'error': 'username must be 3-20'}, status=400)
    
    if len(password) < 8:
        return JsonResponse({'error': 'password must be at least 8 '}, status=400)
    
    if not check_user_validation(username, name, email, password, department):
        return JsonResponse({'error': 'invalid input'}, status=400)

    if redis_client:
        if redis_client.hexists('usernames', username):
            return JsonResponse({'error': 'Username already exist'}, status=409)
    else:
        return JsonResponse({'error': 'Cache service is currently unavailable'}, status=503)

    new_user_id = create_user(username, name, email, password, department)
    
    if not new_user_id:
        return JsonResponse({'error': 'Failed to create user, username might be taken'}, status=409)

    redis_client.hset('usernames', username, 1)

    return JsonResponse({ 'message': 'User registered', 'user_id': str(new_user_id) }, status=201)


@csrf_exempt
def login_view(request):
    if request.method != 'POST':
        return JsonResponse({'error': 'wrong method!'}, status=405)

    try:
        data = json.loads(request.body)
        username = data.get('username')
        password = data.get('password')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'invalid JSON format'}, status=400)

    if not username or not password:
        return JsonResponse({'error': 'username and password are required'}, status=400)

    user = find_user_by_username(username)

    if not user or not check_user_password(user, password):
        return JsonResponse({'error': 'invalid username or password'}, status=401)
    
    return JsonResponse({
        'message': 'Login successful',
        'user_id': str(user['_id'])
    }, status=200)

@csrf_exempt
def papers_view(request):
    if request.method == 'POST':
        return papers_post_view(request)
    if request.method == 'GET':
        return papers_get_view(request) 
    return JsonResponse({'error': f'Method {request.method} not allowed'}, status=405)

def papers_post_view(request):

    user_id = request.headers.get('X-User-ID')
    if not user_id:
        return JsonResponse({'error': 'X-User-ID header is required'}, status=401)
    
    user = find_user_by_id(user_id)
    if not user:
        return JsonResponse({'error': 'Invalid user ID'}, status=401)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON format'}, status=400)

    required_fields = ['title', 'authors', 'abstract', 'publication_date', 'journal_conference', 'keywords']
    if not all(field in data for field in required_fields):
        return JsonResponse({'error': 'Missing required fields'}, status=400)

    if not (1 <= len(data.get('authors', [])) <= 5) or not (1 <= len(data.get('keywords', [])) <= 5):
        return JsonResponse({'error': 'Authors and keywords must have between 1 and 5 items.'}, status=400)
    
    try:
        datetime.strptime(data['publication_date'], "%Y-%m-%d")
    except ValueError:
        return JsonResponse({'error': 'Invalid date format. Please use YYYY-MM-DD.'}, status=400)

    citations_list = data.get('citations', [])
    if not isinstance(citations_list, list) or len(citations_list) > 5:
        return JsonResponse({'error': 'Citations must be a list with up to 5 items.'}, status=400)

    if citations_list:
        if not check_papers_exist(citations_list):
            return JsonResponse({'error': 'One or more cited paper IDs are invalid or not found'}, status=404)
        if user_id in citations_list:
             return JsonResponse({'error': 'A paper cannot cite itself.'}, status=400)


    new_paper_id = create_paper(
        title=data['title'],
        authors=data['authors'],
        abstract=data['abstract'],
        publication_date=data['publication_date'],
        journal_conference=data['journal_conference'],
        keywords=data['keywords'],
        uploaded_by_id=user_id, 
        citations_list=citations_list
    )

    if not new_paper_id:
        return JsonResponse({'error': 'Failed to create paper'}, status=500) 

    return JsonResponse({
        'message': 'Paper uploaded',
        'paper_id': str(new_paper_id)
    }, status=201)


def papers_get_view(request):
    search_term = request.GET.get('search', '')
    sort_by_param = request.GET.get('sort_by', 'relevance')
    order = request.GET.get('order', 'desc')

    if sort_by_param not in ['publication_date', 'relevance']:
        return JsonResponse({'error': "Invalid 'sort_by' parameter. Use 'publication_date' or 'relevance'."}, status=400)
    if order not in ['asc', 'desc']:
        return JsonResponse({'error': "Invalid 'order' parameter. Use 'asc' or 'desc'."}, status=400)
        
    sort_by = sort_by_param if search_term else 'publication_date'

    cache_key = f"search:{search_term}:{sort_by}:{order}"
    
    if redis_client:
        try:
            cached_results = redis_client.get(cache_key)
            if cached_results:
                print("Cache HIT")
                return JsonResponse({'papers': json.loads(cached_results)}, status=200)
        except Exception as e:
            print(f"Redis error: {e}")

    print("Cache MISS!")
    papers_list = search_papers(search_term, sort_by, order)

    if redis_client:
        try:
            redis_client.setex(cache_key, 300, json.dumps(papers_list))
        except Exception as e:
            print(f"Redis error on setex: {e}")

    return JsonResponse({'papers': papers_list}, status=200)


@csrf_exempt
def paper_detail_view(request, paper_id):
    if request.method != 'GET':
        return JsonResponse({'error': 'Only GET'}, status=405)

    views_count = 0
    if redis_client:
        try:
            redis_key = f"paper_views:{paper_id}"
            views_count = redis_client.incr(redis_key)
        except Exception as e:
            print(f"Redis error on INCR: {e}")
    
    paper = find_paper_by_id(paper_id)

    if not paper:
        return JsonResponse({'error': 'Paper not found'}, status=404)

    citation_count = count_citations_for_paper(paper_id)

    response_data = {
        "id": str(paper['_id']),
        "title": paper.get('title'),
        "authors": paper.get('authors'),
        "abstract": paper.get('abstract'),
        "publication_date": paper.get('publication_date').strftime('%Y-%m-%d') if paper.get('publication_date') else None,
        "journal_conference": paper.get('journal_conference'),
        "keywords": paper.get('keywords'),
        "citation_count": citation_count,
        "views": int(views_count) 
    }

    return JsonResponse(response_data, status=200)