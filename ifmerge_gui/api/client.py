"""CAP REST API 客户端。

封装 6 个业务端点 + 轮询逻辑 + 错误转换。
"""

import logging
import time
from typing import Any, Callable, Optional

import requests

from .auth import OAuth2Auth
from .exceptions import (
    ApiException,
    AuthenticationException,
    JobFailedException,
    JobNotCompletedException,
    JobNotFoundException,
    JobTimeoutException,
)
from .models import AnalysisResultDto, JobDto, MergeResultDto

logger = logging.getLogger('ifmerge_gui.api.client')


class CapApiClient:
    """与 CAP 后端通信的客户端。线程安全。"""

    def __init__(self,
                 base_url: str,
                 auth: Optional[OAuth2Auth] = None,
                 timeout: int = 30,
                 poll_interval: float = 2.0):
        self.base_url = base_url.rstrip('/')
        self.auth = auth or OAuth2Auth()
        self.timeout = timeout
        self.poll_interval = poll_interval

    # ────────────────────────── 通用 HTTP 工具 ──────────────────────────

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json", "Accept": "application/json"}
        token = self.auth.get_token()
        if token:
            h["Authorization"] = f"Bearer {token}"
        return h

    def _request(self, method: str, path: str, json: Any = None) -> dict:
        url = f"{self.base_url}{path}"
        try:
            resp = requests.request(method, url, headers=self._headers(),
                                    json=json, timeout=self.timeout)
        except requests.RequestException as e:
            raise ApiException(f"网络请求失败: {e}", code="NETWORK_ERROR")

        if resp.status_code == 401:
            self.auth.clear()
            raise AuthenticationException(
                f"鉴权失败: {resp.text[:200]}", status_code=401)
        if resp.status_code == 403:
            raise ApiException("无权访问（scope 不足）",
                               code="FORBIDDEN", status_code=403)
        if 200 <= resp.status_code < 300:
            return resp.json() if resp.content else {}

        # 其他错误：尝试解析 ErrorResponseDto
        try:
            body = resp.json()
            code = body.get('code', 'UNKNOWN')
            msg = body.get('message', resp.text[:200])
        except Exception:
            code, msg = 'HTTP_' + str(resp.status_code), resp.text[:200]

        if resp.status_code == 404:
            raise JobNotFoundException(path)
        if resp.status_code == 409:
            raise JobNotCompletedException(path, status='UNKNOWN')
        raise ApiException(msg, code=code, status_code=resp.status_code)

    # ────────────────────────── 解析（Analysis） ──────────────────────────

    def health_check(self) -> bool:
        """快速验证 CAP 连接。"""
        try:
            url = f"{self.base_url}/actuator/health"
            resp = requests.get(url, timeout=5)
            return resp.status_code == 200
        except Exception:
            return False

    def submit_analyze(self, file_name: str,
                       sheets: list[dict],
                       options: Optional[dict] = None) -> JobDto:
        body = {
            "fileName": file_name,
            "sheets": sheets,
            "options": options or {"phase1HeadRows": 30, "maxChunkRows": 100},
        }
        data = self._request("POST", "/api/v1/analyze", json=body)
        return JobDto.model_validate(data)

    def get_analyze_job(self, job_id: str) -> JobDto:
        data = self._request("GET", f"/api/v1/analyses/{job_id}")
        return JobDto.model_validate(data)

    def get_analyze_result(self, job_id: str) -> AnalysisResultDto:
        data = self._request("GET", f"/api/v1/analyses/{job_id}/result")
        return AnalysisResultDto.model_validate(data)

    # ────────────────────────── 合并（Merge） ──────────────────────────

    def submit_merge(self, records: list[dict],
                     options: Optional[dict] = None) -> JobDto:
        body = {
            "records": records,
            "options": options or {"threshold": 0.80, "mode": "max"},
        }
        data = self._request("POST", "/api/v1/merge", json=body)
        return JobDto.model_validate(data)

    def get_merge_job(self, job_id: str) -> JobDto:
        data = self._request("GET", f"/api/v1/merges/{job_id}")
        return JobDto.model_validate(data)

    def get_merge_result(self, job_id: str) -> MergeResultDto:
        data = self._request("GET", f"/api/v1/merges/{job_id}/result")
        return MergeResultDto.model_validate(data)

    # ────────────────────────── 轮询 ──────────────────────────

    def wait_for_job(self,
                     job_id: str,
                     service: str,   # "analyses" or "merges"
                     on_progress: Callable[[int, str], None] | None = None,
                     timeout_seconds: int = 600,
                     should_cancel: Callable[[], bool] | None = None) -> JobDto:
        """轮询 Job 直到 SUCCEEDED / FAILED / timeout / 取消。

        Args:
            job_id: Job 编号
            service: "analyses" or "merges"
            on_progress: 每次轮询回调 (progress, phase)
            timeout_seconds: 最长等待秒数
            should_cancel: 返回 True 时立即终止（用户点取消）

        Returns:
            最终 JobDto（status=SUCCEEDED）

        Raises:
            JobFailedException, JobTimeoutException, ApiException
        """
        elapsed = 0.0
        getter = self.get_analyze_job if service == "analyses" else self.get_merge_job

        while elapsed < timeout_seconds:
            if should_cancel and should_cancel():
                raise ApiException("用户取消", code="USER_CANCELLED")

            job = getter(job_id)
            if on_progress:
                on_progress(job.progress, job.phase or "")

            if job.status == "SUCCEEDED":
                return job
            if job.status == "FAILED":
                err = job.error or {}
                raise JobFailedException(
                    job_id,
                    err.get("code", "JOB_FAILED"),
                    err.get("message", "Job failed without details"),
                )

            time.sleep(self.poll_interval)
            elapsed += self.poll_interval

        raise JobTimeoutException(job_id, int(elapsed))
