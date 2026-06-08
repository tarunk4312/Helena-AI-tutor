"""Enhanced PDF text extraction utilities with better processing."""
from io import BytesIO
import warnings
import re
from typing import Optional

from fastapi import HTTPException

try:
    from pypdf import PdfReader
except ImportError:
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=DeprecationWarning, module="PyPDF2")
        from PyPDF2 import PdfReader


MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_EXTRACTED_CHARS = 50_000  # Increased for better context


def clean_pdf_text(text: str) -> str:
    """Clean and normalize extracted PDF text"""
    if not text:
        return ""
    
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Remove page numbers and headers/footers patterns
    text = re.sub(r'\b\d+\s*\|\s*Page\b', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\bPage\s+\d+\s+of\s+\d+\b', '', text, flags=re.IGNORECASE)
    
    # Normalize line breaks
    text = re.sub(r'\n\s*\n\s*\n+', '\n\n', text)
    
    return text.strip()


def extract_topics_from_pdf(text: str) -> list:
    """Extract potential topics/chapters from PDF text"""
    topics = []
    
    # Look for chapter/section patterns
    patterns = [
        r'(?:Chapter|Section|Unit|Lesson|Topic)\s+\d+[:\-\s]+([^\n]{5,80})',
        r'^\d+\.\s+([A-Z][^\n]{5,80})',
        r'^([A-Z][A-Z\s]{5,80})$',  # All caps headings
    ]
    
    for pattern in patterns:
        matches = re.findall(pattern, text, re.MULTILINE)
        for match in matches:
            cleaned = match.strip()
            if cleaned and len(cleaned) > 5 and cleaned not in topics:
                topics.append(cleaned)
    
    return topics[:20]  # Limit to 20 topics


def read_pdf_text(contents: bytes, max_chars: int = MAX_EXTRACTED_CHARS) -> str:
    """
    Extract and clean text from PDF with enhanced processing.
    
    Args:
        contents: PDF file bytes
        max_chars: Maximum characters to extract
        
    Returns:
        Cleaned text content from PDF
        
    Raises:
        HTTPException: If PDF is too large or cannot be parsed
    """
    if len(contents) > MAX_PDF_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"PDF file too large. Maximum size is {MAX_PDF_BYTES // (1024 * 1024)} MB.",
        )
    
    try:
        pdf_reader = PdfReader(BytesIO(contents))
        
        # Check if PDF is encrypted
        if pdf_reader.is_encrypted:
            try:
                pdf_reader.decrypt('')
            except Exception:
                raise HTTPException(
                    status_code=400,
                    detail="PDF is password-protected. Please provide an unencrypted PDF."
                )
        
        text_content = ""
        total_pages = len(pdf_reader.pages)
        
        # Extract text from all pages
        for page_num, page in enumerate(pdf_reader.pages):
            try:
                page_text = page.extract_text() or ""
                text_content += page_text + "\n\n"
                
                # Stop if we've extracted enough
                if len(text_content) >= max_chars:
                    break
                    
            except Exception as e:
                # Log but continue with other pages
                print(f"Warning: Could not extract text from page {page_num + 1}: {e}")
                continue
        
        # Clean the extracted text
        text_content = clean_pdf_text(text_content)
        
        # Check if we got meaningful content
        if len(text_content.strip()) < 100:
            raise HTTPException(
                status_code=400,
                detail="Could not extract sufficient text from PDF. The file may be scanned images without OCR, or the content may be in an unsupported format."
            )
        
        return text_content[:max_chars]
        
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=400, 
            detail=f"Failed to parse PDF file: {str(exc)}"
        ) from exc


def get_pdf_metadata(contents: bytes) -> dict:
    """Extract metadata from PDF"""
    try:
        pdf_reader = PdfReader(BytesIO(contents))
        metadata = pdf_reader.metadata or {}
        
        return {
            "title": metadata.get("/Title", ""),
            "author": metadata.get("/Author", ""),
            "subject": metadata.get("/Subject", ""),
            "pages": len(pdf_reader.pages),
        }
    except Exception:
        return {"pages": 0}


def get_content_hash(contents: bytes) -> str:
    """Generate MD5 hash for PDF contents to use as cache key."""
    import hashlib
    return hashlib.md5(contents).hexdigest()


def extract_structured_content(contents: bytes, filename: str) -> dict:
    """
    Extract text, metadata, and structured topics/chapters from PDF.
    
    Returns:
        A dictionary with keys:
            - content_hash: MD5 hash of PDF
            - title: Title from metadata or filename
            - topics: List of extracted topic names
            - text_content: The cleaned, extracted text content
            - metadata: PDF metadata
    """
    content_hash = get_content_hash(contents)
    metadata = get_pdf_metadata(contents)
    text_content = read_pdf_text(contents)
    
    # Fallback to metadata / filename for title
    title = metadata.get("title", "") or filename
    if title and title.lower().endswith(".pdf"):
        title = title[:-4].replace("_", " ").replace("-", " ").title()
        
    chapters = []
    # Extract topics using AI
    try:
        from app.services.ai_service import extract_pdf_topics_with_ai
        ai_data = extract_pdf_topics_with_ai(text_content, title)
        cleaned_topics = ai_data.get("flat_topics", [])
        chapters = ai_data.get("chapters", [])
        if not cleaned_topics:
            raise ValueError("No topics extracted")
    except Exception as e:
        from fastapi import HTTPException
        if isinstance(e, HTTPException):
            raise
        import logging
        logging.getLogger("ai-tutor").warning(f"AI topic extraction parsing failed, falling back to regex: {e}")
        # Extract topics using regex fallback
        topics = extract_topics_from_pdf(text_content)
        cleaned_topics = []
        for t in topics:
            cleaned = re.sub(r'^[:\-\s\.]+', '', t).strip()
            if cleaned and cleaned not in cleaned_topics:
                cleaned_topics.append(cleaned)
        
    return {
        "content_hash": content_hash,
        "title": title,
        "topics": cleaned_topics or ["General Overview"],
        "chapters": chapters,
        "text_content": text_content,
        "metadata": metadata,
    }


