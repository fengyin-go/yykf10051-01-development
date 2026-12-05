"""养护方案领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。

施工区派工链路下，工长登记方案时从路段领办清单取得实领桩号；方案确认必须
重新验证这些桩号仍被有效领办覆盖、且不包含任何已放行范围。
"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RepairService(BaseModuleService):
    MODULE = "repair"
    ENTITY = "养护方案"
    OPERATION_TERM = "方案确认"
    ACTION_HOLD = None
    LIST_FIELDS = [
        "方案编号", "病害类型", "处置措施", "预估造价", "负责人", "附注",
        "施工区编号", "实领桩号",
    ]
    REQUIRED_FIELDS = ["方案编号", "病害类型", "处置措施"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"方案确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]

    def run_action(self, entry_id: int, action: str):
        # 仅在方案确认这一刻做施工区桩号校验，延迟导入避免与 workzone 循环依赖。
        if action == "方案确认":
            from app.services.workzone import WorkzoneService

            entry = self.get_entry(entry_id)
            if entry is not None:
                try:
                    WorkzoneService().validate_repair_claims(entry)
                except ValueError as exc:
                    return None, str(exc)
        return super().run_action(entry_id, action)
