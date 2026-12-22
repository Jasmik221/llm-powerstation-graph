from typing import Literal

from pydantic import BaseModel, Field, computed_field


class ValidationIssue(BaseModel):
    code: str
    severity: Literal["error", "warning"]
    path: str
    message: str


class ValidationReport(BaseModel):
    issues: list[ValidationIssue] = Field(default_factory=list)

    def add(self, code: str, path: str, message: str, *, warning: bool = False):
        self.issues.append(ValidationIssue(
            code=code, path=path, message=message,
            severity="warning" if warning else "error",
        ))

    @computed_field
    @property
    def status(self) -> Literal["INVALID", "INCOMPLETE", "VALID"]:
        if any(issue.severity == "error" for issue in self.issues):
            return "INVALID"
        return "INCOMPLETE" if self.issues else "VALID"
