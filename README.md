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

## 界面

基于 **CustomTkinter**。左侧栏切换「解析 / 合并」两个页面,左下角齿轮进入设置;
右侧自上而下为文件输入(选文件夹,递归扫描 Excel)、文件输出(打开输出文件夹)、
执行、进度/日志四个行块。设置含后端地址+测试连接,以及可折叠的高级项(路径/算法/认证等),保存后写回 .env。

## 工程结构

详见 [`IFMERGE-GUI设计书.md`](./IFMERGE-GUI设计书.md)。

## 前提

CAP 后端服务已启动（默认 `http://localhost:8080`）。
