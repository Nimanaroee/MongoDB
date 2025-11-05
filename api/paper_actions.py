from .db_connection import papers_collection
from .citation_actions import add_citations_for_paper 
from bson.errors import InvalidId
from bson import ObjectId
from datetime import datetime
import pymongo

def create_paper(title, authors, abstract, publication_date, journal_conference, keywords, uploaded_by_id, citations_list):
    try:
        iso_date = datetime.strptime(publication_date, "%Y-%m-%d")
    except ValueError:
        print("Invalid date format. Please use YYYY-MM-DD.")
        return None

    paper_document = {
        "title": title,
        "authors": authors,
        "abstract": abstract,
        "publication_date": iso_date,
        "journal_conference": journal_conference,
        "keywords": keywords,
        "uploaded_by": ObjectId(uploaded_by_id),
        "views": 0
    }
    
    try:
        result = papers_collection.insert_one(paper_document)
        new_paper_id = result.inserted_id
        if citations_list:
            add_citations_for_paper(paper_id=new_paper_id, cited_paper_ids_list=citations_list)
        return new_paper_id
        
    except Exception as e:
        print(f"Error creating paper: {e}")
        return None

def find_paper_by_id(paper_id):
    try:
        return papers_collection.find_one({"_id": ObjectId(paper_id)})
    except Exception:
        return None

def check_papers_exist(paper_ids_list):

    if not paper_ids_list:
        return True  

    try:
        object_ids = [ObjectId(pid) for pid in paper_ids_list]
    except InvalidId:
        return False 

    count = papers_collection.count_documents({'_id': {'$in': object_ids}})
    
    return count == len(object_ids)

def search_papers(search_term, sort_by, order):
    query_filter = {}
    projection = {
        'title': 1,
        'authors': 1,
        'publication_date': 1,
        'journal_conference': 1,
        'keywords': 1,
    }

    sort_direction = pymongo.DESCENDING if order == 'desc' else pymongo.ASCENDING

    if search_term:
        query_filter = {'$text': {'$search': search_term}}
        projection['score'] = {'$meta': 'textScore'}

    if search_term and sort_by == 'relevance':
        sort_key = [('score', {'$meta': 'textScore'})]
    else:
        sort_key = [('publication_date', sort_direction)]

    try:
        cursor = papers_collection.find(query_filter, projection).sort(sort_key)
        
        results = []
        for paper in cursor:
            results.append({
                "id": str(paper['_id']),
                "title": paper.get('title'),
                "authors": paper.get('authors'),
                "publication_date": paper.get('publication_date').strftime('%Y-%m-%d') if paper.get('publication_date') else None,
                "journal_conference": paper.get('journal_conference'),
                "keywords": paper.get('keywords')
            })
        return results
    except Exception as e:
        print(f"Error during paper search: {e}")
        return []
    
def check_paper_validation(title, authors, abstract, publication_date, journal_conference, keywords):
    if not title or len(title) > 200:
        return False
    if len(authors) > 5 or len(authors) < 1:
        return False
    for author in authors:
        if len(author) > 100:
            return False
    if len(abstract) > 1000:
        return False
    publication_date
    if len(journal_conference) > 200:
        return False
    if len(keywords) > 5 or len(keywords) < 1:
        return False
    for keyword in keywords:
        if len(keyword) > 50:
            return False
    return True
