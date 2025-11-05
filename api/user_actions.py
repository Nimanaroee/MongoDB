from .db_connection import users_collection
from bson import ObjectId 
import bcrypt 
import re

def create_user(username, name, email, password, department):

    hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
    
    user_document = {
        "username": username,
        "name": name,
        "email": email,
        "password": hashed_password.decode('utf-8'), 
        "department": department
    }
    
    try:
        result = users_collection.insert_one(user_document)
        return result.inserted_id
    except Exception as e:
        print(f"Error: {e}")
        return None

def find_user_by_username(username):
    return users_collection.find_one({"username": username})

def find_user_by_id(user_id):
    try:
        return users_collection.find_one({"_id": ObjectId(user_id)})
    except Exception:
        return None

def check_user_password(user, password):
    if user and 'password' in user:
        return bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8'))
    return False

def check_user_validation(username, name, email, password, department):
    if len(username) < 3 or len(username) > 20:
        return False
    if len(name) > 100:
        return False
    if len(email) > 100 or not re.match(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$', email):
        return False
    if len(department) > 100:
        return False
    return True