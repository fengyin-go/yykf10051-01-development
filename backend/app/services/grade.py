"""路况评级领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class GradeService(BaseModuleService):
    def compute_grade(self, segment_id: str):
        from app.store import store
        penalty = 0
        for row in store.rows("crack"):
            if segment_id in row.get("裂缝编号",""): penalty += 2
        for row in store.rows("pothole"):
            if segment_id in row.get("坑槽编号",""): penalty += 3
        for row in store.rows("rut"):
            if segment_id in row.get("车辙编号",""): penalty += 2
        g = "A" if penalty <= 5 else "B" if penalty <= 12 else "C" if penalty <= 20 else "D"
        return {"penalty": penalty, "grade": g}
    MODULE = "grade"
    ENTITY = "路况评级"
    OPERATION_TERM = "评级确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["评级编号", "路段编号", "评定等级", "评定日期", "负责人", "附注"]
    REQUIRED_FIELDS = ["评级编号", "路段编号", "评定等级"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"评级确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
