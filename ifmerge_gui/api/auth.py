"""OAuth2 client_credentials 流程。token 缓存与自动刷新。"""

import logging
import time
from typing import Optional

import requests

from .exceptions import AuthenticationException

logger = logging.getLogger('ifmerge_gui.api.auth')


class OAuth2Auth:
    """XSUAA client_credentials 取 token。空配置时禁用（dev 模式）。"""

    def __init__(self,
                 token_url: str = "",
                 client_id: str = "",
                 client_secret: str = "",
                 timeout: int = 10):
        self.token_url = token_url.strip()
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        self.timeout = timeout
        self._cached_token: Optional[str] = None
        self._expires_at: float = 0.0

    @property
    def enabled(self) -> bool:
        return bool(self.token_url and self.client_id and self.client_secret)

    def get_token(self) -> Optional[str]:
        """取 token；未配置（dev）则返回 None。失败抛 AuthenticationException。"""
        if not self.enabled:
            return None

        now = time.time()
        if self._cached_token and now < self._expires_at - 60:
            return self._cached_token

        url = f"{self.token_url.rstrip('/')}/oauth/token"
        try:
            resp = requests.post(
                url,
                auth=(self.client_id, self.client_secret),
                data={"grant_type": "client_credentials"},
                timeout=self.timeout,
            )
        except requests.RequestException as e:
            raise AuthenticationException(f"取 token 网络失败: {e}", status_code=0)

        if resp.status_code != 200:
            raise AuthenticationException(
                f"取 token 失败: HTTP {resp.status_code} {resp.text[:200]}",
                status_code=resp.status_code,
            )

        data = resp.json()
        self._cached_token = data["access_token"]
        self._expires_at = now + int(data.get("expires_in", 3600))
        logger.info("OAuth2 token 取得成功，有效期 %s 秒", data.get("expires_in"))
        return self._cached_token

    def clear(self) -> None:
        self._cached_token = None
        self._expires_at = 0.0
