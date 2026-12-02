"""
Infralink Auth Layer — API keys + rate limiting + department-aware access.

Provides:
1. API key validation per department
2. Rate limiting per key
3. Department-based access control
4. Audit logging for all authenticated requests
"""

import os
import time
import hashlib
import secrets
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass, field
from collections import defaultdict
from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.models.database import get_db
from app.models.entities import AuditLog

logger = logging.getLogger(__name__)

# ─── In-Memory Stores (replace with Redis/DB in production) ──────────────────

@dataclass
class APIKey:
    """API key metadata."""
    key_id: str
    key_hash: str  # SHA-256 hash of key
    department: str
    name: str
    is_active: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_used_at: Optional[datetime] = None
    rate_limit: int = 100  # requests per minute
    permissions: List[str] = field(default_factory=list)  # e.g. ["read", "write", "admin"]
    expires_at: Optional[datetime] = None


@dataclass
class RateLimitBucket:
    """Sliding window rate limit tracker."""
    requests: List[float] = field(default_factory=list)
    limit: int = 100
    window_seconds: int = 60

    def is_allowed(self) -> Tuple[bool, Dict]:
        """Check if request is allowed under rate limit."""
        now = time.time()
        # Remove expired requests
        cutoff = now - self.window_seconds
        self.requests = [t for t in self.requests if t > cutoff]
        
        if len(self.requests) >= self.limit:
            return False, {
                "limit": self.limit,
                "window_seconds": self.window_seconds,
                "retry_after": self.requests[0] + self.window_seconds - now,
            }
        
        self.requests.append(now)
        return True, {
            "limit": self.limit,
            "remaining": self.limit - len(self.requests),
            "reset": now + self.window_seconds,
        }


# Global stores (in-memory for now)
_api_keys: Dict[str, APIKey] = {}
_rate_limit_buckets: Dict[str, RateLimitBucket] = {}
_request_counts: Dict[str, int] = defaultdict(int)


# ─── API Key Management ──────────────────────────────────────────────────────

def hash_api_key(key: str) -> str:
    """Hash an API key for storage."""
    return hashlib.sha256(key.encode()).hexdigest()


def generate_api_key(department: str, name: str, rate_limit: int = 100, permissions: List[str] = None) -> Tuple[str, APIKey]:
    """
    Generate a new API key.
    
    Returns:
        Tuple of (raw_key, APIKey metadata)
        WARNING: raw_key is only returned once — store it securely
    """
    raw_key = f"infra_{secrets.token_urlsafe(32)}"
    key_hash = hash_api_key(raw_key)
    key_id = hashlib.sha256(f"{department}{name}{time.time()}".encode()).hexdigest()[:16]
    
    api_key = APIKey(
        key_id=key_id,
        key_hash=key_hash,
        department=department,
        name=name,
        rate_limit=rate_limit,
        permissions=permissions or ["read", "write"],
    )
    
    _api_keys[key_hash] = api_key
    return raw_key, api_key


def validate_api_key(raw_key: str) -> Optional[APIKey]:
    """Validate an API key and return metadata."""
    key_hash = hash_api_key(raw_key)
    api_key = _api_keys.get(key_hash)
    
    if not api_key:
        return None
    
    if not api_key.is_active:
        return None
    
    if api_key.expires_at and api_key.expires_at < datetime.utcnow():
        return None
    
    # Update last used
    api_key.last_used_at = datetime.utcnow()
    return api_key


def revoke_api_key(key_id: str) -> bool:
    """Revoke an API key."""
    for key_hash, api_key in _api_keys.items():
        if api_key.key_id == key_id:
            api_key.is_active = False
            return True
    return False


def get_api_key_by_id(key_id: str) -> Optional[APIKey]:
    """Get API key metadata by ID."""
    for api_key in _api_keys.values():
        if api_key.key_id == key_id:
            return api_key
    return None


# ─── Default Keys (for development) ──────────────────────────────────────────

def init_default_keys():
    """Initialize default API keys for development."""
    if not _api_keys:
        # Development keys
        generate_api_key(
            department="S1",
            name="Department S1 Default",
            rate_limit=1000,
            permissions=["read", "write", "admin"],
        )
        generate_api_key(
            department="S2",
            name="Department S2 Default",
            rate_limit=500,
            permissions=["read", "write"],
        )
        generate_api_key(
            department="PUBLIC",
            name="Public Read-Only",
            rate_limit=100,
            permissions=["read"],
        )
        logger.info("Initialized default API keys for development")


# ─── Rate Limiting ───────────────────────────────────────────────────────────

def get_rate_limit_bucket(key_id: str, limit: int = 100, window: int = 60) -> RateLimitBucket:
    """Get or create rate limit bucket for an API key."""
    if key_id not in _rate_limit_buckets:
        _rate_limit_buckets[key_id] = RateLimitBucket(limit=limit, window_seconds=window)
    return _rate_limit_buckets[key_id]


def check_rate_limit(api_key: APIKey) -> Tuple[bool, Dict]:
    """Check if request is within rate limit."""
    bucket = get_rate_limit_bucket(api_key.key_id, api_key.rate_limit)
    return bucket.is_allowed()


# ─── Permission Checking ─────────────────────────────────────────────────────

def has_permission(api_key: APIKey, required_permission: str) -> bool:
    """Check if API key has required permission."""
    return required_permission in api_key.permissions


def require_permission(permission: str):
    """Decorator to require specific permission."""
    def decorator(func):
        async def wrapper(request: Request, call_next):
            # Extract API key from request
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Missing or invalid Authorization header"},
                )
            
            raw_key = auth_header[7:]  # Remove "Bearer "
            api_key = validate_api_key(raw_key)
            
            if not api_key:
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Invalid or expired API key"},
                )
            
            if not has_permission(api_key, permission):
                return JSONResponse(
                    status_code=403,
                    content={"detail": f"Permission denied. Required: {permission}"},
                )
            
            # Add API key info to request state
            request.state.api_key = api_key
            request.state.department = api_key.department
            
            response = await func(request, call_next)
            return response
        return wrapper
    return decorator


# ─── FastAPI Dependencies ─────────────────────────────────────────────────────

security = HTTPBearer(auto_error=False)


async def get_api_key(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db),
) -> Optional[APIKey]:
    """
    FastAPI dependency to extract and validate API key.
    
    Usage:
        @router.get("/api/protected")
        async def protected_route(api_key: APIKey = Depends(get_api_key)):
            if not api_key:
                raise HTTPException(status_code=401)
            # ... use api_key.department, api_key.permissions, etc.
    """
    if not credentials:
        return None
    
    api_key = validate_api_key(credentials.credentials)
    if not api_key:
        raise HTTPException(status_code=401, detail="Invalid or expired API key")
    
    # Check rate limit
    allowed, rate_info = check_rate_limit(api_key)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Retry after {rate_info['retry_after']:.0f}s",
            headers={"Retry-After": str(rate_info["retry_after"])},
        )
    
    # Audit log
    try:
        audit = AuditLog(
            entity_id=api_key.department,
            action="API_CALL",
            details={
                "key_id": api_key.key_id,
                "endpoint": "unknown",  # Would need request context
                "rate_limit": rate_info,
            },
            actor=api_key.department,
        )
        db.add(audit)
        db.commit()
    except Exception:
        pass
    
    return api_key


async def require_api_key(
    api_key: Optional[APIKey] = Depends(get_api_key),
) -> APIKey:
    """Require valid API key (raises 401 if not present)."""
    if not api_key:
        raise HTTPException(status_code=401, detail="API key required")
    return api_key


async def require_department(
    department: str,
    api_key: Optional[APIKey] = Depends(get_api_key),
) -> APIKey:
    """Require API key from specific department."""
    if not api_key:
        raise HTTPException(status_code=401, detail="API key required")
    if api_key.department != department and api_key.permissions != ["read", "write", "admin"]:
        raise HTTPException(status_code=403, detail=f"Access denied for department: {department}")
    return api_key


# ─── Middleware ──────────────────────────────────────────────────────────────

class AuthMiddleware(BaseHTTPMiddleware):
    """
    FastAPI middleware for API key auth + rate limiting.
    
    Skips auth for public endpoints (configurable).
    """
    
    PUBLIC_PATHS = {
        "/",
        "/health",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/auth/api-keys",
        "/auth/rate-limits",
    }
    
    async def dispatch(self, request: Request, call_next):
        # Skip public paths
        if request.url.path in self.PUBLIC_PATHS:
            return await call_next(request)
        
        # Extract API key
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"detail": "Missing Authorization header. Use: Authorization: Bearer <api_key>"},
            )
        
        raw_key = auth_header[7:]
        api_key = validate_api_key(raw_key)
        
        if not api_key:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or expired API key"},
            )
        
        # Rate limit check
        bucket = get_rate_limit_bucket(api_key.key_id, api_key.rate_limit)
        allowed, rate_info = bucket.is_allowed()
        
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded",
                    "retry_after": rate_info.get("retry_after", 60),
                },
                headers={"Retry-After": str(rate_info.get("retry_after", 60))},
            )
        
        # Add to request state
        request.state.api_key = api_key
        request.state.department = api_key.department
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(api_key.rate_limit)
        response.headers["X-RateLimit-Remaining"] = str(rate_info.get("remaining", 0))
        
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Standalone rate limiting middleware (no auth required)."""
    
    def __init__(self, app, limit: int = 100, window: int = 60):
        super().__init__(app)
        self.limit = limit
        self.window = window
    
    async def dispatch(self, request: Request, call_next):
        # Use IP address as identifier
        client_ip = request.client.host if request.client else "unknown"
        
        if client_ip not in _rate_limit_buckets:
            _rate_limit_buckets[client_ip] = RateLimitBucket(
                limit=self.limit,
                window_seconds=self.window,
            )
        
        bucket = _rate_limit_buckets[client_ip]
        allowed, rate_info = bucket.is_allowed()
        
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded", "retry_after": rate_info.get("retry_after", 60)},
                headers={"Retry-After": str(rate_info.get("retry_after", 60))},
            )
        
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.limit)
        response.headers["X-RateLimit-Remaining"] = str(rate_info.get("remaining", 0))
        
        return response


# ─── API Key Management Endpoints ────────────────────────────────────────────

from fastapi import APIRouter

router = APIRouter()


@router.post("/auth/api-keys")
async def create_api_key(
    department: str,
    name: str,
    rate_limit: int = 100,
    permissions: List[str] = None,
):
    """Create a new API key. Returns the raw key ONCE."""
    raw_key, api_key = generate_api_key(
        department=department,
        name=name,
        rate_limit=rate_limit,
        permissions=permissions or ["read", "write"],
    )
    
    return {
        "key_id": api_key.key_id,
        "api_key": raw_key,  # ONLY TIME THIS IS RETURNED
        "department": api_key.department,
        "name": api_key.name,
        "rate_limit": api_key.rate_limit,
        "permissions": api_key.permissions,
        "created_at": api_key.created_at.isoformat(),
        "warning": "Store this key securely. It will not be shown again.",
    }


@router.get("/auth/api-keys")
async def list_api_keys():
    """List all API keys (metadata only, no raw keys)."""
    return {
        "keys": [
            {
                "key_id": k.key_id,
                "department": k.department,
                "name": k.name,
                "is_active": k.is_active,
                "rate_limit": k.rate_limit,
                "permissions": k.permissions,
                "created_at": k.created_at.isoformat(),
                "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
            }
            for k in _api_keys.values()
        ]
    }


@router.delete("/auth/api-keys/{key_id}")
async def revoke_key(key_id: str):
    """Revoke an API key."""
    success = revoke_api_key(key_id)
    if not success:
        raise HTTPException(status_code=404, detail="API key not found")
    return {"message": "API key revoked", "key_id": key_id}


@router.get("/auth/rate-limits")
async def get_rate_limits():
    """Get current rate limit status for all keys."""
    result = {}
    for key_hash, api_key in _api_keys.items():
        bucket = get_rate_limit_bucket(api_key.key_id, api_key.rate_limit)
        allowed, rate_info = bucket.is_allowed()
        result[api_key.key_id] = {
            "department": api_key.department,
            "name": api_key.name,
            "limit": api_key.rate_limit,
            "allowed": allowed,
            **rate_info,
        }
    return result


# ─── Initialization ──────────────────────────────────────────────────────────

# Initialize default keys on module load
init_default_keys()