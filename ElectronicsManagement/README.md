# Electronics inventory API

Install dependencies with `python -m pip install -r requirements.txt`, then
run `python -m uvicorn app:app --reload` from this folder. Swagger UI is at
`http://localhost:8000/docs`.

Inventory is stored in `inventory.csv`. CSV files do not coordinate concurrent
writers: simultaneous requests can read the same stock level and overwrite
each other's updates. A production service should use a transactional database
with row-level locking or atomic stock updates.
