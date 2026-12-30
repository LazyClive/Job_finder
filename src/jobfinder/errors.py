"""业务异常：带 HTTP 状态码的显式错误。"""


class JobFinderError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message, status=None, code=None):
        super().__init__(message)
        self.message = message
        if status is not None:
            self.status = status
        if code is not None:
            self.code = code


class NotFoundError(JobFinderError):
    status = 404
    code = "not_found"


class ConflictError(JobFinderError):
    status = 409
    code = "conflict"


class RuleError(JobFinderError):
    """违反 PRD 硬约束（风控、单一事实源、不得自动提交等）。"""
    status = 422
    code = "rule_violated"


# 别名（兼容不同拼写）
JobFinderError = JobFinderError
NotFoundError = NotFoundError
ConflictError = ConflictError
