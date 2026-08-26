"""Schemas for the modules panel — the AI-generated functional modules the
client reviews/edits before confirming, plus the requirement-edit endpoints.

ModuleResponse.requirements is a plain list[str] — the frontend renders each
entry directly (`<li>{r}</li>`, `<input value={r}>`), so the wire shape has
to be strings, not objects. Per-requirement ids/edit-tracking still exist
server-side (see ModuleRequirementResponse) and are exposed only by the
dedicated add/update/delete endpoints below, not by the initial attempt spec.

--- previewHtml: SECURITY-CRITICAL RENDERING CONTRACT, READ BEFORE WIRING UP ---
previewHtml is AI-generated (or safe-placeholder-fallback) markup — see
services/agents/screen_generator.py for how it's produced and validated.
It is UNTRUSTED CONTENT and MUST NEVER be rendered by injecting it into the
main app's DOM (no dangerouslySetInnerHTML / innerHTML / template literals
into a live page) and MUST NEVER be evaluated in the app's JS context. The
only sanctioned way to display it is inside a sandboxed iframe via srcdoc:

    <iframe
      srcdoc="{escaped previewHtml}"
      sandbox="allow-scripts allow-forms"
      style="width:100%; height:100%; border:0;"
    />

Product decision (confirmed): generated screens must be genuinely
interactive, so `allow-scripts allow-forms` is granted. Deliberately still
withheld: `allow-same-origin` (no parent cookies/storage/DOM access),
`allow-top-navigation` (can't navigate the real app away), `allow-popups`
(can't open new windows). Do not add any of those three without that being
its own explicit, separately-signed-off decision — `allow-scripts` alone
does not grant network access or same-origin capability, so the sandbox
attribute is still doing real isolation work here; screen_generator.py's
validation (no fetch/XHR/WebSocket/EventSource/import/external URL) is
what closes the network-call gap that `allow-scripts` by itself leaves
open, and that validation still has to hold if this ever changes.
"""

from uuid import UUID

from app.schemas.base import CamelModel


class ModuleRequirementResponse(CamelModel):
    id: UUID
    text: str
    is_client_edited: bool


class ModuleResponse(CamelModel):
    id: UUID
    title: str
    requirements: list[str]
    preview_html: str  # see module docstring above — sandboxed-iframe-only, never inline-rendered


class AddRequirementRequest(CamelModel):
    text: str


class UpdateRequirementRequest(CamelModel):
    text: str


class ReplaceRequirementsRequest(CamelModel):
    requirements: list[str]


class EditScreenRequest(CamelModel):
    instruction: str


class EditScreenResponse(ModuleResponse):
    # A screen edit spends one of the 3 free trials, same as a full
    # requirement submission (see routers/modules.py) — returned here so
    # the client's trial counter stays in sync without a second request.
    trials_used: int
    trials_remaining: int
    trials_exhausted: bool
