# 提示词组合器 (Prompt Assembler)

高效管理Prompt（拼接多个文本块，实时读取本地文件），一键复制并发送给 LLM。

![](assets/image.png)

## 🛠️ 快速部署

1. 安装 Python (3.10+)
2. 创建并激活虚拟环境
   ```bash
   python -m venv .venv  # 创建虚拟环境
   ```
   ```bash
   .venv\Scripts\activate  # 激活.venv虚拟环境
   ```
3. 安装依赖
   ```bash
   pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple  # 使用清华源加速
   ```

## 🚀 启动方式

**方式一（通用）：**

```bash
.venv\Scripts\activate  # 激活.venv虚拟环境
```
```bash
streamlit run app.py  # 运行提示词组合器
```

**方式二（Windows 快捷启动）：**

双击运行 `start.bat`。

## 📂 项目结构
- `app.py`: 主程序入口
- `utils.py`: 核心逻辑库
- `codes.py`: 代码压缩
- `data/`: 配置文件存储目录（自动生成）