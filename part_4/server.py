import os
from fastapi import FastAPI, HTTPException, Depends, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import logging

from document_storage import DocumentStorage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


app = FastAPI(
    title="虚拟文档系统",
    description="DRG 智能体系统的统一文档存储与管理服务",
    version="1.0.0"
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """记录 422 校验失败详情"""
    errors = exc.errors()
    body = await request.body()
    logger.warning(f"请求校验失败: {errors}")
    logger.warning(f"请求体: {body.decode('utf-8', errors='replace')[:500]}")
    return JSONResponse(
        status_code=422,
        content={"detail": errors}
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

storage = DocumentStorage()


API_KEY = os.getenv("DOC_SERVER_API_KEY", "dev-key-12345")


def verify_api_key(authorization: Optional[str] = Header(None)):
    if not API_KEY or API_KEY == "dev-key-12345":
        return True
    
    if not authorization:
        raise HTTPException(status_code=401, detail="缺少认证信息")
    
    token = authorization.replace("Bearer ", "").strip()
    if token != API_KEY:
        raise HTTPException(status_code=401, detail="认证失败")
    
    return True


class DocumentSubmitRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="文档标题")
    doc_type: str = Field(..., description="文档类型：requirement/design/test/drg_report/coverage")
    content: str = Field(..., min_length=1, description="文档内容（Markdown 格式）")
    generated_by: str = Field(..., min_length=1, max_length=50, description="生成智能体标识")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="额外元数据")
    related_docs: Optional[List[str]] = Field(default_factory=list, description="关联文档 ID 列表")


class DocumentQueryRequest(BaseModel):
    doc_type: Optional[str] = None
    generated_by: Optional[str] = None
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


@app.get("/")
async def root():
    return {
        "service": "虚拟文档系统",
        "version": "1.0.0",
        "status": "running"
    }


@app.post("/api/documents")
async def submit_document(
    request: DocumentSubmitRequest,
    auth: bool = Depends(verify_api_key)
):
    result = storage.submit_document(
        title=request.title,
        doc_type=request.doc_type,
        content=request.content,
        generated_by=request.generated_by,
        metadata=request.metadata,
        related_docs=request.related_docs
    )
    
    if result.get("success"):
        return result
    else:
        raise HTTPException(status_code=400, detail=result.get("error", "提交失败"))


@app.get("/api/documents")
async def list_documents(
    doc_type: Optional[str] = None,
    generated_by: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    auth: bool = Depends(verify_api_key)
):
    documents = storage.list_documents(
        doc_type=doc_type,
        generated_by=generated_by,
        limit=limit,
        offset=offset
    )
    
    return {"total": len(documents), "documents": documents}


@app.get("/api/documents/{doc_id}")
async def get_document(doc_id: str, auth: bool = Depends(verify_api_key)):
    doc = storage.get_document(doc_id)
    
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    
    return doc


@app.get("/api/documents/{doc_id}/relations")
async def get_document_relations(doc_id: str, auth: bool = Depends(verify_api_key)):
    doc = storage.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    
    relations = storage.get_relations(doc_id)
    return {"doc_id": doc_id, "relations": relations}


@app.get("/api/documents/{doc_id}/tree")
async def get_document_tree(doc_id: str, auth: bool = Depends(verify_api_key)):
    doc = storage.get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    
    tree = storage.get_document_tree(doc_id)
    return tree


@app.post("/api/documents/{doc_id}/archive")
async def archive_document(doc_id: str, auth: bool = Depends(verify_api_key)):
    result = storage.archive_document(doc_id)
    
    if result.get("success"):
        return result
    else:
        raise HTTPException(status_code=404, detail=result.get("error", "归档失败"))


@app.delete("/api/documents/{doc_id}")
async def delete_document(doc_id: str, auth: bool = Depends(verify_api_key)):
    result = storage.delete_document(doc_id)
    
    if result.get("success"):
        return result
    else:
        raise HTTPException(status_code=404, detail=result.get("error", "删除失败"))


@app.get("/api/stats")
async def get_stats(auth: bool = Depends(verify_api_key)):
    return storage.get_stats()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=5000)
