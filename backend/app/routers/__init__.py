"""业务路由汇总：施工区看板等固定路径优先注册，再由通用资源路由兜底。"""
from __future__ import annotations

from app.routers import resource, workzone

ROUTERS = [workzone, resource]
