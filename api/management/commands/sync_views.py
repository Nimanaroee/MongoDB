from django.core.management.base import BaseCommand
from apscheduler.schedulers.blocking import BlockingScheduler
from pymongo import UpdateOne
from bson import ObjectId
import logging
from api.redis_connection import redis_client
from api.db_connection import papers_collection

logging.basicConfig()
logging.getLogger('apscheduler').setLevel(logging.WARNING)


def sync_redis_to_mongo():

    if not redis_client or not papers_collection.database.client:
        print("Database or Redis connection not available")
        return

    self_stdout = Command.stdout 
    
    try:
        paper_view_keys = list(redis_client.scan_iter("paper_views:*"))
        
        if not paper_view_keys:
            self_stdout.write("No new views to sync.")
            return

        pipe = redis_client.pipeline()
        for key in paper_view_keys:
            pipe.getset(key, 0)
        
        old_counts = pipe.execute()

        bulk_operations = []
        synced_papers_count = 0
        
        for i, key in enumerate(paper_view_keys):
            views_to_sync_str = old_counts[i]
            
            if not views_to_sync_str or int(views_to_sync_str) == 0:
                continue

            views_to_sync = int(views_to_sync_str)
            paper_id_str = key.split(':')[1]
            
            operation = UpdateOne(
                {'_id': ObjectId(paper_id_str)},
                {'$inc': {'views': views_to_sync}}
            )
            bulk_operations.append(operation)
            synced_papers_count += 1

        if bulk_operations:
            self_stdout.write(f"Found {synced_papers_count} papers with new views. Syncing with MongoDB...")
            result = papers_collection.bulk_write(bulk_operations)
            self_stdout.write(
                f"MongoDB bulk write result: Matched={result.matched_count}, Modified={result.modified_count}"
            )
        else:
            self_stdout.write("No views greater than zero found to sync.")

    except Exception as e:
        self_stdout.write(f"An error occurred during sync: {e}", style_func=Command.style.ERROR)

    self_stdout.write("--- Synchronization job finished ---")


class Command(BaseCommand):
    help = 'Runs a background scheduler to sync paper views from Redis to MongoDB periodically.'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # این کار اجازه می‌دهد تابع sync_redis_to_mongo به متدهای استایل‌دهی دسترسی داشته باشد
        Command.stdout = self.stdout
        Command.style = self.style

    def handle(self, *args, **options):
        scheduler = BlockingScheduler(timezone="UTC")
        
        scheduler.add_job(sync_redis_to_mongo, 'interval', minutes=10, id='sync_job', replace_existing=True)
        
        sync_redis_to_mongo()
        
        try:
            scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            self.stdout.write(self.style.WARNING("\nScheduler stopped."))
            scheduler.shutdown()