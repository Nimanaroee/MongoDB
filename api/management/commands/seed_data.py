import random
import bcrypt
from django.core.management.base import BaseCommand
from faker import Faker
from datetime import datetime
from bson import ObjectId

from api.db_connection import users_collection, papers_collection, citations_collection
from api.redis_connection import redis_client

class Command(BaseCommand):

    def add_arguments(self, parser):
        parser.add_argument(
            '--clean',
            action='store_true',
            help='Wipe the existing data before seeding.',
        )

    def handle(self, *args, **options):
        if options['clean']:
            self.stdout.write(self.style.WARNING("Wiping existing data..."))
            users_collection.delete_many({})
            papers_collection.delete_many({})
            citations_collection.delete_many({})
            if redis_client:
                redis_client.delete('usernames')
            self.stdout.write(self.style.SUCCESS("Data wiped successfully."))

        faker = Faker()

        self.stdout.write("Seeding database...")

        self.stdout.write("Generating 100 users...")
        users_to_insert = []
        user_ids = []
        generated_usernames = set()

        departments = ["Computer Science", "Physics", "Mathematics", "Biology", "Chemistry", "Engineering", "Literature", "History"]

        while len(users_to_insert) < 100:
            username = faker.user_name()
            if not (3 <= len(username) <= 20) or username in generated_usernames:
                continue 

            generated_usernames.add(username)
            password = faker.password(length=random.randint(8, 12)).encode('utf-8')
            hashed_password = bcrypt.hashpw(password, bcrypt.gensalt()).decode('utf-8')
            
            user_doc = {
                "_id": ObjectId(),
                "username": username,
                "name": faker.name(),
                "email": faker.email(),
                "password": hashed_password,
                "department": random.choice(departments)
            }
            users_to_insert.append(user_doc)
            user_ids.append(user_doc['_id'])
        
        users_collection.insert_many(users_to_insert)
        self.stdout.write(self.style.SUCCESS("Users generated."))

        self.stdout.write("Generating 1000 papers...")
        papers_to_insert = []
        paper_ids = []

        start_date = datetime(2015, 6, 5)
        end_date = datetime(2025, 6, 5)
        
        for _ in range(1000):
            paper_doc = {
                "_id": ObjectId(),
                "title": faker.sentence(nb_words=random.randint(6, 10))[:200],
                "authors": [faker.name() for _ in range(random.randint(1, 5))],
                "abstract": faker.paragraph(nb_sentences=random.randint(5, 10))[:1000],
                "publication_date": faker.date_time_between(start_date=start_date, end_date=end_date),
                "journal_conference": f"{faker.company()} {random.choice(['Journal', 'Conference', 'Symposium'])}",
                "keywords": [faker.word() for _ in range(random.randint(1, 5))],
                "uploaded_by": random.choice(user_ids),
                "views": 0
            }
            papers_to_insert.append(paper_doc)
            paper_ids.append(paper_doc['_id'])
            
        papers_collection.insert_many(papers_to_insert)
        self.stdout.write(self.style.SUCCESS("Papers generated."))

        self.stdout.write("Generating citations...")
        citations_to_insert = []
        for paper_id in paper_ids:
            other_paper_ids = [pid for pid in paper_ids if pid != paper_id]
            
            num_citations = random.randint(0, 5)
            if num_citations == 0:
                continue
            
            cited_papers = random.sample(other_paper_ids, min(num_citations, len(other_paper_ids)))
            
            for cited_paper_id in cited_papers:
                citation_doc = {
                    "paper_id": paper_id,
                    "cited_paper_id": cited_paper_id
                }
                citations_to_insert.append(citation_doc)

        if citations_to_insert:
            citations_collection.insert_many(citations_to_insert)
        self.stdout.write(self.style.SUCCESS("Citations generated."))

        self.stdout.write("Updating Redis username hash...")
        if redis_client:
            pipe = redis_client.pipeline()
            for username in generated_usernames:
                pipe.hset('usernames', username, 1)
            pipe.execute()
            self.stdout.write(self.style.SUCCESS("Redis updated"))
        else:
            self.stdout.write(self.style.WARNING("Redis not available"))

        self.stdout.write(self.style.SUCCESS("Database seeding completed"))