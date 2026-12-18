"""Model calls through Microsoft Foundry.

Two call paths, picked per model by `api` in models.yaml:
  - "responses": OpenAI-compatible Responses API, via
    AIProjectClient.get_openai_client() (Kimi, GPT and most catalog models).
  - "anthropic": Claude deployments, via the Anthropic Messages endpoint
    on the same Foundry resource.

Auth is DefaultAzureCredential in both cases. No API keys.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from urllib.parse import urlparse

from anthropic import AsyncAnthropicFoundry
from azure.ai.projects.aio import AIProjectClient
from azure.identity.aio import DefaultAzureCredential, get_bearer_token_provider

# Token scope for Foundry. If Claude calls fail with 401, try
# "https://cognitiveservices.azure.com/.default" instead.
FOUNDRY_SCOPE = "https://ai.azure.com/.default"


@dataclass
class ModelSpec:
    name: str  # display name, e.g. "Kimi K3"
    deployment: str  # deployment name in the Foundry project
    api: str = "responses"  # "responses" or "anthropic"
    max_output_tokens: int = 8000


class Foundry:
    """Holds the authenticated clients for one Foundry project."""

    def __init__(self, project_endpoint: str):
        self._endpoint = project_endpoint
        self._credential = DefaultAzureCredential()
        self._project: AIProjectClient | None = None
        self._openai = None
        self._anthropic: AsyncAnthropicFoundry | None = None

    async def __aenter__(self) -> "Foundry":
        self._project = AIProjectClient(endpoint=self._endpoint, credential=self._credential)
        self._openai = self._project.get_openai_client()
        return self

    async def __aexit__(self, *exc) -> None:
        if self._openai is not None:
            await self._openai.close()
        if self._project is not None:
            await self._project.close()
        await self._credential.close()

    def _anthropic_client(self) -> AsyncAnthropicFoundry:
        if self._anthropic is None:
            # Project endpoint: https://<resource>.services.ai.azure.com/api/projects/<project>
            # Claude endpoint:  https://<resource>.services.ai.azure.com/anthropic
            host = urlparse(self._endpoint).netloc
            self._anthropic = AsyncAnthropicFoundry(
                base_url=f"https://{host}/anthropic",
                azure_ad_token_provider=get_bearer_token_provider(self._credential, FOUNDRY_SCOPE),
            )
        return self._anthropic

    async def complete(self, model: ModelSpec, system: str, user: str) -> str:
        """Send one prompt and return the text reply."""
        if model.api == "anthropic":
            msg = await self._anthropic_client().messages.create(
                model=model.deployment,
                max_tokens=model.max_output_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
            return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        if model.api == "responses":
            resp = await self._openai.responses.create(
                model=model.deployment,
                instructions=system,
                input=user,
                max_output_tokens=model.max_output_tokens,
            )
            return resp.output_text
        raise ValueError(f"unknown api {model.api!r} for model {model.name}")


def parse_json(text: str) -> dict:
    """Extract the first JSON object from a model reply.

    Models differ in how well they follow "reply with JSON only", so this
    accepts fenced blocks and leading or trailing prose.
    """
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fenced:
        return json.loads(fenced.group(1))
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in model reply")
    return json.loads(text[start : end + 1])
