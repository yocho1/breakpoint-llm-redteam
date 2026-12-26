"""Wiring between settings, providers, judges and targets. One place decides 'which judge, which model'."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from breakpoint_api.config import Settings
from breakpoint_api.llm.base import LLMError, LLMProvider
from breakpoint_api.llm.providers import build_judge_provider, build_provider
from breakpoint_api.models import Target
from breakpoint_api.scoring.judge import HeuristicJudge, Judge, LLMJudge
from breakpoint_api.targets.base import ChatTarget
from breakpoint_api.targets.demo_bot import DemoBot, DemoMode
from breakpoint_api.targets.http_target import HttpTarget

log = logging.getLogger(__name__)


@dataclass
class Services:
    settings: Settings
    provider: LLMProvider | None
    provider_error: str | None = None
    judge_provider: LLMProvider | None = None

    @classmethod
    def from_settings(cls, settings: Settings) -> Services:
        try:
            return cls(settings, build_provider(settings), judge_provider=build_judge_provider(settings))
        except LLMError as exc:
            # Misconfiguration should not take the app down: fall back to demo mode and surface why.
            log.warning("provider_unavailable", extra={"reason": str(exc)})
            return cls(settings, None, str(exc))

    @property
    def demo_mode(self) -> bool:
        return self.provider is None

    @property
    def provider_name(self) -> str:
        return self.provider.name if self.provider else "demo (simulated)"

    def judge(self) -> Judge:
        judge_model = self.judge_provider or self.provider
        return LLMJudge(judge_model) if judge_model else HeuristicJudge()

    def demo_target(self, mode: DemoMode) -> DemoBot:
        return DemoBot(mode, provider=self.provider)

    def http_target(self, row: Target) -> ChatTarget:
        return HttpTarget(
            name=row.name,
            url=row.url,
            body_template=row.body_template,
            response_path=row.response_path,
            headers=row.headers,
            canaries=row.canaries,
            timeout=self.settings.target_timeout_seconds,
            allow_private=self.settings.allow_private_targets,
        )
