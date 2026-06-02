"""API 例外类型。"""


class ApiException(Exception):
    """通用 API 例外。"""

    def __init__(self, message: str, code: str = "API_ERROR",
                 status_code: int = 0, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class AuthenticationException(ApiException):
    """OAuth2 取 token 失败 / JWT 拒绝。"""

    def __init__(self, message: str, status_code: int = 401):
        super().__init__(message, code="AUTH_FAILED", status_code=status_code)


class JobNotFoundException(ApiException):
    """Job 不存在或 TTL 过期（404）。"""

    def __init__(self, job_id: str):
        super().__init__(f"Job {job_id} not found or expired",
                         code="JOB_NOT_FOUND", status_code=404)
        self.job_id = job_id


class JobNotCompletedException(ApiException):
    """Job 未完成时取 result（409）。"""

    def __init__(self, job_id: str, status: str):
        super().__init__(f"Job {job_id} is {status}, not SUCCEEDED yet",
                         code="JOB_NOT_COMPLETED", status_code=409)
        self.job_id = job_id
        self.status = status


class JobFailedException(ApiException):
    """Job 状态变为 FAILED。"""

    def __init__(self, job_id: str, error_code: str, error_message: str):
        super().__init__(error_message, code=error_code)
        self.job_id = job_id


class JobTimeoutException(ApiException):
    """轮询超时（本地超时，不是 CAP 端）。"""

    def __init__(self, job_id: str, elapsed_seconds: int):
        super().__init__(f"Job {job_id} polling timeout after {elapsed_seconds}s",
                         code="POLL_TIMEOUT")
        self.job_id = job_id
