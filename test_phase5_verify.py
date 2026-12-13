import tempfile
from pathlib import Path
import database, seed_data
from heritagevault.services.exhibition_readiness import assess_artifact_readiness, assess_collection_readiness, ELIGIBILITY_READY, ELIGIBILITY_NOT_READY

# Create temp DB
tmp = Path(tempfile.mkdtemp(prefix='exhibit_test_'))
db = tmp / 'test.db'
database.init_database(db)
seed_data.seed_database(db)

# Test with artifact 1
result = assess_artifact_readiness(1, db_path=str(db), as_of='2026-06-30')
print('Single artifact assessment:')
print(f'  Score: {result["score"]}')
print(f'  Eligibility: {result["eligibility"]}')
print(f'  Positive factors: {len(result["positive_factors"])}')
print(f'  Negative factors: {len(result["negative_factors"])}')
print(f'  Conflicts: {len(result["conflicts"])}')
print(f'  Recommendation: {result["recommendation"][:80]}...')

# Test with a non-existent artifact
result2 = assess_artifact_readiness(9999, db_path=str(db), as_of='2026-06-30')
print()
print('Non-existent artifact assessment:')
print(f'  Score: {result2["score"]}')
print(f'  Eligibility: {result2["eligibility"]}')

# Test collection
col = assess_collection_readiness(db_path=str(db), as_of='2026-06-30')
print()
print('Collection assessment:')
print(f'  Total: {col["total_artifacts"]}')
print(f'  Ready: {col["ready"]}')
print(f'  Ready with conditions: {col["ready_with_conditions"]}')
print(f'  Not ready: {col["not_ready"]}')
print(f'  Requires review: {col["requires_review"]}')
print(f'  Average score: {col["average_score"]}')

# Test eligibility categories
print()
print(f'ELIGIBILITY_READY = {ELIGIBILITY_READY}')
print(f'ELIGIBILITY_NOT_READY = {ELIGIBILITY_NOT_READY}')