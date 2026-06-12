"""应用配置（从 .env 加载）。"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv, set_key

# .env 固定指向项目根(基于本文件位置,与当前工作目录无关)
# settings.py: <root>/ifmerge_gui/config/settings.py → parents[2] = <root>
_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"


@dataclass
class Settings:
    # 连接
    cap_base_url: str = "http://localhost:8080"
    xsuaa_token_url: str = ""
    client_id: str = ""
    client_secret: str = ""

    # 路径
    output_dir: str = "output"
    reference_dir: str = "reference"
    template_path: str = "reference/IF抽出_新フォーマット.xlsx"
    reference_path: str = "reference/本社EBS現行IF一覧.xlsx"
    merged_template_path: str = "reference/IF_Template.xlsm"

    # 算法默认
    default_threshold: float = 0.80
    default_mode: str = "max"
    phase1_head_rows: int = 30
    max_chunk_rows: int = 100

    # 运行
    http_timeout: int = 30
    poll_interval: float = 2.0
    log_level: str = "INFO"

    @classmethod
    def load(cls) -> "Settings":
        # override=True:让 .env 成为权威来源,覆盖残留的系统环境变量
        # (否则若 OS 里已有 CAP_BASE_URL,.env 里的值会被静默忽略)
        # 用固定 _ENV_PATH,避免从不同目录启动时读到不同/找不到 .env
        load_dotenv(_ENV_PATH, override=True)
        return cls(
            cap_base_url=os.getenv("CAP_BASE_URL", "http://localhost:8080"),
            xsuaa_token_url=os.getenv("XSUAA_TOKEN_URL", ""),
            client_id=os.getenv("CLIENT_ID", ""),
            client_secret=os.getenv("CLIENT_SECRET", ""),
            output_dir=os.getenv("OUTPUT_DIR", "output"),
            reference_dir=os.getenv("REFERENCE_DIR", "reference"),
            template_path=os.getenv(
                "TEMPLATE_PATH", "reference/IF抽出_新フォーマット.xlsx"),
            reference_path=os.getenv(
                "REFERENCE_PATH", "reference/本社EBS現行IF一覧.xlsx"),
            merged_template_path=os.getenv(
                "MERGED_TEMPLATE_PATH", "reference/IF_Template.xlsm"),
            default_threshold=float(os.getenv("DEFAULT_THRESHOLD", "0.80")),
            default_mode=os.getenv("DEFAULT_MODE", "max"),
            phase1_head_rows=int(os.getenv("PHASE1_HEAD_ROWS", "30")),
            max_chunk_rows=int(os.getenv("MAX_CHUNK_ROWS", "100")),
            http_timeout=int(os.getenv("HTTP_TIMEOUT", "30")),
            poll_interval=float(os.getenv("POLL_INTERVAL", "2")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )

    def save(self) -> str:
        """把当前设置写回 .env(逐键更新,保留其它内容),返回写入的文件路径。

        设置弹窗保存后调用,使修改重启后仍保留(否则只在内存生效)。
        写入与 load() 相同的固定 _ENV_PATH,不依赖当前工作目录。
        """
        path = str(_ENV_PATH)
        pairs = {
            "CAP_BASE_URL": self.cap_base_url,
            "XSUAA_TOKEN_URL": self.xsuaa_token_url,
            "CLIENT_ID": self.client_id,
            "CLIENT_SECRET": self.client_secret,
            "OUTPUT_DIR": self.output_dir,
            "REFERENCE_DIR": self.reference_dir,
            "TEMPLATE_PATH": self.template_path,
            "REFERENCE_PATH": self.reference_path,
            "MERGED_TEMPLATE_PATH": self.merged_template_path,
            "DEFAULT_THRESHOLD": str(self.default_threshold),
            "DEFAULT_MODE": self.default_mode,
            "PHASE1_HEAD_ROWS": str(self.phase1_head_rows),
            "MAX_CHUNK_ROWS": str(self.max_chunk_rows),
            "HTTP_TIMEOUT": str(self.http_timeout),
            "POLL_INTERVAL": str(self.poll_interval),
            "LOG_LEVEL": self.log_level,
        }
        for key, value in pairs.items():
            set_key(path, key, value or "")
        return path
