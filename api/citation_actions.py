from .db_connection import citations_collection
from bson import ObjectId

def add_citations_for_paper(paper_id, cited_paper_ids_list):

    if not cited_paper_ids_list:
        return True 


    documents_to_insert = []
    for cited_id_str in cited_paper_ids_list:
        try:
            document = {
                "paper_id": paper_id, 
                "cited_paper_id": ObjectId(cited_id_str) 
            }
            documents_to_insert.append(document)
        except Exception:
            print(f"Warning: Invalid ObjectId format for citation: {cited_id_str}")
            continue 

    if not documents_to_insert:
        return False

    try:
        citations_collection.insert_many(documents_to_insert)
        return True
    except Exception as e:
        print(f"Error adding citations: {e}")
        return False


def count_citations_for_paper(paper_id):

    try:
        count = citations_collection.count_documents({
            "cited_paper_id": ObjectId(paper_id)
        })
        return count
    except Exception as e:
        print(f"Error counting citations for paper {paper_id}: {e}")
        return 0