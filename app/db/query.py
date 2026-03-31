from pydantic import BaseModel

class QueryRequest(BaseModel):
    query: str
    tenant_id: str