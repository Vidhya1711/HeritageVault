import tempfile
from pathlib import Path
import config, database, seed_data
from heritagevault.services.exhibition_readiness import assess_artifact_readiness, assess_collection_readiness

# Create a temporary database with sample data
tmp = Path(tempfile.mkdtemp(prefix='exhibit_test_'))
db = tmp / 'test.db'
database.init_database(db)
seed_data.seed_database(db)

# Test single artifact assessment
result = assess_artifact_readiness(1, db_path=str(db), as_of='2026-06-30')
print('Single artifact assessment:')
print(f'  Score: {result["score"]}')
print(f'  Eligibility: {result["eligibility"]}')
print(f'  Positive factors: {len(result["positive_factors"])}')
print(f'  Negative factors: {len(result["negative_factors"])}')
print(f'  Conflicts: {len(result["conflicts"])}')
print(f'  Recommendation: {result["recommendation"][:80]}...')

# Test collection assessment
collection = assess_collection_readiness(db_path=str(db), as_of='2026-06-30')
print()
print('Collection assessment:')
print(f'  Total: {collection["total_artifacts"]}')
print(f'  Ready: {collection["ready"]}')
print(f'  Ready with conditions: {collection["ready_with_conditions"]}')
print(f'  Not ready: {collection["not_ready"]}')
print(f'  Requires review: {collection["requires_review"]}')
print(f'  Average score: {collection["average_score"]}')