import logging
import os
import time
from datetime import datetime
from app.config.settings import LOG_DIR, LOG_KEEP_DAYS


def _clean_old_logs(log_dir:str,keep_days:int=LOG_KEEP_DAYS):
    """
    清理超过指定天数的日志文件

    在 setup_logger 初始化时自动调用，删除修改时间早于 cutoff 的 app_*.log 文件。

    Args:
        log_dir: 日志目录
        keep_days: 保留天数（默认 7 天，按用户确认）
    """
    if not os.path.exists(log_dir):
        return

    current_time = time.time()
    curoff_time=current_time-(keep_days*24*60*60)

    cleaned_count=0
    for fname in os.listdir(log_dir):
        if not fname.startswith("app_") or not fname.endswith(".log"):
            continue
        file_path=os.path.join(log_dir,fname)
        if not os.path.isfile(file_path):
            continue
        file_mtime=os.path.getmtime(file_path)#文件最后修改时间
        if file_mtime<curoff_time:
            try:
                os.remove(file_path)
                cleaned_count+=1
            except Exception as e:
                print(f"[logger] 清理日志失败 {fname}: {e}")

    if cleaned_count > 0:
        print(f"[logger] 已清理 {cleaned_count} 个过期日志文件（保留 {keep_days} 天）")


def setup_logger(name: str = "agent_rag") -> logging.Logger:
    """
    创建/获取日志记录器

    首次调用时配置 handler（控制台 + 文件），后续调用直接返回已配置的 logger。
    同时触发过期日志清理。

    Args:
        name: 日志器名称，默认 "agent_rag"

    Returns:
        logging.Logger: 配置好的日志器实例
    """
    logger=logging.getLogger(name)

    # 已配置过则直接返回（避免重复添加 handler）
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    formatter=logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 1. 控制台 handler（INFO 级别，只输出重要日志到终端）
    console_handler=logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 2. 文件 handler（DEBUG 级别，记录所有日志到文件）
    os.makedirs(LOG_DIR, exist_ok=True)
    log_file = os.path.join(
        LOG_DIR, f"app_{datetime.now().strftime('%Y%m%d')}.log"
    )
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 3. 清理过期日志（保留 7 天）
    _clean_old_logs(LOG_DIR, keep_days=LOG_KEEP_DAYS)

    # 避免日志向上传播到 root logger 重复输出
    logger.propagate = False

    return logger

def get_logger(name: str = "agent_rag") -> logging.Logger:
    """
    获取日志记录器（setup_logger 的别名，语义更清晰）

    Args:
        name: 日志器名称

    Returns:
        logging.Logger: 日志器实例
    """
    return setup_logger(name)
