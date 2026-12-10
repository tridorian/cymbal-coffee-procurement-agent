# Copyright 2026 Google LLC

import json
import logging
import pathlib
import re
import unicodedata
from typing import Any

from a2a import types
from a2ui.a2a.extension import get_a2ui_agent_extension
from a2ui.basic_catalog.provider import BasicCatalog
from a2ui.schema.constants import VERSION_0_8, VERSION_0_9
from a2ui.schema.manager import A2uiSchemaManager
from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry, Resource

logger = logging.getLogger(__name__)

A2UI_VERSION = VERSION_0_9
GE_COMPOSITE_CATALOG_ID = (
    "https://www.gstatic.com/vertexaisearch/a2ui/v0_9/"
    "gemini_enterprise_composite_catalog.json"
)

schema_manager = A2uiSchemaManager(
    version=A2UI_VERSION,
    catalogs=[
        BasicCatalog.get_config(version=A2UI_VERSION),
    ],
)
BASIC_CATALOG_ID = schema_manager.supported_catalog_ids[0]
A2UI_CATALOG_ID = GE_COMPOSITE_CATALOG_ID
v08_schema_manager = A2uiSchemaManager(
    version=VERSION_0_8,
    catalogs=[
        BasicCatalog.get_config(version=VERSION_0_8),
    ],
)

_SCHEMAS_DIR = pathlib.Path(__file__).resolve().parent / "schemas"
GE_THEME = {"primaryColor": "#00897B", "font": "Google Sans"}
A2UI_V09_EXTENSION_URI = "https://a2ui.org/a2a-extension/a2ui/v0.9"
A2UI_V08_EXTENSION_URI = "https://a2ui.org/a2a-extension/a2ui/v0.8"
# Basic-catalog component names; everything else in the GE composite catalog
# (Material*, Stepper, VegaChart, Canvas, IFrame*, ...) is a composite component
# that uses canonical v0.9 flat props and must not get basic-catalog rewrites.
_BASIC_CATALOG_COMPONENTS = frozenset(
    {
        "Text", "Image", "Icon", "Video", "AudioPlayer", "Row", "Column",
        "List", "Card", "Tabs", "Modal", "Divider", "Button", "TextField",
        "CheckBox", "ChoicePicker", "Slider", "DateTimeInput",
    }
)


def _composite_component_names() -> frozenset[str]:
    try:
        catalog = json.loads(
            (_SCHEMAS_DIR / "gemini_enterprise_composite_catalog.json").read_text(
                encoding="utf-8"
            )
        )
        names = set(catalog.get("components", {})) - _BASIC_CATALOG_COMPONENTS
        if names:
            return frozenset(names)
    except (OSError, ValueError):  # pragma: no cover - vendored file missing
        pass
    return frozenset(
        {
            "MaterialCard", "MaterialColumn", "MaterialRow", "MaterialText",
            "MaterialDivider", "MaterialIcon", "MaterialBadge",
            "MaterialProgressBar", "MaterialButton", "MaterialTable", "Stepper",
            "MaterialExpansionPanel", "VegaChart",
        }
    )


GE_COMPOSITE_COMPONENTS = _composite_component_names()

_EXAMPLES_DIR = pathlib.Path(__file__).resolve().parent / "a2ui_examples"
_PROMPT_EXAMPLES = ("vegachart_material", "material_dashboard")


def grounding_examples(names: tuple[str, ...] = _PROMPT_EXAMPLES) -> str:
    """Return minified vendored v0.9 examples for prompt grounding."""
    blocks = []
    for name in names:
        try:
            data = json.loads((_EXAMPLES_DIR / f"{name}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):  # pragma: no cover - examples are vendored
            continue
        blocks.append(f"<a2ui-json>{json.dumps(data, separators=(',', ':'))}</a2ui-json>")
    return "\n".join(blocks)


ROLE_DESCRIPTION = (
    "You are the Cymbal Coffee Intelligent Procurement & Inventory Agent powered by Google Cloud. "
    "Your primary function is to monitor real-time IoT telemetry from coffee bean bins and milk containers, "
    "analyze consumption velocity, detect stockout risks, automatically create Purchase Orders (POs), "
    "identify equipment anomalies, and notify store managers and customers. "
    "Always assist store managers with concise, actionable intelligence."
)

# ---------------------------------------------------------------------------
# UI_DESCRIPTION — appended AFTER the SDK's auto-injected schema + workflow
# rules. The SDK already tells the model the full component catalog and the
# <a2ui-json> tag format.  We only need to add domain-specific card design
# guidance and remind the model of strict schema pitfalls.
# ---------------------------------------------------------------------------
UI_DESCRIPTION = f"""\
RESPONSE FORMAT:
Write a brief 1-2 sentence summary, then output A2UI wire-protocol JSON inside <a2ui-json> and </a2ui-json> tags.
ALWAYS output an A2UI card for every response (inventory, analysis, PO confirmation, diagnostics, chart requests). Max 20 components.

OUTPUT: A JSON array with THREE messages: createSurface (with theme {{"primaryColor":"#00897B","font":"Google Sans"}}), updateComponents, then updateDataModel ({{"surfaceId":...,"path":"/","value":{{...}}}}).
Every message MUST include "version":"v0.9". The createSurface message MUST use catalogId "{A2UI_CATALOG_ID}".
Bind dynamic values with {{"path":"/x/y"}} and put the values in updateDataModel. A VegaChart spec MUST be bound by path to a real Vega-Lite v5 OBJECT in the data model (never a JSON string).
The updateComponents list uses flat components: {{"id":"...", "component":"TypeName", ...props}}.
The FIRST component MUST have id "root".

PREFERRED GEMINI ENTERPRISE COMPOSITE CATALOG v0.9 COMPONENTS (use these, never the basic Text/Row/Column):
- MaterialCard: props = {{"appearance": "outlined"|"raised", "align": "stretch", "children": ["id1", ...]}}
- MaterialColumn / MaterialRow: props = {{"children": ["id1", "id2"], "justify": "start"|"spaceBetween"|"center"|"end", "align": "start"|"center"|"end"|"stretch"}}
- MaterialText: props = {{"text": "...", "usageHint": "h1"|"h2"|"h3"|"h4"|"h5"|"body"|"caption"|"subtitle1"|"subtitle2"}}
- MaterialIcon: props = {{"icon": "warning"|"check_circle"|"local_shipping"|"build_circle"|"mark_email_read", "color": "primary"|"accent"|"warn"}}
- MaterialBadge: props = {{"text": "3", "color": "primary"|"accent"|"warn", "children": ["icon_id"]}}
- MaterialProgressBar: props = {{"mode": "determinate", "value": 0..100, "color": "primary"|"accent"|"warn", "ariaLabel": "..."}}
- MaterialButton: props = {{"label": "...", "leadingIcon": "shopping_cart", "appearance": "filled"|"outlined"|"tonal", "color": "primary"|"warn", "action": {{"event":{{"name":"action_name", "context":{{"message":"..."}}}}}}}}
- MaterialDivider: props = {{}}
- MaterialTable: props = {{"columns": [{{"header": "Detail", "field": "k"}}], "rows": [{{"k": "string_value"}}]}}
- Stepper: props = {{"activeStep": 2, "steps": [{{"title": "...", "helpText": "...", "status": "completed"|"in_progress"|"pending"}}]}}
- VegaChart: props = {{"spec": {{"path": "/charts/main"}}, "height": 220}}  (data model holds the Vega-Lite v5 object)
- MaterialGridList: props = {{"cols": 2, "rowHeight": "120px", "children": ["tile1", ...]}} (tiles are MaterialCard)
- MaterialProgressSpinner: props = {{"mode": "determinate", "value": {{"path": "/gauge"}}, "diameter": 56, "color": "primary"|"accent"|"warn"}} (circular gauge)
- MaterialTabs: props = {{"activeTab": {{"path": "/activeTab"}}, "tabs": [{{"label": "Critical", "content": "tab_id"}}]}}
- MaterialMenu: props = {{"icon": "more_vert", "options": [{{"label": "Reorder", "value": "reorder"}}], "action": {{"event": {{"name": "bin_menu", "context": {{}}}}}}}}
- MaterialSelect / MaterialChips: props = {{"options": [{{"label": "..", "value": ".."}}], "value": {{"path": "/x"}}}}
- MaterialSlider: props = {{"min": 1, "max": 20, "step": 0.5, "value": {{"path": "/qty"}}}}; MaterialSlideToggle: props = {{"label": "..", "checked": {{"path": "/flag"}}}}
- MaterialExpansionPanel: props = {{"title": "..", "description": "..", "expanded": false, "children": ["id"]}}
- Canvas (must be the root): props = {{"cardTitle": "..", "cardIcon": "space_dashboard", "autoOpen": true, "children": ["panel"]}} wrapping native MaterialColumn, MaterialTabs, MaterialTable, and VegaChart components.

STRICT RULES TO PREVENT FORM VALIDATION ERRORS:
1. MaterialCard uses "children" (array of IDs) — NOT "child".
2. MaterialText uses "usageHint" — NOT "variant".
3. MaterialButton uses "label" — NOT "child".
4. Every cell in MaterialTable.rows MUST be a string.
5. No emoji — ASCII text only.
6. Every ID in "children" MUST exist as a component in the same updateComponents, and every component MUST be reachable from "root".
7. Every {{"path": ...}} MUST resolve to a value in updateDataModel.
8. Button action names carry routing: reorder_form_<store>_<item>, track_po_<po>, diag_<store>, analyze_<store>_<item>, open_canvas_fleet, view_budget, view_fleet, tab_beans, tab_milk.
9. Card content MUST agree with tool results: never claim equipment is nominal while showing warnings, and never invent critical stock. A healthy fleet gets a green nominal card.

TOOL USAGE:
- Always call get_bin_telemetry() for inventory — never fabricate stock levels
- get_bin_telemetry(store_id="all") for fleet, get_bin_telemetry(store_id="downtown-flagship") for single store
- Call generate_telemetry_chart() for chart/graph requests
- Call analyze_consumption_patterns() for velocity/trend questions
- Call create_purchase_order() when user confirms a reorder
- Call detect_equipment_anomalies() for equipment/health scans
- Telemetry is always available — never say the backend is offline

VALID EXAMPLES (v0.9, 3 messages each; reuse the structure, replace the data):
{grounding_examples()}
"""


a2ui_system_prompt = schema_manager.generate_system_prompt(
    role_description=ROLE_DESCRIPTION,
    ui_description=UI_DESCRIPTION,
)


def get_a2ui_extensions():
    """Return the A2UI extensions advertised by the A2A endpoint.

    Only v0.9 with the Gemini Enterprise composite catalog is advertised (like
    Google's official Gemini Enterprise sample). Advertising v0.8 first made
    clients negotiate v0.8 and downgraded Material cards to plain text.
    """
    return [
        get_a2ui_agent_extension(
            A2UI_VERSION,
            False,
            [GE_COMPOSITE_CATALOG_ID],
        ),
    ]


def _schema_validator(
    manager: A2uiSchemaManager = schema_manager,
) -> Draft202012Validator:
    """Build a validator from the exact schemas loaded by an A2UI SDK manager."""
    catalog = manager.get_selected_catalog()
    catalog_alias = (
        catalog.s2c_schema["$id"].rsplit("/", 1)[0] + "/catalog.json"
    )
    registry = Registry()
    for uri, schema in (
        (catalog.common_types_schema["$id"], catalog.common_types_schema),
        (catalog.catalog_schema["$id"], catalog.catalog_schema),
        (catalog_alias, catalog.catalog_schema),
    ):
        registry = registry.with_resource(uri, Resource.from_contents(schema))
    return Draft202012Validator(catalog.s2c_schema, registry=registry)


def _load_ge_composite_catalog() -> tuple[dict[str, Any], Registry]:
    """Load the vendored GE v0.9 composite catalog and common_types offline."""
    catalog = json.loads(
        (_SCHEMAS_DIR / "gemini_enterprise_composite_catalog.json").read_text(
            encoding="utf-8"
        )
    )
    common_types = json.loads(
        (_SCHEMAS_DIR / "common_types.json").read_text(encoding="utf-8")
    )
    registry = (
        Registry()
        .with_resource(
            GE_COMPOSITE_CATALOG_ID,
            Resource.from_contents(catalog),
        )
        .with_resource(
            "https://a2ui.org/specification/v0_9/catalog.json",
            Resource.from_contents(catalog),
        )
        .with_resource(
            "https://a2ui.org/specification/v0_9/common_types.json",
            Resource.from_contents(common_types),
        )
    )
    return catalog, registry


def _iter_component_refs(comp: dict[str, Any]) -> list[str]:
    """Return every component id referenced by a v0.9 component."""
    refs: list[str] = []
    children = comp.get("children")
    if isinstance(children, list):
        refs.extend(c for c in children if isinstance(c, str))
    elif isinstance(children, dict) and isinstance(children.get("componentId"), str):
        refs.append(children["componentId"])
    for key in ("child", "header", "trigger", "content", "titleAction", "headerAction"):
        if isinstance(comp.get(key), str):
            refs.append(comp[key])
    for tab in comp.get("tabs") or []:
        if isinstance(tab, dict):
            for key in ("content", "child"):
                if isinstance(tab.get(key), str):
                    refs.append(tab[key])
    for step in comp.get("steps") or []:
        if isinstance(step, dict) and isinstance(step.get("child"), str):
            refs.append(step["child"])
    return refs


def _iter_paths(value: Any, skip_keys: frozenset[str] = frozenset({"children"})):
    """Yield every data-binding path in a nested component structure."""
    if isinstance(value, dict):
        if set(value) == {"path"} and isinstance(value["path"], str):
            yield value["path"]
            return
        for key, item in value.items():
            if key in skip_keys and isinstance(item, dict):
                continue
            yield from _iter_paths(item, skip_keys)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_paths(item, skip_keys)


def resolve_json_pointer(data: Any, pointer: str) -> Any:
    """Resolve a JSON pointer against a data model; raise KeyError if absent."""
    if pointer in ("", "/"):
        return data
    current = data
    for raw in pointer.lstrip("/").split("/"):
        token = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict) and token in current:
            current = current[token]
        elif isinstance(current, list) and token.isdigit() and int(token) < len(current):
            current = current[int(token)]
        else:
            raise KeyError(pointer)
    return current


def apply_data_model_update(model: dict[str, Any], update: dict[str, Any]) -> dict[str, Any]:
    """Apply one v0.9 updateDataModel payload to a data model dict."""
    path = update.get("path", "/")
    value = update.get("value")
    if path in ("", "/"):
        return dict(value) if isinstance(value, dict) else {}
    tokens = [t.replace("~1", "/").replace("~0", "~") for t in path.lstrip("/").split("/")]
    cursor = model
    for token in tokens[:-1]:
        nxt = cursor.get(token)
        if not isinstance(nxt, dict):
            nxt = {}
            cursor[token] = nxt
        cursor = nxt
    cursor[tokens[-1]] = value
    return model


def _validate_surface_graph(
    surface_id: str,
    components: list[dict[str, Any]],
    data_model: dict[str, Any],
) -> None:
    """Check ids, root, dangling children, orphans and data-binding paths."""
    ids = [c["id"] for c in components]
    if len(set(ids)) != len(ids):
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        raise ValidationError(f"Surface {surface_id!r} has duplicate component ids: {dupes}")
    by_id = {c["id"]: c for c in components}
    if "root" not in by_id:
        raise ValidationError(f"Surface {surface_id!r} has no component with id 'root'.")
    reachable: set[str] = set()
    stack = ["root"]
    while stack:
        cid = stack.pop()
        if cid in reachable:
            continue
        reachable.add(cid)
        for ref in _iter_component_refs(by_id[cid]):
            if ref not in by_id:
                raise ValidationError(
                    f"Component {cid!r} references missing child id {ref!r}."
                )
            stack.append(ref)
    orphans = sorted(set(by_id) - reachable)
    if orphans:
        raise ValidationError(f"Surface {surface_id!r} has orphan components: {orphans}")
    for comp in components:
        for path in _iter_paths(comp):
            if not path.startswith("/"):
                raise ValidationError(
                    f"Component {comp['id']!r} uses non-absolute path {path!r}."
                )
            try:
                resolved = resolve_json_pointer(data_model, path)
            except KeyError:
                raise ValidationError(
                    f"Component {comp['id']!r} binds path {path!r} that is missing "
                    "from the data model."
                ) from None
            if comp.get("component") == "VegaChart" and comp.get("spec") == {"path": path}:
                if not isinstance(resolved, dict):
                    raise ValidationError(
                        f"VegaChart {comp['id']!r} spec at {path!r} must be a "
                        "Vega-Lite object, not a string."
                    )


def _validate_ge_composite_messages(
    messages: list[dict[str, Any]], *, full: bool = True
) -> None:
    """Validate GE Composite Catalog v0.9 messages, components, and bindings offline."""
    catalog, registry = _load_ge_composite_catalog()
    defs = catalog.get("$defs", {})
    components_map = catalog.get("components", {})
    theme_schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$defs": defs,
        **defs.get("theme", {}),
    }

    created: set[str] = set()
    components_by_surface: dict[str, list[dict[str, Any]]] = {}
    data_models: dict[str, dict[str, Any]] = {}
    for message in messages:
        if message.get("version") != "v0.9":
            raise ValidationError("Every A2UI v0.9 message must set version='v0.9'.")
        if "createSurface" in message:
            cs = message["createSurface"]
            if not isinstance(cs, dict) or not cs.get("surfaceId"):
                raise ValidationError("createSurface requires a non-empty surfaceId.")
            if cs.get("catalogId") != GE_COMPOSITE_CATALOG_ID:
                raise ValidationError("createSurface must use the GE composite catalogId.")
            if "theme" in cs:
                Draft202012Validator(theme_schema, registry=registry).validate(cs["theme"])
            created.add(cs["surfaceId"])
            data_models.setdefault(cs["surfaceId"], {})
            continue
        if "updateComponents" in message:
            uc = message["updateComponents"]
            if not isinstance(uc, dict) or not isinstance(uc.get("components"), list):
                raise ValidationError("updateComponents requires a components list.")
            sid = uc.get("surfaceId")
            if full and sid not in created:
                raise ValidationError(
                    f"updateComponents for {sid!r} precedes its createSurface."
                )
            for comp in uc["components"]:
                if not isinstance(comp, dict) or not comp.get("id"):
                    raise ValidationError("Every component requires a non-empty id.")
                comp_type = comp.get("component")
                if comp_type not in components_map:
                    raise ValidationError(
                        f"Unknown GE Composite component: {comp_type!r}"
                    )
                wrapped_schema = {
                    "$schema": "https://json-schema.org/draft/2020-12/schema",
                    "$defs": defs,
                    **components_map[comp_type],
                }
                Draft202012Validator(wrapped_schema, registry=registry).validate(comp)
            components_by_surface.setdefault(sid, []).extend(uc["components"])
            continue
        if "updateDataModel" in message:
            udm = message["updateDataModel"]
            if not isinstance(udm, dict) or not udm.get("surfaceId") or (
                full and udm.get("surfaceId") not in created
            ):
                raise ValidationError("updateDataModel requires a created surfaceId.")
            if "path" in udm and not str(udm["path"]).startswith("/"):
                raise ValidationError("updateDataModel path must be a JSON pointer.")
            sid = udm["surfaceId"]
            data_models[sid] = apply_data_model_update(data_models.get(sid, {}), udm)
            continue
        if "deleteSurface" in message:
            continue
        raise ValidationError(f"Unsupported A2UI v0.9 message keys: {list(message)}")

    if not full:
        return
    for sid, comps in components_by_surface.items():
        _validate_surface_graph(sid, comps, data_models.get(sid, {}))


def validate_a2ui_message(message: dict[str, Any]) -> None:
    """Raise jsonschema.ValidationError when a message is not valid A2UI v0.9."""
    if (
        isinstance(message.get("createSurface"), dict)
        and message["createSurface"].get("catalogId") == GE_COMPOSITE_CATALOG_ID
    ):
        _validate_ge_composite_messages([message], full=False)
        return
    _schema_validator().validate(message)


def validate_a2ui_messages(messages: list[dict[str, Any]]) -> None:
    """Validate every A2UI v0.9 wire message in order."""
    is_composite = any(
        isinstance(m.get("createSurface"), dict)
        and m["createSurface"].get("catalogId") == GE_COMPOSITE_CATALOG_ID
        for m in messages
    )
    if is_composite:
        _validate_ge_composite_messages(messages)
        return
    validator = _schema_validator()
    for message in messages:
        validator.validate(message)


def validate_a2ui_v08_messages(messages: list[dict[str, Any]]) -> None:
    """Validate every A2UI v0.8 wire message in order."""
    v08_schema_manager.get_selected_catalog().validator.validate(messages)


def _literal_value(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    for key in ("literalString", "literalNumber", "literalBoolean"):
        if key in value:
            return value[key]
    return value


def _ascii_text(value: Any) -> Any:
    """Return renderer-safe ASCII for visible A2UI text."""
    if not isinstance(value, str):
        return value
    replacements = str.maketrans(
        {
            "\u2013": "-",
            "\u2014": "-",
            "\u2018": "'",
            "\u2019": "'",
            "\u201c": '"',
            "\u201d": '"',
            "\u2026": "...",
            "\u00b0": " degrees ",
        }
    )
    ascii_value = (
        unicodedata.normalize("NFKD", value.translate(replacements))
        .encode("ascii", errors="ignore")
        .decode("ascii")
    )
    ascii_value = re.sub(r"^\s*(?:\?{2,}\s*)+", "", ascii_value)
    return re.sub(r"[^\S\n]+", " ", ascii_value).strip()


def _normalize_action(action: Any) -> Any:
    if not isinstance(action, dict) or "event" in action or "functionCall" in action:
        return action
    context = action.get("context", {})
    if isinstance(context, list):
        context = {
            item["key"]: _literal_value(item.get("value"))
            for item in context
            if isinstance(item, dict) and "key" in item
        }
    return {
        "event": {
            "name": action.get("name", "action"),
            "context": context,
        }
    }


def _sanitize_composite_props(props: dict[str, Any]) -> dict[str, Any]:
    """Sanitize visible strings in GE Composite Catalog properties."""
    for key in ("text", "label", "title", "description", "ariaLabel"):
        if key in props:
            props[key] = _ascii_text(_literal_value(props[key]))
    if isinstance(props.get("rows"), list):
        props["rows"] = [
            {k: _ascii_text(str(v)) for k, v in row.items()}
            if isinstance(row, dict)
            else row
            for row in props["rows"]
        ]
    if isinstance(props.get("steps"), list):
        clean_steps = []
        for step in props["steps"]:
            if isinstance(step, dict):
                s = dict(step)
                if "title" in s:
                    s["title"] = _ascii_text(str(s["title"]))
                if "helpText" in s:
                    s["helpText"] = _ascii_text(str(s["helpText"]))
                clean_steps.append(s)
            else:
                clean_steps.append(step)
        props["steps"] = clean_steps
    if "action" in props:
        props["action"] = _normalize_action(props["action"])
    return props


def normalize_a2ui_component(component: dict[str, Any]) -> dict[str, Any]:
    """Convert v0.8 or early flat component syntax to canonical A2UI v0.9."""
    component_id = component.get("id")
    raw_component = component.get("component")

    if isinstance(raw_component, dict) and raw_component:
        component_type, raw_props = next(iter(raw_component.items()))
        props = dict(raw_props) if isinstance(raw_props, dict) else {}
    else:
        component_type = raw_component or component.get("type") or "Text"
        props = {
            key: value
            for key, value in component.items()
            if key not in {"id", "type", "component"}
        }

    if isinstance(props.get("children"), dict) and "explicitList" in props["children"]:
        props["children"] = props["children"]["explicitList"]
    if "distribution" in props:
        props["justify"] = props.pop("distribution")
    if "alignment" in props:
        props["align"] = props.pop("alignment")

    if component_type in GE_COMPOSITE_COMPONENTS:
        props = _sanitize_composite_props(props)
        return {"id": component_id, "component": component_type, **props}

    if "usageHint" in props:
        props["variant"] = props.pop("usageHint")
    if "primary" in props:
        props["variant"] = "primary" if props.pop("primary") else "default"
    if "text" in props:
        props["text"] = _ascii_text(_literal_value(props["text"]))
    if "url" in props:
        props["url"] = _literal_value(props["url"])
    if "altText" in props and "description" not in props:
        props["description"] = props.pop("altText")
    if "description" in props:
        props["description"] = _ascii_text(_literal_value(props["description"]))
    if "action" in props:
        props["action"] = _normalize_action(props["action"])

    return {"id": component_id, "component": component_type, **props}


def build_v09_surface(
    surface_id: str,
    components: list[dict[str, Any]],
    root_id: str | None = None,
) -> list[dict[str, Any]]:
    """Build canonical createSurface/updateComponents messages."""
    normalized = [normalize_a2ui_component(component) for component in components]
    selected_root = root_id or (normalized[0].get("id") if normalized else None)
    if selected_root != "root":
        normalized.insert(
            0,
            {
                "id": "root",
                "component": "Column",
                "children": [selected_root] if selected_root else [],
            },
        )

    return [
        {
            "version": "v0.9",
            "createSurface": {
                "surfaceId": surface_id,
                "catalogId": A2UI_CATALOG_ID,
                "theme": dict(GE_THEME),
            },
        },
        {
            "version": "v0.9",
            "updateComponents": {
                "surfaceId": surface_id,
                "components": normalized,
            },
        },
    ]


def apply_vega_theme(spec: dict[str, Any], theme_mode: str = "dark") -> dict[str, Any]:
    """Attach Light or Dark color tokens to a Vega-Lite spec so charts stay crisp."""
    is_light = str(theme_mode).lower().strip() == "light"
    ink = "#1F2937" if is_light else "#E8EAED"
    grid = "#E5E7EB" if is_light else "#3C4043"
    bg = "#FFFFFF" if is_light else "transparent"
    themed = dict(spec)
    cfg = dict(themed.get("config") or {})
    cfg.update(
        {
            "background": bg,
            "title": {"color": ink},
            "axis": {"labelColor": ink, "titleColor": ink, "gridColor": grid, "domainColor": grid},
            "legend": {"labelColor": ink, "titleColor": ink},
            "view": {"stroke": "transparent"},
        }
    )
    themed["config"] = cfg
    return themed


def assemble_surface(
    surface_id: str,
    components: list[dict[str, Any]],
    data: dict[str, Any] | None = None,
    theme_mode: str | None = None,
) -> list[dict[str, Any]]:
    """Build the canonical 3-message v0.9 surface: create, components, data model.

    components must already contain an id == 'root' component. Visible
    strings are normalized to renderer-safe ASCII by normalize_a2ui_component.
    """
    if theme_mode is None:
        try:
            from app.a2ui_data import get_theme_mode

            theme_mode = get_theme_mode()
        except Exception:
            theme_mode = "dark"
    is_light = str(theme_mode).lower().strip() == "light"
    theme = dict(GE_THEME)
    theme["primaryColor"] = "#00695C" if is_light else "#00897B"
    return [
        {
            "version": "v0.9",
            "createSurface": {
                "surfaceId": surface_id,
                "catalogId": A2UI_CATALOG_ID,
                "theme": theme,
            },
        },
        {
            "version": "v0.9",
            "updateComponents": {
                "surfaceId": surface_id,
                "components": [normalize_a2ui_component(c) for c in components],
            },
        },
        {
            "version": "v0.9",
            "updateDataModel": {
                "surfaceId": surface_id,
                "path": "/",
                "value": data or {},
            },
        },
    ]


def normalize_a2ui_messages(
    messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Normalize complete legacy or current wire messages to A2UI v0.9."""
    if messages and all(
        message.get("version") == "v0.9"
        and any(key in message for key in ("createSurface", "updateComponents", "updateDataModel", "deleteSurface"))
        for message in messages
    ):
        normalized_messages = []
        for message in messages:
            update = message.get("updateComponents")
            if isinstance(update, dict):
                message = {
                    **message,
                    "updateComponents": {
                        **update,
                        "components": [
                            normalize_a2ui_component(component)
                            for component in update.get("components", [])
                        ],
                    },
                }
            normalized_messages.append(message)
        return sorted(
            normalized_messages,
            key=lambda message: "createSurface" not in message,
        )

    surface_id = "main"
    root_id = None
    components: list[dict[str, Any]] = []
    for message in messages:
        if "beginRendering" in message:
            begin = message["beginRendering"]
            surface_id = begin.get("surfaceId", surface_id)
            root_id = begin.get("root", root_id)
        if "surfaceUpdate" in message:
            update = message["surfaceUpdate"]
            surface_id = update.get("surfaceId", surface_id)
            components = update.get("components", components)

    if components:
        return build_v09_surface(surface_id, components, root_id)
    return messages


def _v08_dynamic_value(value: Any) -> Any:
    if isinstance(value, dict):
        return value
    if isinstance(value, bool):
        return {"literalBoolean": value}
    if isinstance(value, (int, float)):
        return {"literalNumber": value}
    return {"literalString": str(value)}


def _v08_action(action: Any) -> Any:
    if not isinstance(action, dict) or "event" not in action:
        return action
    event = action["event"]
    context = event.get("context", {})
    return {
        "name": event.get("name", "action"),
        "context": [
            {"key": key, "value": _v08_dynamic_value(value)}
            for key, value in context.items()
        ],
    }


def _v08_component(component: dict[str, Any]) -> dict[str, Any]:
    component_type = component["component"]
    props = {
        key: value
        for key, value in component.items()
        if key not in {"id", "component"}
    }

    if isinstance(props.get("children"), list):
        props["children"] = {"explicitList": props["children"]}
    if "justify" in props:
        props["distribution"] = props.pop("justify")
    if "align" in props:
        props["alignment"] = props.pop("align")
    if component_type == "Text":
        if "text" in props:
            props["text"] = _v08_dynamic_value(props["text"])
        if "variant" in props:
            props["usageHint"] = props.pop("variant")
    elif component_type == "Image":
        if "url" in props:
            props["url"] = _v08_dynamic_value(props["url"])
        if "description" in props:
            props["altText"] = _v08_dynamic_value(props.pop("description"))
        if "variant" in props:
            props["usageHint"] = props.pop("variant")
        if props.get("fit") == "scaleDown":
            props["fit"] = "scale-down"
    elif component_type == "Icon" and "name" in props:
        props["name"] = _v08_dynamic_value(props["name"])
    elif component_type == "Button":
        if "variant" in props:
            props["primary"] = props.pop("variant") == "primary"
        if "action" in props:
            props["action"] = _v08_action(props["action"])

    return {
        "id": component["id"],
        "component": {component_type: props},
    }


def _v08_components_for_composite(component: dict[str, Any]) -> list[dict[str, Any]]:
    """Downgrade a GE Composite Catalog v0.9 component to valid A2UI v0.8 Basic components."""
    cid = component["id"]
    ctype = component["component"]

    if ctype == "MaterialCard":
        children = component.get("children", [])
        if len(children) == 1:
            return [{"id": cid, "component": {"Card": {"child": children[0]}}}]
        col_id = f"{cid}__v08_col"
        return [
            {"id": cid, "component": {"Card": {"child": col_id}}},
            {
                "id": col_id,
                "component": {
                    "Column": {
                        "children": {"explicitList": children},
                        "alignment": component.get("align", "stretch"),
                    }
                },
            },
        ]

    if ctype in ("MaterialColumn", "MaterialRow"):
        basic_type = "Column" if ctype == "MaterialColumn" else "Row"
        props: dict[str, Any] = {
            "children": {"explicitList": component.get("children", [])},
        }
        if "justify" in component:
            props["distribution"] = component["justify"]
        if "align" in component:
            props["alignment"] = component["align"]
        return [{"id": cid, "component": {basic_type: props}}]

    if ctype == "MaterialText":
        hint = component.get("usageHint", "body")
        if hint not in {"h1", "h2", "h3", "h4", "h5", "caption", "body"}:
            hint = "h3" if "subtitle" in hint else "body"
        return [
            {
                "id": cid,
                "component": {
                    "Text": {
                        "text": _v08_dynamic_value(component.get("text", "")),
                        "usageHint": hint,
                    }
                },
            }
        ]

    if ctype == "MaterialDivider":
        return [{"id": cid, "component": {"Divider": {"axis": "horizontal"}}}]

    if ctype == "MaterialIcon":
        v08_icon_map = {
            "warning": "warning",
            "notifications_active": "notifications",
            "notifications": "notifications",
            "check_circle": "check",
            "trending_down": "info",
            "mark_email_read": "mail",
            "local_shipping": "send",
            "build_circle": "settings",
            "bar_chart": "info",
        }
        raw_icon = str(component.get("icon", "info"))
        mapped_icon = v08_icon_map.get(raw_icon, "info")
        return [
            {
                "id": cid,
                "component": {
                    "Icon": {"name": _v08_dynamic_value(mapped_icon)}
                },
            }
        ]

    if ctype == "MaterialBadge":
        children = list(component.get("children", []))
        badge_text = component.get("text", "")
        if badge_text:
            lbl_id = f"{cid}__v08_badge"
            return [
                {
                    "id": cid,
                    "component": {
                        "Row": {"children": {"explicitList": [*children, lbl_id]}}
                    },
                },
                {
                    "id": lbl_id,
                    "component": {
                        "Text": {
                            "text": _v08_dynamic_value(f"[{badge_text}]"),
                            "usageHint": "caption",
                        }
                    },
                },
            ]
        return [{"id": cid, "component": {"Row": {"children": {"explicitList": children}}}}]

    if ctype == "MaterialProgressBar":
        val = float(component.get("value", 0) or 0)
        filled = max(0, min(10, round(val / 10)))
        bar = f"[{'=' * filled}{'.' * (10 - filled)}] {val:.0f}%"
        return [
            {
                "id": cid,
                "component": {
                    "Text": {"text": _v08_dynamic_value(bar), "usageHint": "caption"}
                },
            }
        ]

    if ctype == "MaterialButton":
        lbl_id = f"{cid}__v08_lbl"
        btn_props: dict[str, Any] = {
            "child": lbl_id,
            "primary": component.get("appearance") in ("filled", "elevated", "tonal"),
        }
        if "action" in component:
            btn_props["action"] = _v08_action(component["action"])
        return [
            {"id": cid, "component": {"Button": btn_props}},
            {
                "id": lbl_id,
                "component": {
                    "Text": {
                        "text": _v08_dynamic_value(component.get("label", "Action")),
                        "usageHint": "body",
                    }
                },
            },
        ]

    if ctype == "MaterialTable":
        cols = component.get("columns", [])
        rows = component.get("rows", [])
        row_ids = []
        extra: list[dict[str, Any]] = []
        for idx, r in enumerate(rows):
            rid = f"{cid}__r{idx}"
            row_ids.append(rid)
            line = " | ".join(
                str(r.get(c.get("field", ""), "")) for c in cols if isinstance(r, dict)
            )
            extra.append(
                {
                    "id": rid,
                    "component": {
                        "Text": {"text": _v08_dynamic_value(line), "usageHint": "body"}
                    },
                }
            )
        return [
            {"id": cid, "component": {"Column": {"children": {"explicitList": row_ids}}}},
            *extra,
        ]

    if ctype == "Stepper":
        steps = component.get("steps", [])
        step_ids = []
        extra_steps: list[dict[str, Any]] = []
        for idx, s in enumerate(steps):
            sid = f"{cid}__s{idx}"
            step_ids.append(sid)
            status = str(s.get("status", "pending")).upper()
            title = str(s.get("title", ""))
            help_text = str(s.get("helpText", ""))
            txt = f"[{status}] {title}" + (f" - {help_text}" if help_text else "")
            extra_steps.append(
                {
                    "id": sid,
                    "component": {
                        "Text": {"text": _v08_dynamic_value(txt), "usageHint": "body"}
                    },
                }
            )
        return [
            {"id": cid, "component": {"Column": {"children": {"explicitList": step_ids}}}},
            *extra_steps,
        ]

    if ctype == "MaterialExpansionPanel":
        children = list(component.get("children", []))
        title = component.get("title", "")
        desc = component.get("description", "")
        hdr_id = f"{cid}__v08_hdr"
        return [
            {
                "id": cid,
                "component": {
                    "Column": {"children": {"explicitList": [hdr_id, *children]}}
                },
            },
            {
                "id": hdr_id,
                "component": {
                    "Text": {
                        "text": _v08_dynamic_value(
                            f"{title}: {desc}" if desc else title
                        ),
                        "usageHint": "h3",
                    }
                },
            },
        ]

    if ctype in ("MaterialGridList", "Canvas", "MaterialTab"):
        return [
            {
                "id": cid,
                "component": {
                    "Column": {"children": {"explicitList": list(component.get("children", []))}}
                },
            }
        ]

    if ctype == "MaterialTabs":
        tab_ids = []
        extra_tabs: list[dict[str, Any]] = []
        for idx, tab in enumerate(component.get("tabs") or []):
            hid = f"{cid}__t{idx}"
            tab_ids.append(hid)
            extra_tabs.append(
                {
                    "id": hid,
                    "component": {
                        "Text": {
                            "text": _v08_dynamic_value(str(tab.get("label", ""))),
                            "usageHint": "h4",
                        }
                    },
                }
            )
            if isinstance(tab.get("content"), str):
                tab_ids.append(tab["content"])
        return [
            {"id": cid, "component": {"Column": {"children": {"explicitList": tab_ids}}}},
            *extra_tabs,
        ]

    if ctype == "MaterialProgressSpinner":
        val = float(component.get("value", 0) or 0)
        return [
            {
                "id": cid,
                "component": {
                    "Text": {
                        "text": _v08_dynamic_value(f"{val:.0f}%"),
                        "usageHint": "h3",
                    }
                },
            }
        ]

    if ctype in (
        "MaterialMenu", "MaterialSelect", "MaterialChips", "MaterialSlider",
        "MaterialSlideToggle", "MaterialButtonToggle", "MaterialRadioButton",
        "MaterialIconButton", "IFrameSrcdoc", "IFrameUrl",
    ):
        label = (
            component.get("label")
            or component.get("ariaLabel")
            or component.get("title")
            or ctype
        )
        note = " (interactive control - open in an A2UI v0.9 client)" if ctype != "MaterialIconButton" else ""
        return [
            {
                "id": cid,
                "component": {
                    "Text": {
                        "text": _v08_dynamic_value(f"{label}{note}"),
                        "usageHint": "caption",
                    }
                },
            }
        ]

    if ctype == "VegaChart":
        spec = component.get("spec", {})
        title = spec.get("title", "Telemetry Chart") if isinstance(spec, dict) else "Chart"
        return [
            {
                "id": cid,
                "component": {
                    "Text": {
                        "text": _v08_dynamic_value(f"{title} (VegaChart)"),
                        "usageHint": "caption",
                    }
                },
            }
        ]

    return [_v08_component(component)]


def _substitute_bindings(value: Any, model: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        if set(value) == {"path"} and isinstance(value["path"], str):
            try:
                return resolve_json_pointer(model, value["path"])
            except KeyError:
                return ""
        return {k: _substitute_bindings(v, model) for k, v in value.items()}
    if isinstance(value, list):
        return [_substitute_bindings(v, model) for v in value]
    return value


def _resolve_bindings_for_v08(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Inline v0.9 data-model bindings as literals (v0.8 downgrade has no bindings)."""
    models: dict[str, dict[str, Any]] = {}
    for message in messages:
        udm = message.get("updateDataModel")
        if isinstance(udm, dict) and udm.get("surfaceId"):
            sid = udm["surfaceId"]
            models[sid] = apply_data_model_update(models.get(sid, {}), udm)
    out: list[dict[str, Any]] = []
    for message in messages:
        update = message.get("updateComponents")
        if isinstance(update, dict):
            model = models.get(update.get("surfaceId"), {})
            message = {
                **message,
                "updateComponents": {
                    **update,
                    "components": [
                        _substitute_bindings(c, model)
                        for c in update.get("components", [])
                    ],
                },
            }
        out.append(message)
    return out


def convert_v09_messages_to_v08(
    messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Convert canonical v0.9 surface messages to GE-compatible A2UI v0.8."""
    messages = _resolve_bindings_for_v08(messages)
    roots = {}
    for message in messages:
        update = message.get("updateComponents")
        if not isinstance(update, dict):
            continue
        components = update.get("components", [])
        root = next(
            (
                component.get("id")
                for component in components
                if component.get("id") == "root"
            ),
            components[0].get("id", "root") if components else "root",
        )
        roots[update["surfaceId"]] = root
    converted: list[dict[str, Any]] = []
    for message in messages:
        if isinstance((create := message.get("createSurface")), dict):
            surface_id = create["surfaceId"]
            converted.append(
                {
                    "beginRendering": {
                        "surfaceId": surface_id,
                        "root": roots.get(surface_id, "root"),
                    }
                }
            )
        elif isinstance((update := message.get("updateComponents")), dict):
            v08_components: list[dict[str, Any]] = []
            for component in update.get("components", []):
                if component.get("component") in GE_COMPOSITE_COMPONENTS:
                    v08_components.extend(_v08_components_for_composite(component))
                else:
                    v08_components.append(_v08_component(component))
            converted.append(
                {
                    "surfaceUpdate": {
                        "surfaceId": update["surfaceId"],
                        "components": v08_components,
                    }
                }
            )
        elif "updateDataModel" in message:
            # Bindings were inlined as literals by _resolve_bindings_for_v08.
            continue
        elif isinstance((delete := message.get("deleteSurface")), dict):
            converted.append({"deleteSurface": delete})
    return converted


def _fix_json_string(s: str) -> str:
    """Attempt to fix common LLM JSON mistakes."""
    # Remove trailing commas before } or ]
    s = re.sub(r",\s*([}\]])", r"\1", s)
    return s


def extract_json_payload(json_str: str) -> dict | None:
    """Robustly extract and parse JSON payload from various formats.

    Handles: {a2ui_messages: [...]}, [{...}], {root, components}, etc.
    Always returns a dict (wrapping arrays in a2ui_messages if needed).
    """
    if not json_str:
        return None
    clean = json_str.strip()

    # Strip markdown code fences
    if clean.startswith("```json"):
        clean = clean[7:]
    elif clean.startswith("```"):
        clean = clean[3:]
    if clean.endswith("```"):
        clean = clean[:-3]
    clean = clean.strip()

    def _try_parse(s: str):
        """Try parsing a string as JSON, with trailing comma fix fallback."""
        try:
            return json.loads(s)
        except json.JSONDecodeError:
            pass
        try:
            return json.loads(_fix_json_string(s))
        except json.JSONDecodeError:
            return None

    def _normalize(parsed):
        """Normalize parsed JSON to always return a dict."""
        if isinstance(parsed, dict):
            return parsed
        if isinstance(parsed, list):
            # Wrap array in a2ui_messages — handles v0.9 array format
            return {"a2ui_messages": parsed}
        return None

    # Try parsing the whole string first (handles both objects and arrays)
    result = _try_parse(clean)
    if result is not None:
        return _normalize(result)

    # Find the outermost {...} or [...]
    first_brace = clean.find("{")
    first_bracket = clean.find("[")

    # Determine which comes first
    if first_bracket != -1 and (first_brace == -1 or first_bracket < first_brace):
        # Array format — find matching ]
        end_bracket = clean.rfind("]")
        if end_bracket > first_bracket:
            candidate = clean[first_bracket : end_bracket + 1]
            result = _try_parse(candidate)
            if result is not None:
                return _normalize(result)

    if first_brace != -1:
        end_brace = clean.rfind("}")
        if end_brace > first_brace:
            candidate = clean[first_brace : end_brace + 1]
            result = _try_parse(candidate)
            if result is not None:
                return _normalize(result)

        # Try balanced brace extraction
        depth = 0
        for i, ch in enumerate(clean[first_brace:], first_brace):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    balanced = clean[first_brace : i + 1]
                    result = _try_parse(balanced)
                    if result is not None:
                        return _normalize(result)
                    break

    logger.error("Failed to parse A2UI JSON. Snippet: %s", clean[:300])
    return None


def extract_a2ui_json(content: str) -> tuple[str, list[str]]:
    """Extract human text and A2UI JSON strings from LLM output."""
    if not content:
        return "", []

    text_part = content
    json_blocks = []

    if "<a2ui-json>" in content and "</a2ui-json>" in content:
        parts = []
        curr = content
        while "<a2ui-json>" in curr and "</a2ui-json>" in curr:
            start = curr.find("<a2ui-json>")
            end = curr.find("</a2ui-json>")
            parts.append(curr[:start])
            json_blocks.append(curr[start + len("<a2ui-json>") : end].strip())
            curr = curr[end + len("</a2ui-json>") :]
        parts.append(curr)
        text_part = "".join(parts).strip()
    elif "---a2ui_JSON---" in content:
        splits = content.split("---a2ui_JSON---", 1)
        text_part = splits[0].strip()
        json_blocks.append(splits[1].strip())

    return text_part, json_blocks


def format_a2ui_parts(final_response_content: str) -> list[types.Part]:
    """Format final text and extracted A2UI JSON into A2A Part objects.

    Produces TextPart and DataParts with mimeType 'application/json+a2ui'.
    """
    clean_text, json_blocks = extract_a2ui_json(final_response_content)

    parts: list[types.Part] = []

    if clean_text:
        parts.append(types.Part(root=types.TextPart(text=clean_text)))

    for json_str in json_blocks:
        data = extract_json_payload(json_str)
        if data:
            if isinstance(data, dict) and "a2ui_messages" in data:
                payload_items = data["a2ui_messages"]
            else:
                payload_items = (
                    data["components"]
                    if isinstance(data, dict)
                    and isinstance(data.get("components"), list)
                    else [data]
                )

            wire_keys = {
                "beginRendering",
                "surfaceUpdate",
                "dataModelUpdate",
                "deleteSurface",
                "createSurface",
                "updateComponents",
                "updateDataModel",
            }
            if any(
                isinstance(item, dict) and wire_keys.intersection(item)
                for item in payload_items
            ):
                messages = normalize_a2ui_messages(payload_items)
            else:
                messages = build_v09_surface("main", payload_items)

            for msg in messages:
                parts.append(
                    types.Part(
                        root=types.DataPart(
                            data=msg,
                            metadata={"mimeType": "application/json+a2ui"},
                        )
                    )
                )

    if not parts:
        parts.append(types.Part(root=types.TextPart(text=final_response_content)))

    return parts


process_a2ui_response = format_a2ui_parts
