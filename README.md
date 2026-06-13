# 短视频素材自动归档工具

专为自媒体团队设计的短视频素材整理工具，帮助高效管理拍摄文件和成片素材。

## 功能特性

### 扫描任务模块
- 选择素材文件夹进行扫描
- 支持多种视频和图片格式（MP4、MOV、AVI、MKV、JPG、PNG等）
- 读取文件元数据（时长、分辨率、方向、设备信息）
- 关键词筛选功能

### 规则配置模块
- 按拍摄日期分组
- 按设备类型分组（iPhone、Xiaomi、Huawei、Canon等）
- 自定义命名规则模板
- 支持变量：{project}、{date}、{device}、{index}、{original_name}

### 重复检测模块
- 文件哈希对比检测重复
- 相似度阈值设置（默认95%）
- 显示重复文件关系

### 归档结果模块
- 归档预览功能
- 生成归档报告（文本格式）
- 导出Excel素材清单
- 保留原始文件备份

### 异常处理模块
- 检测损坏或无效文件
- 显示损坏原因
- 文件状态统计

## 安装说明

### 环境要求
- Python 3.8+
- Windows/Linux/macOS

### 安装依赖
```bash
pip install -r requirements.txt
```

### 运行程序
```bash
python main.py
```

## 使用流程

1. **扫描任务**：选择素材文件夹，输入项目名称，点击"开始扫描"
2. **规则配置**：设置分组方式、命名规则、目标路径和备份选项
3. **重复检测**：点击"检测重复文件"查看重复项
4. **异常处理**：点击"检测损坏文件"查看损坏文件
5. **归档预览**：点击"生成预览"查看归档效果
6. **执行归档**：确认规则后点击"执行归档"

## 配置说明

默认配置文件位于 `config/default_config.json`：

```json
{
    "archive_rules": {
        "group_by_date": true,
        "group_by_device": true,
        "date_format": "YYYY-MM-DD",
        "project_name_pattern": "{project}_{date}_{device}_{index}",
        "target_base_path": "",
        "backup_enabled": true,
        "backup_path": "",
        "supported_extensions": [".mp4", ".mov", ".avi", ".mkv", ".flv", ".wmv", ".jpg", ".jpeg", ".png", ".gif"]
    },
    "duplicate_detection": {
        "enabled": true,
        "threshold_percent": 95,
        "compare_method": "hash"
    }
}
```

## 项目结构

```
.
├── config/
│   └── default_config.json    # 默认配置文件
├── core/
│   ├── __init__.py
│   ├── models.py              # 数据模型定义
│   ├── utils.py               # 工具函数
│   ├── scan_module.py         # 扫描任务模块
│   ├── rule_module.py         # 规则配置模块
│   ├── duplicate_module.py    # 重复检测模块
│   ├── archive_module.py      # 归档执行模块
│   └── exception_module.py    # 异常处理模块
├── ui/
│   ├── __init__.py
│   └── main_window.py         # 主界面
├── main.py                    # 启动脚本
├── requirements.txt           # 依赖列表
└── README.md                  # 项目说明
```

## 许可证

MIT License