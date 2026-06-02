# IFmerge GUI

EBS 接口设计书解析与合并工具的本地客户端。

## 启动

```bash
# 安装依赖
pip install -r requirements.txt

# 配置
cp .env.example .env
# 编辑 .env，填入 CAP_BASE_URL 等

# 启动 GUI
python -m ifmerge_gui
```

## 工程结构

详见 [`IFMERGE-GUI设计书.md`](./IFMERGE-GUI设计书.md)。

## 前提

CAP 后端服务已启动（默认 `http://localhost:8080`）。
