"""应用配置（从 .env 加载）。"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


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

    # 大模型(前端写死候选列表)
    llm_models: tuple = (
        "gpt-4o", "gpt-4o-mini", "claude-opus-4", "claude-sonnet-4", "通义千问-max",
    )
    llm_model: str = "gpt-4o"

    # 运行
    http_timeout: int = 30
    poll_interval: float = 2.0
    log_level: str = "INFO"

    @classmethod
    def load(cls) -> "Settings":
        # override=True:让 .env 成为权威来源,覆盖残留的系统环境变量
        # (否则若 OS 里已有 CAP_BASE_URL,.env 里的值会被静默忽略)
        load_dotenv(override=True)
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
            llm_model=os.getenv("LLM_MODEL", "gpt-4o"),
            http_timeout=int(os.getenv("HTTP_TIMEOUT", "30")),
            poll_interval=float(os.getenv("POLL_INTERVAL", "2")),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )
