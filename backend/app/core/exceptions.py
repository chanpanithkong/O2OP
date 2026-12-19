from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status


class AppException(HTTPException):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        message_km: Optional[str] = None,
        details: Optional[Any] = None,
    ):
        self.code = code
        self.message = message
        self.message_km = message_km or message
        self.details = details
        super().__init__(
            status_code=status_code,
            detail={
                "success": False,
                "error": {
                    "code": code,
                    "message": message,
                    "message_km": self.message_km,
                    "details": details,
                },
            },
        )


def bad_request(code: str, message: str, message_km: Optional[str] = None, details: Any = None) -> AppException:
    return AppException(status.HTTP_400_BAD_REQUEST, code, message, message_km, details)


def unauthorized(code: str = "ERR_TOKEN_EXPIRED", message: str = "Authentication required") -> AppException:
    return AppException(status.HTTP_401_UNAUTHORIZED, code, message, "តម្រូវឱ្យផ្ទៀងផ្ទាត់អត្តសញ្ញាណ")


def forbidden(message: str = "Insufficient permissions for this action") -> AppException:
    return AppException(
        status.HTTP_403_FORBIDDEN,
        "ERR_PERMISSION_DENIED",
        message,
        "អ្នកមិនមានសិទ្ធិគ្រប់គ្រាន់សម្រាប់ប្រតិបត្តិការនេះទេ",
    )


def not_found(resource: str = "Resource") -> AppException:
    return AppException(
        status.HTTP_404_NOT_FOUND,
        "ERR_RESOURCE_NOT_FOUND",
        f"{resource} not found",
        f"រកមិនឃើញ {resource}",
    )


def conflict(code: str, message: str, message_km: Optional[str] = None, details: Any = None) -> AppException:
    return AppException(status.HTTP_409_CONFLICT, code, message, message_km, details)


def unprocessable(code: str, message: str, message_km: Optional[str] = None, details: Optional[List[Dict[str, Any]]] = None) -> AppException:
    return AppException(422, code, message, message_km, details)


class DeniedException(AppException):
    """Permission failure that main.py writes to the audit log (FR-134). Carries ids only, no private content."""

    def __init__(self, status_code: int, code: str, message: str, message_km: str, audit: Dict[str, Any]):
        super().__init__(status_code, code, message, message_km)
        self.audit = audit


def denied(user: Any, module: str, action: str, shop_id: Any = None, conceal: Optional[str] = None) -> DeniedException:
    """403 for a missing duty. With `conceal`, the same denial looks like a 404 to the caller."""
    audit = {"user_id": user.id, "role_code": user.role_code, "module": module, "action": action, "shop_id": shop_id}
    if conceal:
        return DeniedException(404, "ERR_RESOURCE_NOT_FOUND", f"{conceal} not found", f"រកមិនឃើញ {conceal}", audit)
    return DeniedException(403, "ERR_PERMISSION_DENIED", f"Missing permission '{module}.{action}'",
                           "អ្នកមិនមានសិទ្ធិគ្រប់គ្រាន់សម្រាប់ប្រតិបត្តិការនេះទេ", audit)


def rate_limited(message: str, retry_after: int) -> AppException:
    exc = AppException(429, "RATE_LIMITED", message, "សូមរង់ចាំបន្តិចរួចព្យាយាមម្តងទៀត", {"retry_after": retry_after})
    exc.headers = {"Retry-After": str(retry_after)}
    return exc
