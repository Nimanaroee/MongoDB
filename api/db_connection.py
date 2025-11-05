import pymongo
from django.conf import settings

try:
    client = pymongo.MongoClient(settings.MONGO_URI)
    

    db = client[settings.MONGO_DB_NAME]
    
    users_collection = db['users']
    papers_collection = db['papers']
    citations_collection = db['citations']


except pymongo.errors.ConnectionFailure as e:
    print(f"Could'nt connect to MongoDB: {e}")

    client = None
    db = None
    users_collection = None
    papers_collection = None
    citations_collection = None