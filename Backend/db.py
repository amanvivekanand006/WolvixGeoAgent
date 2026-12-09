import logging

from pymongo import AsyncMongoClient

import config

log = logging.getLogger(__name__)

if not config.MONGO_URI:
    log.warning("MONGO_URI / mongo_db is not set. Results will not be saved.")

# Short timeout so a down database never makes a request hang for 30 seconds.
# AsyncMongoClient connects lazily, so importing this module never fails.
client = AsyncMongoClient(
    config.MONGO_URI or "mongodb://localhost:27017",
    serverSelectionTimeoutMS=5000,
    tz_aware=True,
)

db = client[config.DB_NAME]

analyses_col = db.analyses                      # one document per /api/analyze run
google_data_col = db.google_data_collection     # one document per prompt checked on Google
competitors_col = db.competitor_analyses        # one document per /api/competitors run
reports_col = db.reports                        # one document per /api/reports job


async def close_db():
    await client.close()