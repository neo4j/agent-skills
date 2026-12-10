# /// script
# requires-python = ">=3.9"
# dependencies = ["jsonschema", "pyyaml"]
# ///
"""Validate a Neo4j ontology document against the published JSON Schema and format rules.

Usage: validate.py <document> [--schema <path-or-url>]

Document may be .json, .yaml, or .yml (sniffed by extension).

Schema resolution order:
  1. --schema given: a local path if it exists on disk, else an http(s) URL
     to fetch. No fallback — an explicit schema must load or the run fails.
  2. The document's own `schema` field, when it is an http(s) URL.
  3. The published `current` alias.
  4. Fallback: the raw schema from the neo4j/ontology-graph-spec repo, when the
     published host is unreachable.

Exit codes:
  0 - document is valid (passes JSON Schema and format rules)
  1 - document failed schema or format-rule validation (all violations printed)
  2 - document or schema could not be parsed / fetched
"""

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

SCHEMA_BASE_URL = "https://neo4j.com/docs/ontology-graph-spec/"
SCHEMA_VERSIONED_URL_TEMPLATE = SCHEMA_BASE_URL + "{version}/schema.json"  # immutable, e.g. .../2.0.0/schema.json
SCHEMA_CURRENT_URL = SCHEMA_BASE_URL + "current/schema.json"  # moving alias → newest stable
SCHEMA_REPO_FALLBACK_URL = (
    "https://raw.githubusercontent.com/neo4j/ontology-graph-spec/main/ontology-graph-spec.schema.json"
)

FETCH_TIMEOUT_SECONDS = 30

JSON_SUFFIXES = {".json"}
YAML_SUFFIXES = {".yaml", ".yml"}

MAX_LEN_MODEL_NAME = 256
MAX_LEN_MODEL_DESC = 65_536
MAX_LEN_ELEMENT_DESC = 1_024
MAX_LEN_PROPERTY_KEY = 256
MAX_LEN_TOOL_NAME = 256
MAX_LEN_TOOL_DESC = 1_024
MAX_LEN_CONSTRAINT_OR_INDEX_NAME = 800


def is_http_url(value) -> bool:
    return isinstance(value, str) and value.lower().startswith(("http://", "https://"))


def is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def load_document(path: Path):
    """Parse the document by extension. Raises ValueError on unknown extension."""
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix in JSON_SUFFIXES:
        return json.loads(text)
    if suffix in YAML_SUFFIXES:
        return yaml.safe_load(text)
    raise ValueError(
        f"unsupported file extension '{suffix}': expected one of "
        f"{sorted(JSON_SUFFIXES | YAML_SUFFIXES)}"
    )


def fetch_json(url: str):
    """Fetch a URL and parse it as JSON. Raises ValueError with the reason on failure."""
    request = urllib.request.Request(url, headers={"User-Agent": "neo4j-ontology-validate"})
    try:
        with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT_SECONDS) as response:
            body = response.read()
    except (urllib.error.URLError, OSError) as exc:
        raise ValueError(f"fetch failed: {exc}") from exc
    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise ValueError(f"response is not valid JSON: {exc}") from exc


def resolve_schema(schema_arg, document):
    """Return (schema, source_label). Prints the error and exits 2 on total failure."""
    if schema_arg is not None:
        path = Path(schema_arg)
        if path.is_file():
            try:
                return json.loads(path.read_text(encoding="utf-8")), str(path)
            except (OSError, json.JSONDecodeError) as exc:
                print(f"error: cannot read schema {path}: {exc}", file=sys.stderr)
                sys.exit(2)
        if is_http_url(schema_arg):
            try:
                return fetch_json(schema_arg), schema_arg
            except ValueError as exc:
                print(f"error: cannot fetch schema {schema_arg}: {exc}", file=sys.stderr)
                sys.exit(2)
        print(
            f"error: --schema {schema_arg!r} is neither an existing file nor an http(s) URL",
            file=sys.stderr,
        )
        sys.exit(2)

    candidates = []
    doc_schema = document.get("schema") if isinstance(document, dict) else None
    if isinstance(doc_schema, str) and is_http_url(doc_schema.strip()):
        candidates.append(doc_schema.strip())
    candidates.append(SCHEMA_CURRENT_URL)
    candidates.append(SCHEMA_REPO_FALLBACK_URL)

    tried = []
    for url in candidates:
        try:
            schema = fetch_json(url)
        except ValueError as exc:
            tried.append(f"  - {url}: {exc}")
            continue
        source = url if not tried else f"{url} (fallback: {candidates[0]} unavailable)"
        return schema, source

    print("error: could not fetch a schema from any source tried:", file=sys.stderr)
    print("\n".join(tried), file=sys.stderr)
    sys.exit(2)


def format_path(error) -> str:
    """Render the instance path, e.g. nodes.author.properties.id; '$' for the root."""
    parts = [str(p) for p in error.absolute_path]
    return ".".join(parts) if parts else "$"


def _check_max_len(violations: list, path: str, value, limit: int, label: str) -> None:
    if isinstance(value, str) and len(value) > limit:
        violations.append(
            (path, f"{label} length {len(value)} exceeds max {limit} Unicode code points")
        )


def _check_no_duplicates(violations: list, path: str, items) -> None:
    if not isinstance(items, list):
        return
    seen = set()
    reported = set()
    for item in items:
        if isinstance(item, (str, int, float, bool)):
            if item in seen and item not in reported:
                violations.append((path, f"duplicate entry {item!r}"))
                reported.add(item)
            seen.add(item)


def _check_no_nulls(violations: list, path: str, value) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            child_path = f"{path}.{k}"
            if v is None:
                violations.append((child_path, "custom data must not contain null"))
            else:
                _check_no_nulls(violations, child_path, v)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            child_path = f"{path}.{i}"
            if v is None:
                violations.append((child_path, "custom data must not contain null"))
            else:
                _check_no_nulls(violations, child_path, v)


def _check_tools(violations: list, path: str, tools) -> None:
    if not isinstance(tools, dict):
        return
    for tid, tool in tools.items():
        if not isinstance(tool, dict):
            continue
        tpath = f"{path}.{tid}"
        _check_max_len(violations, f"{tpath}.name", tool.get("name"), MAX_LEN_TOOL_NAME, "tool name")
        _check_max_len(
            violations,
            f"{tpath}.description",
            tool.get("description"),
            MAX_LEN_TOOL_DESC,
            "tool description",
        )


def _check_properties(violations: list, base_path: str, props) -> None:
    if not isinstance(props, dict):
        return
    for pname, prop in props.items():
        ppath = f"{base_path}.{pname}"
        if not isinstance(pname, str) or not pname.strip():
            violations.append((ppath, "property key must not be blank"))
        else:
            _check_max_len(violations, ppath, pname, MAX_LEN_PROPERTY_KEY, "property key")
        if not isinstance(prop, dict):
            continue
        _check_max_len(
            violations,
            f"{ppath}.description",
            prop.get("description"),
            MAX_LEN_ELEMENT_DESC,
            "property description",
        )
        _check_no_duplicates(violations, f"{ppath}.aliases", prop.get("aliases"))
        if prop.get("pattern") is not None and prop.get("one_of") is not None:
            violations.append((ppath, "property cannot set both 'pattern' and 'one_of'"))
        pext = prop.get("extensions")
        if isinstance(pext, dict) and "custom" in pext:
            _check_no_nulls(violations, f"{ppath}.extensions.custom", pext["custom"])


def _check_constraints(violations: list, base_path: str, constraints, valid_props: set) -> None:
    if not isinstance(constraints, dict):
        return
    for cid, con in constraints.items():
        if not isinstance(con, dict):
            continue
        cpath = f"{base_path}.{cid}"
        _check_max_len(
            violations,
            f"{cpath}.name",
            con.get("name"),
            MAX_LEN_CONSTRAINT_OR_INDEX_NAME,
            "constraint name",
        )
        cprops = con.get("properties")
        if isinstance(cprops, list):
            _check_no_duplicates(violations, f"{cpath}.properties", cprops)
            for p in cprops:
                if isinstance(p, str) and p not in valid_props:
                    violations.append(
                        (f"{cpath}.properties", f"references unknown property {p!r}")
                    )
            ctype = con.get("type")
            if ctype in ("EXISTS", "PROPERTY_TYPE") and len(cprops) != 1:
                violations.append(
                    (f"{cpath}.properties", f"{ctype} constraint must cover exactly one property")
                )
        cext = con.get("extensions")
        if isinstance(cext, dict) and "custom" in cext:
            _check_no_nulls(violations, f"{cpath}.extensions.custom", cext["custom"])


def _check_indexes(
    violations: list, base_path: str, indexes, valid_props: set, check_labels: bool
) -> None:
    if not isinstance(indexes, dict):
        return
    for iid, idx in indexes.items():
        if not isinstance(idx, dict):
            continue
        ipath = f"{base_path}.{iid}"
        _check_max_len(
            violations,
            f"{ipath}.name",
            idx.get("name"),
            MAX_LEN_CONSTRAINT_OR_INDEX_NAME,
            "index name",
        )
        if check_labels:
            _check_no_duplicates(violations, f"{ipath}.labels", idx.get("labels"))
        iprops = idx.get("properties")
        if isinstance(iprops, list):
            _check_no_duplicates(violations, f"{ipath}.properties", iprops)
            for p in iprops:
                if isinstance(p, str) and p not in valid_props:
                    violations.append(
                        (f"{ipath}.properties", f"references unknown property {p!r}")
                    )
        opts = idx.get("options")
        if isinstance(opts, dict) and opts.get("type") != idx.get("type"):
            violations.append(
                (
                    f"{ipath}.options.type",
                    f"index options type {opts.get('type')!r} must match index type {idx.get('type')!r}",
                )
            )
        if "custom" in idx:
            _check_no_nulls(violations, f"{ipath}.custom", idx["custom"])


def validate_rules(document) -> list[tuple[str, str]]:
    """Check spec rules beyond JSON Schema (https://neo4j.com/docs/ontology-graph-spec/format/rules/)."""
    if not isinstance(document, dict):
        return []

    violations: list[tuple[str, str]] = []

    schema_val = document.get("schema")
    if isinstance(schema_val, str) and schema_val != schema_val.strip():
        violations.append(("schema", "schema URL must not have surrounding whitespace"))

    _check_max_len(violations, "name", document.get("name"), MAX_LEN_MODEL_NAME, "model name")
    _check_max_len(
        violations, "description", document.get("description"), MAX_LEN_MODEL_DESC, "model description"
    )

    nodes = document.get("nodes") if isinstance(document.get("nodes"), dict) else {}
    relationships = (
        document.get("relationships") if isinstance(document.get("relationships"), dict) else {}
    )
    node_prop_names: dict[str, set[str]] = {}
    rel_prop_names: dict[str, set[str]] = {}

    # --- Nodes ---
    for nid, node in nodes.items():
        if not isinstance(node, dict):
            continue
        npath = f"nodes.{nid}"
        _check_max_len(
            violations, f"{npath}.description", node.get("description"), MAX_LEN_ELEMENT_DESC, "node description"
        )
        _check_no_duplicates(violations, f"{npath}.aliases", node.get("aliases"))
        labels = node.get("labels")
        if isinstance(labels, dict):
            _check_no_duplicates(violations, f"{npath}.labels.implied", labels.get("implied"))
            _check_no_duplicates(violations, f"{npath}.labels.optional", labels.get("optional"))
            lext = labels.get("extensions")
            if isinstance(lext, dict) and "custom" in lext:
                _check_no_nulls(violations, f"{npath}.labels.extensions.custom", lext["custom"])

        props = node.get("properties") if isinstance(node.get("properties"), dict) else {}
        node_prop_names[nid] = set(props.keys())
        _check_properties(violations, f"{npath}.properties", props)
        _check_constraints(violations, f"{npath}.constraints", node.get("constraints"), node_prop_names[nid])

        next_ext = node.get("extensions")
        if isinstance(next_ext, dict):
            _check_indexes(
                violations,
                f"{npath}.extensions.indexes",
                next_ext.get("indexes"),
                node_prop_names[nid],
                check_labels=True,
            )
            display = next_ext.get("display")
            if isinstance(display, dict) and "custom" in display:
                _check_no_nulls(violations, f"{npath}.extensions.display.custom", display["custom"])
            _check_tools(violations, f"{npath}.extensions.tools", next_ext.get("tools"))
            if "custom" in next_ext:
                _check_no_nulls(violations, f"{npath}.extensions.custom", next_ext["custom"])

    # --- Relationships ---
    for rid, rel in relationships.items():
        if not isinstance(rel, dict):
            continue
        rpath = f"relationships.{rid}"
        _check_max_len(
            violations,
            f"{rpath}.description",
            rel.get("description"),
            MAX_LEN_ELEMENT_DESC,
            "relationship description",
        )
        _check_no_duplicates(violations, f"{rpath}.aliases", rel.get("aliases"))

        for end in ("from", "to"):
            target = rel.get(end)
            if not isinstance(target, dict):
                continue
            epath = f"{rpath}.{end}"
            tnode = target.get("node")
            if isinstance(tnode, str) and tnode not in nodes:
                violations.append((f"{epath}.node", f"references unknown node {tnode!r}"))
            count = target.get("count")
            min_c = target.get("min_count")
            max_c = target.get("max_count")
            if count is not None and (min_c is not None or max_c is not None):
                violations.append(
                    (epath, "cannot set 'count' together with 'min_count' or 'max_count'")
                )
            for cname, cval in (("count", count), ("min_count", min_c), ("max_count", max_c)):
                if is_int(cval) and cval < 0:
                    violations.append((f"{epath}.{cname}", f"{cname} must not be negative"))
            if is_int(min_c) and is_int(max_c) and min_c > max_c:
                violations.append((epath, f"min_count ({min_c}) must not exceed max_count ({max_c})"))

        props = rel.get("properties") if isinstance(rel.get("properties"), dict) else {}
        rel_prop_names[rid] = set(props.keys())
        _check_properties(violations, f"{rpath}.properties", props)
        _check_constraints(violations, f"{rpath}.constraints", rel.get("constraints"), rel_prop_names[rid])

        rext = rel.get("extensions")
        if isinstance(rext, dict):
            _check_indexes(
                violations,
                f"{rpath}.extensions.indexes",
                rext.get("indexes"),
                rel_prop_names[rid],
                check_labels=False,
            )
            _check_tools(violations, f"{rpath}.extensions.tools", rext.get("tools"))
            if "custom" in rext:
                _check_no_nulls(violations, f"{rpath}.extensions.custom", rext["custom"])

    # --- Root extensions ---
    ext = document.get("extensions")
    if not isinstance(ext, dict):
        return violations

    if "custom" in ext:
        _check_no_nulls(violations, "extensions.custom", ext["custom"])
    _check_tools(violations, "extensions.tools", ext.get("tools"))

    tables = (
        ext.get("data_source_tables") if isinstance(ext.get("data_source_tables"), dict) else {}
    )
    for tid, table in tables.items():
        if not isinstance(table, dict):
            continue
        tpath = f"extensions.data_source_tables.{tid}"
        if "custom" in table:
            _check_no_nulls(violations, f"{tpath}.custom", table["custom"])
        cols = table.get("columns")
        if isinstance(cols, list):
            for i, col in enumerate(cols):
                if not isinstance(col, dict):
                    continue
                _check_no_duplicates(violations, f"{tpath}.columns.{i}.supported", col.get("supported"))
                if "custom" in col:
                    _check_no_nulls(violations, f"{tpath}.columns.{i}.custom", col["custom"])
        fks = table.get("foreign_keys")
        if isinstance(fks, dict):
            for fkid, fk in fks.items():
                if not isinstance(fk, dict):
                    continue
                if "custom" in fk:
                    _check_no_nulls(violations, f"{tpath}.foreign_keys.{fkid}.custom", fk["custom"])
                ref = fk.get("references")
                if isinstance(ref, dict) and "custom" in ref:
                    _check_no_nulls(
                        violations, f"{tpath}.foreign_keys.{fkid}.references.custom", ref["custom"]
                    )

    mappings_sets = (
        ext.get("data_source_mappings") if isinstance(ext.get("data_source_mappings"), dict) else {}
    )
    first_node_id_keys: dict[str, tuple[frozenset, frozenset]] = {}
    first_rel_id_keys: dict[str, tuple[frozenset, frozenset]] = {}
    uses_prop_ident = False
    uses_col_ident = False

    for set_id, mlist in mappings_sets.items():
        if not isinstance(mlist, list):
            continue
        for i, m in enumerate(mlist):
            if not isinstance(m, dict):
                continue
            mpath = f"extensions.data_source_mappings.{set_id}.{i}"
            if "custom" in m:
                _check_no_nulls(violations, f"{mpath}.custom", m["custom"])

            mtype = m.get("type")
            table_id = m.get("table")
            if isinstance(table_id, str) and table_id not in tables:
                violations.append((f"{mpath}.table", f"references unknown table {table_id!r}"))

            id_props = m.get("identifying_properties")
            id_cols = m.get("identifying_columns")
            _check_no_duplicates(violations, f"{mpath}.identifying_properties", id_props)
            _check_no_duplicates(violations, f"{mpath}.identifying_columns", id_cols)
            if isinstance(id_props, list) and id_props:
                uses_prop_ident = True
            if isinstance(id_cols, list) and id_cols:
                uses_col_ident = True

            if mtype == "NODE":
                nid = m.get("node")
                if isinstance(nid, str):
                    if nid not in nodes:
                        violations.append((f"{mpath}.node", f"references unknown node {nid!r}"))
                    else:
                        valid_props = node_prop_names.get(nid, set())
                        mprops = m.get("properties")
                        if isinstance(mprops, dict):
                            for p in mprops:
                                if p not in valid_props:
                                    violations.append(
                                        (f"{mpath}.properties.{p}", f"references unknown property {p!r} on node {nid!r}")
                                    )
                        if isinstance(id_props, list):
                            for p in id_props:
                                if isinstance(p, str) and p not in valid_props:
                                    violations.append(
                                        (f"{mpath}.identifying_properties", f"references unknown property {p!r} on node {nid!r}")
                                    )
                    sig = (
                        frozenset(id_props) if isinstance(id_props, list) else frozenset(),
                        frozenset(id_cols) if isinstance(id_cols, list) else frozenset(),
                    )
                    if nid in first_node_id_keys and first_node_id_keys[nid] != sig:
                        violations.append(
                            (mpath, f"mapping for node {nid!r} must match identifying_properties/identifying_columns of its first mapping")
                        )
                    else:
                        first_node_id_keys[nid] = sig

            elif mtype == "RELATIONSHIP":
                rid = m.get("relationship")
                rel_obj = relationships.get(rid) if isinstance(rid, str) else None
                if isinstance(rid, str):
                    if rid not in relationships:
                        violations.append(
                            (f"{mpath}.relationship", f"references unknown relationship {rid!r}")
                        )
                    else:
                        valid_props = rel_prop_names.get(rid, set())
                        mprops = m.get("properties")
                        if isinstance(mprops, dict):
                            for p in mprops:
                                if p not in valid_props:
                                    violations.append(
                                        (f"{mpath}.properties.{p}", f"references unknown property {p!r} on relationship {rid!r}")
                                    )
                        if isinstance(id_props, list):
                            for p in id_props:
                                if isinstance(p, str) and p not in valid_props:
                                    violations.append(
                                        (f"{mpath}.identifying_properties", f"references unknown property {p!r} on relationship {rid!r}")
                                    )
                    sig = (
                        frozenset(id_props) if isinstance(id_props, list) else frozenset(),
                        frozenset(id_cols) if isinstance(id_cols, list) else frozenset(),
                    )
                    if rid in first_rel_id_keys and first_rel_id_keys[rid] != sig:
                        violations.append(
                            (mpath, f"mapping for relationship {rid!r} must match identifying_properties/identifying_columns of its first mapping")
                        )
                    else:
                        first_rel_id_keys[rid] = sig

                for field_name, end_key in (
                    ("from_node_identifier", "from"),
                    ("to_node_identifier", "to"),
                ):
                    idents = m.get(field_name)
                    if not isinstance(idents, list):
                        continue
                    end_node_id = None
                    if isinstance(rel_obj, dict):
                        end_target = rel_obj.get(end_key)
                        if isinstance(end_target, dict) and isinstance(end_target.get("node"), str):
                            end_node_id = end_target["node"]
                    for j, ident in enumerate(idents):
                        if not isinstance(ident, dict):
                            continue
                        ipath = f"{mpath}.{field_name}.{j}"
                        np = ident.get("node_property")
                        nc = ident.get("node_column")
                        has_prop = np is not None
                        has_col = nc is not None
                        if has_prop == has_col:
                            violations.append(
                                (ipath, "identifier mapping must set exactly one of 'node_property' and 'node_column'")
                            )
                        if has_prop:
                            uses_prop_ident = True
                            if (
                                end_node_id is not None
                                and end_node_id in node_prop_names
                                and np not in node_prop_names[end_node_id]
                            ):
                                violations.append(
                                    (
                                        f"{ipath}.node_property",
                                        f"references unknown property {np!r} on {end_key} node {end_node_id!r}",
                                    )
                                )
                        if has_col:
                            uses_col_ident = True

    if uses_prop_ident and uses_col_ident:
        violations.append(
            (
                "extensions.data_source_mappings",
                "model must not mix property identification (identifying_properties/node_property) with column identification (identifying_columns/node_column)",
            )
        )

    return violations


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate a Neo4j ontology document against the published JSON Schema and format rules."
    )
    parser.add_argument("document", help="Path to a .json, .yaml, or .yml ontology document")
    parser.add_argument(
        "--schema",
        default=None,
        help="Local path or http(s) URL of the JSON Schema (default: resolve from the "
        "document's `schema` field, then the published `current` alias)",
    )
    args = parser.parse_args()

    doc_path = Path(args.document)

    try:
        document = load_document(doc_path)
    except FileNotFoundError:
        print(f"error: file not found: {doc_path}", file=sys.stderr)
        return 2
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        print(f"error: cannot parse {doc_path}: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    schema, schema_source = resolve_schema(args.schema, document)
    print(f"schema source: {schema_source}", file=sys.stderr)

    # No format checker is passed: 'format' keywords stay annotations, per spec.
    validator = Draft202012Validator(schema)
    schema_errors = sorted(
        validator.iter_errors(document),
        key=lambda e: (list(e.absolute_path), e.validator or ""),
    )
    rule_errors = validate_rules(document)

    total = len(schema_errors) + len(rule_errors)
    if total:
        print(f"{doc_path}: INVALID — {total} violation(s)", file=sys.stderr)
        for error in schema_errors:
            print(
                f"  - at {format_path(error)}: [{error.validator}] {error.message}",
                file=sys.stderr,
            )
        for path, message in rule_errors:
            print(
                f"  - at {path}: [rule] {message}",
                file=sys.stderr,
            )
        return 1

    nodes = document.get("nodes") or {}
    relationships = document.get("relationships") or {}
    print(
        f"{doc_path}: valid — {len(nodes)} node(s), {len(relationships)} relationship(s)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
