import pymongo
from django.core.management.base import BaseCommand
from api.db_connection import users_collection, papers_collection, citations_collection

class Command(BaseCommand):
    def handle(self, *args, **options):
        self.stdout.write("Creating database indexes...")

        try:
            users_collection.create_index(
                [("username", pymongo.ASCENDING)], 
                unique=True,
                name="username_unique_index"
            )

            papers_collection.create_index(
                [
                    ("title", pymongo.TEXT),
                    ("abstract", pymongo.TEXT),
                    ("keywords", pymongo.TEXT)
                ],
                name="papers_text_search_index"
            )
            self.stdout.write(self.style.SUCCESS("  - Papers index created successfully."))

            citations_collection.create_index(
                [("cited_paper_id", pymongo.ASCENDING)],
                name="citations_lookup_index"
            )
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"An error occurred: {e}"))