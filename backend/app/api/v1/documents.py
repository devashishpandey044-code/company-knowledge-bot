"""Document endpoints."""

import uuid

from fastapi import APIRouter, HTTPException, Response, UploadFile, status

from app.core.config import get_settings
from app.core.database import DbSession
from app.core.deps import AdminMember, CurrentMemberDep
from app.schemas.documents import DocumentResponse
from app.services import document_service
from app.storage.file_store import FileStoreDep, StorageError
from app.workers.queue import DocumentQueueDep

router = APIRouter(prefix="/documents", tags=["documents"])


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile,
    member: AdminMember,
    db: DbSession,
    store: FileStoreDep,
    queue: DocumentQueueDep,
) -> DocumentResponse:
    """Upload a PDF, DOCX, TXT or MD file (owners and admins only)."""
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)  # never read more than 1 byte over the limit
    try:
        return await document_service.upload_document(
            db,
            store,
            queue,
            org_id=member.org_id,
            uploaded_by=member.user.id,
            filename=file.filename or "document",
            data=data,
        )
    except document_service.FileTooLargeError:
        raise HTTPException(
            status_code=413, detail=f"File is larger than {get_settings().max_upload_mb} MB"
        ) from None
    except document_service.UnsupportedFileError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from None
    except document_service.DuplicateDocumentError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="This file has already been uploaded"
        ) from None
    except StorageError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="File storage is unavailable. Please try again later.",
        ) from None


@router.get("", response_model=list[DocumentResponse])
async def list_documents(member: CurrentMemberDep, db: DbSession) -> list[DocumentResponse]:
    """All documents in YOUR organization, newest first."""
    return await document_service.list_org_documents(db, member.org_id)


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID, member: CurrentMemberDep, db: DbSession
) -> DocumentResponse:
    """One document's details and processing status."""
    try:
        return await document_service.get_org_document(db, member.org_id, document_id)
    except document_service.DocumentNotFoundError:
        raise _not_found() from None


@router.post("/{document_id}/reprocess", response_model=DocumentResponse)
async def reprocess_document(
    document_id: uuid.UUID, member: AdminMember, db: DbSession, queue: DocumentQueueDep
) -> DocumentResponse:
    """Run processing again, e.g. after a failure (owners and admins only)."""
    try:
        return await document_service.reprocess_org_document(db, queue, member.org_id, document_id)
    except document_service.DocumentNotFoundError:
        raise _not_found() from None
    except document_service.DocumentBusyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Document is being processed right now"
        ) from None


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID, member: AdminMember, db: DbSession, store: FileStoreDep
) -> Response:
    """Delete a document and its stored file (owners and admins only)."""
    try:
        await document_service.delete_org_document(db, store, member.org_id, document_id)
    except document_service.DocumentNotFoundError:
        raise _not_found() from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
