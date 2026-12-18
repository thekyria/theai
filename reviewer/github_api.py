"""Minimal GitHub REST client: read PR files, upsert one sticky comment."""

from __future__ import annotations

import httpx

API = "https://api.github.com"

# Hidden marker that identifies the reviewer's own comment, so later runs
# update it instead of posting a new one.
MARKER = "<!-- theai-pr-reviewer -->"


class GitHub:
    def __init__(self, token: str, repo: str):
        self.repo = repo
        self._http = httpx.AsyncClient(
            base_url=API,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=30,
        )

    async def close(self) -> None:
        await self._http.aclose()

    async def _get_all(self, path: str) -> list[dict]:
        items, page = [], 1
        while True:
            r = await self._http.get(path, params={"per_page": 100, "page": page})
            r.raise_for_status()
            batch = r.json()
            items.extend(batch)
            if len(batch) < 100:
                return items
            page += 1

    async def pull(self, number: int) -> dict:
        r = await self._http.get(f"/repos/{self.repo}/pulls/{number}")
        r.raise_for_status()
        return r.json()

    async def pull_files(self, number: int) -> list[dict]:
        """Changed files with their unified-diff `patch` (GitHub caps this at 3000 files)."""
        return await self._get_all(f"/repos/{self.repo}/pulls/{number}/files")

    async def file_at(self, path: str, ref: str) -> str | None:
        r = await self._http.get(
            f"/repos/{self.repo}/contents/{path}",
            params={"ref": ref},
            headers={"Accept": "application/vnd.github.raw+json"},
        )
        if r.status_code == 404:
            return None
        r.raise_for_status()
        return r.text

    async def upsert_comment(self, number: int, body: str) -> str:
        body = f"{MARKER}\n{body}"
        comments = await self._get_all(f"/repos/{self.repo}/issues/{number}/comments")
        mine = next(
            (c for c in comments if MARKER in (c.get("body") or "") and c["user"]["type"] == "Bot"),
            None,
        )
        if mine:
            r = await self._http.patch(f"/repos/{self.repo}/issues/comments/{mine['id']}", json={"body": body})
        else:
            r = await self._http.post(f"/repos/{self.repo}/issues/{number}/comments", json={"body": body})
        r.raise_for_status()
        return r.json()["html_url"]
