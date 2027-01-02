#!/usr/bin/env python3
"""
Build-time botocore catalog generator for blood-floci's pkg/universal (floci_universal).

Reads pkg/core/catalog.blood (the canonical single source of truth for all 153 AWS
services), extracts operation routing, verbs, resource nouns, input key bindings,
compact output shape descriptors, and NotFound errors from botocore, compresses with
gzip level 9 + base64, and writes pkg/universal/catalog_data.blood.

Run with --check to verify 1:1 parity between pkg/core/catalog.blood and
pkg/universal/catalog_data.blood without requiring botocore.
"""

import base64
import gzip
import json
import os
import re
from collections import Counter

import sys
try:
    import botocore.session
except ImportError:
    botocore = None

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE_CATALOG_PATH = os.path.join(REPO_ROOT, "pkg", "core", "catalog.blood")
OUT_BLOOD_PATH = os.path.join(REPO_ROOT, "pkg", "universal", "catalog_data.blood")
OUT_JSON_DEBUG = os.environ.get("FLOCI_CATALOG_DEBUG_JSON", "/tmp/floci-gen/universal_catalog.json")

BC_OVERRIDES = {
    "servicequotas": "service-quotas",
    "aps": "amp",
    "monitoring": "cloudwatch",
    "cloudwatch": "cloudwatch",
    "es": "opensearch",
    "elasticloadbalancing": "elbv2",
    "tagging": "resourcegroupstaggingapi",
    "sso": "sso-admin",
    "access-analyzer": "accessanalyzer",
    "iotdata": "iot-data",
    "marketplace": "marketplace-catalog",
    "paymentcryptography": "payment-cryptography",
    "elasticmapreduce": "emr",
    "states": "stepfunctions",
    "email": "ses",
    "sesv2": "sesv2",
    "dynamodbstreams": "dynamodbstreams",
}

EXTRA_MERGE_MODELS = {
    "es": ["es"],
    "marketplace": ["meteringmarketplace", "marketplace-entitlement"],
}

XMLNS_OVERRIDES = {
    "ec2": "http://ec2.amazonaws.com/doc/2016-11-15/",
    "route53": "https://route53.amazonaws.com/doc/2013-04-01/",
    "cloudfront": "http://cloudfront.amazonaws.com/doc/2020-05-31/",
    "s3": "http://s3.amazonaws.com/doc/2006-03-01/",
}

ARN_PREFIX_OVERRIDES = {
    "monitoring": "cloudwatch",
    "cloudwatch": "cloudwatch",
    "email": "ses",
    "sesv2": "ses",
    "es": "es",
    "elasticloadbalancing": "elasticloadbalancing",
    "elb": "elasticloadbalancing",
    "eventsv2": "events",
    "states": "states",
    "elasticmapreduce": "elasticmapreduce",
    "access-analyzer": "access-analyzer",
    "servicequotas": "servicequotas",
    "aps": "aps",
    "tagging": "tagging",
    "sso": "sso",
    "iotdata": "iot",
    "marketplace": "aws-marketplace",
    "paymentcryptography": "payment-cryptography",
    "payment-cryptography-data": "payment-cryptography",
    "dynamodbstreams": "dynamodb",
}

VERB_PREFIXES = [
    ("CreateOrUpdate", "T"),
    ("ListTagsFor", "LT"),
    ("ListTagsOf", "LT"),
    ("ListResourceTags", "LT"),
    ("AddTagsTo", "T"),
    ("RemoveTagsFrom", "UT"),
    ("ChangeTagsFor", "T"),
    ("BatchCreate", "C"),
    ("BatchDelete", "D"),
    ("BatchUpdate", "U"),
    ("BatchPut", "P"),
    ("BatchGet", "L"),
    ("BatchExecute", "S"),
    ("BatchWrite", "P"),
    ("BatchRead", "L"),
    ("BatchStart", "S"),
    ("BatchStop", "ST"),
    ("Disassociate", "D"),
    ("Deregister", "D"),
    ("Deactivate", "D"),
    ("Decommission", "D"),
    ("Unsubscribe", "D"),
    ("Unregister", "D"),
    ("Disconnect", "D"),
    ("Associate", "P"),
    ("Authorize", "P"),
    ("Configure", "P"),
    ("Provision", "C"),
    ("Allocate", "C"),
    ("Register", "C"),
    ("Subscribe", "C"),
    ("Describe", "G"),
    ("Retrieve", "G"),
    ("Validate", "G"),
    ("Download", "G"),
    ("Discover", "L"),
    ("Evaluate", "S"),
    ("Schedule", "S"),
    ("Initiate", "S"),
    ("Generate", "C"),
    ("Complete", "U"),
    ("Terminate", "ST"),
    ("Suspend", "ST"),
    ("Shutdown", "ST"),
    ("Activate", "P"),
    ("Approve", "P"),
    ("Confirm", "P"),
    ("Connect", "P"),
    ("Publish", "C"),
    ("Request", "C"),
    ("Release", "D"),
    ("Destroy", "D"),
    ("Discard", "D"),
    ("Disable", "D"),
    ("Restore", "U"),
    ("Restart", "U"),
    ("Refresh", "U"),
    ("Replace", "U"),
    ("Promote", "U"),
    ("Upgrade", "U"),
    ("Migrate", "U"),
    ("Perform", "S"),
    ("Process", "S"),
    ("Execute", "S"),
    ("Trigger", "S"),
    ("Analyze", "S"),
    ("Predict", "S"),
    ("Create", "C"),
    ("Import", "C"),
    ("Define", "C"),
    ("Enable", "P"),
    ("Attach", "P"),
    ("Upsert", "P"),
    ("Assign", "P"),
    ("Accept", "P"),
    ("Update", "U"),
    ("Modify", "U"),
    ("Change", "U"),
    ("Rename", "U"),
    ("Rotate", "U"),
    ("Resize", "U"),
    ("Reboot", "U"),
    ("Resume", "U"),
    ("Delete", "D"),
    ("Remove", "D"),
    ("Cancel", "D"),
    ("Detach", "D"),
    ("Revoke", "D"),
    ("Retire", "D"),
    ("Reject", "D"),
    ("Unlink", "D"),
    ("Search", "L"),
    ("Lookup", "L"),
    ("Filter", "L"),
    ("Browse", "L"),
    ("Invoke", "S"),
    ("Submit", "S"),
    ("Launch", "S"),
    ("Detect", "S"),
    ("Verify", "G"),
    ("Export", "G"),
    ("Check", "G"),
    ("Fetch", "G"),
    ("Untag", "UT"),
    ("Start", "S"),
    ("Pause", "ST"),
    ("Build", "C"),
    ("Issue", "C"),
    ("Grant", "P"),
    ("Write", "P"),
    ("Apply", "P"),
    ("Patch", "U"),
    ("Renew", "U"),
    ("Reset", "U"),
    ("Scale", "U"),
    ("Merge", "U"),
    ("Purge", "D"),
    ("Clear", "D"),
    ("Close", "D"),
    ("Abort", "D"),
    ("Query", "L"),
    ("Begin", "S"),
    ("List", "L"),
    ("Scan", "L"),
    ("Find", "L"),
    ("Read", "G"),
    ("Head", "G"),
    ("Show", "G"),
    ("View", "G"),
    ("Test", "G"),
    ("Edit", "U"),
    ("Sync", "U"),
    ("Drop", "D"),
    ("Save", "P"),
    ("Link", "P"),
    ("Bind", "P"),
    ("Join", "P"),
    ("Send", "S"),
    ("Stop", "ST"),
    ("Halt", "ST"),
    ("Kill", "ST"),
    ("Tag", "T"),
    ("Add", "C"),
    ("Put", "P"),
    ("Set", "P"),
    ("Get", "G"),
    ("Run", "S"),
    ("End", "ST"),
]

KEEP_TRAILING_S = (
    "ss", "us", "is", "as", "os",
    "dns", "kms", "rds", "ecs", "eks", "sqs", "sns", "ses", "sts",
    "efs", "fsx", "aws", "tls", "ssl", "cors", "sms", "mms", "fips",
    "alias", "status", "bus", "radius", "nexus", "focus", "campus",
    "series", "species", "analysis", "basis", "thesis", "diagnosis",
    "postgres", "redis", "prometheus", "kinesis", "ops",
)

IRREGULAR_PLURALS = {
    "indices": "index",
    "statuses": "status",
    "aliases": "alias",
    "eventbuses": "eventbus",
    "buses": "bus",
    "caches": "cache",
    "meshes": "mesh",
    "batches": "batch",
    "branches": "branch",
    "matches": "match",
    "patches": "patch",
    "watches": "watch",
    "switches": "switch",
    "searches": "search",
    "addresses": "address",
    "accesses": "access",
    "processes": "process",
    "classes": "class",
    "passes": "pass",
    "prefixes": "prefix",
    "suffixes": "suffix",
    "indexes": "index",
    "boxes": "box",
    "matrices": "matrix",
    "certificates": "certificate",
    "policies": "policy",
    "identities": "identity",
    "repositories": "repository",
    "directories": "directory",
    "registries": "registry",
    "entries": "entry",
    "queries": "query",
    "proxies": "proxy",
    "deliveries": "delivery",
    "summaries": "summary",
    "categories": "category",
    "properties": "property",
    "entities": "entity",
    "authorities": "authority",
    "activities": "activity",
    "capacities": "capacity",
    "facilities": "facility",
    "capabilities": "capability",
    "availabilities": "availability",
    "histories": "history",
    "memories": "memory",
    "libraries": "library",
    "families": "family",
    "studies": "study",
    "bodies": "body",
    "copies": "copy",
    "keys": "key",
    "arrays": "array",
    "gateways": "gateway",
    "delays": "delay",
    "days": "day",
    "plays": "play",
    "displays": "display",
    "surveys": "survey",
    "journeys": "journey",
}

SECONDARY_REF_HINTS = (
    "role", "kms", "key", "source", "target", "parent", "owner",
    "backup", "monitoring", "tde", "execution", "identitycenter",
    "iam", "certificate", "policy", "topic", "queue", "bucket",
    "layer", "subnet", "securitygroup", "ipam", "delegation",
    "parameter", "option", "replica", "activitystream", "storage",
    "volume", "recovery", "firehose", "destination", "principal",
    "caller", "client", "master", "admin", "govcloud", "account",
)


def singularize_word(w: str) -> str:
    w = w.lower()
    if len(w) <= 2:
        return w
    for pl, sg in IRREGULAR_PLURALS.items():
        if w == pl:
            return sg
        if w.endswith(pl) and len(w) > len(pl):
            return w[: -len(pl)] + sg
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("sses") or w.endswith("shes") or w.endswith("ches") or w.endswith("xes"):
        if not w.endswith("caches"):
            return w[:-2]
    if w.endswith("uses") and len(w) > 5:
        return w[:-2]
    if w.endswith("s"):
        for keep in KEEP_TRAILING_S:
            if w.endswith(keep):
                return w
        return w[:-1]
    return w


def normalize_noun(op_name: str, verb: str) -> str:
    if verb in ("T", "UT", "LT"):
        return "tag"

    rest = op_name
    for pfx, _ in VERB_PREFIXES:
        if rest.startswith(pfx) and len(rest) > len(pfx):
            rest = rest[len(pfx):]
            break

    for suffix in (
        "ForParent", "ForResource", "ForAccount", "ForOrganization",
        "ForTarget", "ForPolicy", "ForUser", "ForRole", "ForGroup",
        "ById", "ByName", "ByArn", "ByType", "ByStatus",
        "Summaries", "Summary",
    ):
        if rest.endswith(suffix) and len(rest) > len(suffix) + 1:
            rest = rest[: -len(suffix)]
            break

    if rest.startswith("All") and len(rest) > 4 and rest[3].isupper():
        rest = rest[3:]

    words = re.findall(r"[A-Z]+(?=[A-Z][a-z]|\d|$)|[A-Z]?[a-z]+|\d+", rest)
    if not words:
        return op_name.lower()
    joined = "".join(w.lower() for w in words)
    return singularize_word(joined)


def pick_status_default(shape) -> str:
    enums = shape.enum if hasattr(shape, "enum") and shape.enum else []
    if enums:
        preferred = [
            "ACTIVE", "AVAILABLE", "ENABLED", "SUCCEEDED", "RUNNING",
            "READY", "ONLINE", "HEALTHY", "CREATED", "DEPLOYED", "INSYNC",
            "OPEN", "VALID", "COMPLETE", "COMPLETED", "LIVE", "OK",
            "active", "available", "enabled", "succeeded", "running",
            "ready", "Deployed", "Active", "Available", "Enabled",
        ]
        for p in preferred:
            if p in enums:
                return p
        bad = ("DELET", "FAIL", "ERROR", "STOP", "TERMINAT", "INACTIVE", "DISABL", "CANCEL", "REJECT", "EXPIRED")
        for e in enums:
            if not any(b in e.upper() for b in bad):
                return e
        return enums[0]
    return "ACTIVE"


def is_secondary_ref(nl: str, noun: str) -> bool:
    for h in SECONDARY_REF_HINTS:
        if h in nl and h not in noun:
            return True
    return False


def classify_field(name: str, shape, noun: str):
    """Return (code, default_val, priority) for a struct field."""
    t = shape.type_name
    nl = name.lower()

    if t == "timestamp":
        ts_fmt = "iso" if shape.serialization.get("timestampFormat") == "iso8601" else None
        if any(k in nl for k in ("modif", "updat", "complet", "last")):
            return "u", ts_fmt, 16
        if any(k in nl for k in ("creat", "start", "submit", "request", "join", "publish", "init")):
            return "t", ts_fmt, 14
        return "t", ts_fmt, 28
    if t == "boolean":
        return "b", None, 36
    if t in ("integer", "long", "float", "double"):
        return "d", None, 36
    if t == "map":
        if nl == "tags" or nl.endswith("tags"):
            return "k", None, 17
        return "m", None, 44
    if t == "list":
        elem = shape.member
        if elem.type_name == "structure":
            emems = set(elem.members.keys())
            if nl in ("tags", "taglist", "tagset") or ({"Key", "Value"} <= emems) or ({"key", "value"} <= emems):
                return "K", None, 17
            return "L", None, 38
        return "l", None, 40
    if t == "structure":
        return "o", None, 46

    # String / blob scalar classification
    if nl == "arn" or nl == f"{noun}arn" or nl == "resourcearn":
        return "a", None, 3
    if nl.endswith("arn") and not is_secondary_ref(nl, noun):
        return "a", None, 8

    if nl in ("id", "identifier") or nl == f"{noun}id" or nl == f"{noun}identifier":
        return "i", None, 2
    if (nl.endswith("id") or nl.endswith("identifier")) and noun and noun in nl and not is_secondary_ref(nl, noun):
        return "i", None, 7
    if nl.endswith("id") and len(nl) >= 5 and noun and noun.endswith(nl[:-2]) and not is_secondary_ref(nl, noun):
        return "i", None, 8

    if nl == "name" or nl == f"{noun}name":
        return "n", None, 4
    if nl.endswith("name") and noun and noun in nl and not is_secondary_ref(nl, noun):
        return "n", None, 9

    if nl in ("status", "state") or nl == f"{noun}status" or nl == f"{noun}state":
        return "s", pick_status_default(shape), 10
    if (nl.endswith("status") or nl.endswith("state")) and not is_secondary_ref(nl, noun):
        if not any(x in nl for x in ("reason", "message", "time", "date", "detail", "code")):
            return "s", pick_status_default(shape), 22

    if nl in ("nexttoken", "marker", "nextmarker", "paginationtoken", "continuationtoken"):
        return "P", None, 19
    if nl in ("ownerid", "accountid") and noun != "account":
        return "O", None, 20
    if nl in ("locktoken", "etag", "versionid"):
        return "E", None, 20

    return "S", None, 42


def encode_struct_fields(struct_shape, noun: str, max_fields: int = 8) -> str:
    """
    Encode key members of a structure shape into a single compact comma-separated string:
      "Name:n,Arn:a,State:s=ENABLED,CreationTime:t"
    Only picks at most ONE primary i, ONE primary n, ONE primary a, ONE primary s
    so secondary references (e.g. TdeCredentialArn, ActivityStreamStatus) never overwrite!
    """
    if not struct_shape or struct_shape.type_name != "structure":
        return ""
    req_set = set(struct_shape.required_members)
    scored = []
    for idx, (mname, msh) in enumerate(struct_shape.members.items()):
        code, default_val, prio = classify_field(mname, msh, noun)
        if mname in req_set and prio > 24:
            prio = 24
        scored.append((prio, idx, mname, msh, code, default_val, mname in req_set))

    scored.sort(key=lambda x: (x[0], x[1]))

    seen_single = set()  # at most 1 of a, s, t, u; up to 2 of i/n only if exact
    chosen = []
    for prio, _, mname, msh, code, default_val, is_req in scored:
        if len(chosen) >= max_fields:
            break
        # Keep fields that are primary metadata (prio <= 24) or tags/paging/etag or required
        if prio > 26 and not is_req:
            continue
        eff_code = code
        if code in ("a", "s", "t", "u", "i", "n"):
            if code in seen_single:
                # Allow AccountId + Id on CreateAccountStatus, otherwise downgrade secondary to S/t
                if not (code == "i" and mname.lower() == "accountid" and noun == "account"):
                    if not is_req:
                        continue
                    eff_code = "t" if code in ("t", "u") else "S"
            else:
                seen_single.add(code)

        xml_name = msh.serialization.get("name", "")
        if xml_name == mname:
            xml_name = ""
        hdr = f"{mname};{xml_name}" if xml_name else mname
        if eff_code == "s" and default_val and default_val != "ACTIVE":
            chosen.append(f"{hdr}:s={default_val}")
        elif eff_code in ("t", "u") and default_val:
            chosen.append(f"{hdr}:{eff_code}={default_val}")
        elif eff_code == "K":
            elem = msh.member
            ename = elem.serialization.get("name", "member")
            emems = list(elem.members.keys())
            lk = "k" if ("key" in emems) else "K"
            flat = "1" if msh.serialization.get("flattened", False) else "0"
            chosen.append(f"{hdr}:K={ename}/{lk}/{flat}")
        elif eff_code in ("L", "l"):
            elem = msh.member
            ename = elem.serialization.get("name", "member")
            flat = "1" if msh.serialization.get("flattened", False) else "0"
            chosen.append(f"{hdr}:{eff_code}={ename}/{flat}")
        else:
            chosen.append(f"{hdr}:{eff_code}")
    return ",".join(chosen)


def classify_verb(op_name: str, op_model) -> str:
    ol = op_name.lower()
    if op_name in ("TagResource", "AddTagsToResource", "AddTags", "CreateTags", "CreateOrUpdateTags", "ChangeTagsForResource"):
        return "T"
    if op_name in ("UntagResource", "RemoveTagsFromResource", "RemoveTags", "DeleteTags"):
        return "UT"
    if op_name in ("ListTagsForResource", "ListTags", "ListTagsOfResource", "GetTags", "DescribeTags", "ListResourceTags", "ListTagsForStream", "ListTagsForDomain", "ListTagsForDeliveryStream"):
        return "LT"
    if ol.startswith("listtags") or ol.startswith("gettags"):
        return "LT"
    if ol.startswith("untag") or ol.startswith("removetags") or ol.startswith("deletetags"):
        return "UT"
    if ol.startswith("tag") and ("resource" in ol or ol == "tag"):
        return "T"

    base_verb = "A"
    for pfx, v in VERB_PREFIXES:
        if op_name.startswith(pfx):
            base_verb = v
            break

    if base_verb == "G" and op_model.output_shape:
        mems = op_model.output_shape.members
        list_mems = [k for k, sh in mems.items() if sh.type_name == "list"]
        struct_mems = [k for k, sh in mems.items() if sh.type_name == "structure"]
        if list_mems and not struct_mems:
            has_paging = any(
                k.lower() in ("nexttoken", "marker", "nextmarker", "paginationtoken")
                for k in mems.keys()
            )
            if has_paging or op_name.endswith("s") or op_name.startswith("BatchGet") or len(mems) <= 3:
                return "L"

    return base_verb


def extract_input_keys(op_model, verb: str, noun: str):
    """
    Returns (ik_str, ib_str):
      ik_str: comma-separated primary identifier params (max 4), e.g. "name@u" or "Name,Id,ARN"
      ib_str: comma-separated query/header bindings when wire name differs or is query/header
    """
    if not op_model.input_shape:
        return "", ""
    mems = op_model.input_shape.members
    req_set = set(op_model.input_shape.required_members)

    keys_scored = []
    bindings = []

    for idx, (mname, msh) in enumerate(mems.items()):
        loc = msh.serialization.get("location", "body")
        lname = msh.serialization.get("name", mname)
        nl = mname.lower()

        if loc == "querystring":
            if lname != mname or msh.type_name == "list" or nl in ("maxresults", "nexttoken", "marker", "maxitems", "tagkeys"):
                bindings.append(f"{mname}@q:{lname}" if lname != mname else f"{mname}@q")
        elif loc == "header":
            bindings.append(f"{mname}@h:{lname}" if lname != mname else f"{mname}@h")

        is_str = msh.type_name == "string"
        is_id_list = msh.type_name == "list" and msh.member.type_name == "string" and (
            nl.endswith("ids") or nl.endswith("names") or nl.endswith("arns") or nl == "resources"
        )
        if not (is_str or is_id_list):
            continue
        if nl in ("nexttoken", "marker", "nextmarker", "clienttoken", "clientrequesttoken",
                  "idempotencytoken", "paginationtoken", "continuationtoken", "description",
                  "scope", "sortby", "sortorder", "filter", "prefix", "nameprefix",
                  "callerreference", "email", "comment", "region"):
            continue

        score = 100
        if verb in ("T", "UT", "LT"):
            if loc == "uri":
                score = 4
            elif nl in ("resourcearn", "resourcename", "resourceid", "resources", "arn"):
                score = 6
            elif nl.endswith("arn") or nl.endswith("id") or nl.endswith("name") or nl == "resourceids":
                score = 14
        elif verb == "C":
            # For Create, ONLY accept URI params or direct resource name/id (not foreign refs!)
            if loc == "uri":
                score = 5
            elif nl in ("name", "id", "identifier") or nl in (f"{noun}name", f"{noun}id", f"{noun}identifier", noun):
                score = 8
            elif (nl.endswith("name") or nl.endswith("identifier") or nl.endswith("id")) and not is_secondary_ref(nl, noun):
                if mname in req_set:
                    score = 18
        else:
            if loc == "uri":
                score = 5
            elif nl in ("resourcearn", "resourcename", "resourceid"):
                score = 8
            elif noun and nl in (f"{noun}id", f"{noun}identifier", f"{noun}name", f"{noun}arn", noun):
                score = 10
            elif nl in ("name", "id", "arn", "identifier"):
                score = 14
            elif is_id_list and (noun and (noun in nl or nl in ("names", "ids", "arns", "resources"))):
                score = 16
            elif (nl.endswith("identifier") or nl.endswith("arn") or nl.endswith("id") or nl.endswith("name")) and not is_secondary_ref(nl, noun):
                score = 22 if mname in req_set else 32
            elif mname in req_set and (nl.endswith("id") or nl.endswith("name") or nl.endswith("arn")):
                score = 35

        if score < 45:
            if loc == "uri":
                tag = f"{mname}@u:{lname}" if lname != mname else f"{mname}@u"
            elif loc == "querystring":
                tag = f"{mname}@q:{lname}" if lname != mname else f"{mname}@q"
            elif loc == "header":
                tag = f"{mname}@h:{lname}" if lname != mname else f"{mname}@h"
            elif lname != mname:
                tag = f"{mname}@w:{lname}"
            else:
                tag = mname
            keys_scored.append((score, idx, tag))

    keys_scored.sort(key=lambda x: (x[0], x[1]))
    ik = ",".join(x[2] for x in keys_scored[:4])
    ib = ",".join(bindings[:6])
    return ik, ib


def extract_output_layout(op_model, verb: str, noun: str, proto: str):
    out_sh = op_model.output_shape
    if not out_sh or not out_sh.members:
        return {"k": "E"}

    ol = {}
    ser = out_sh.serialization
    payload_name = ser.get("payload")
    headers_out = []
    body_members = {}

    for mname, msh in out_sh.members.items():
        mloc = msh.serialization.get("location", "body")
        if mloc == "header":
            hname = msh.serialization.get("name", mname)
            headers_out.append(f"{mname}:{hname}" if hname != mname else mname)
        elif mloc in ("statusCode", "headers"):
            continue
        else:
            body_members[mname] = msh

    if headers_out:
        ol["hd"] = ",".join(headers_out[:4])

    if proto == "rx":
        if payload_name and payload_name in body_members:
            psh = body_members[payload_name]
            rt = psh.serialization.get("name") or payload_name
            ol["rt"] = rt
            if psh.type_name == "structure":
                p_list_mems = [(k, s) for k, s in psh.members.items() if s.type_name == "list"]
                if verb == "L" and p_list_mems:
                    lname, lsh = p_list_mems[0]
                    ol["k"] = "WL"
                    ol["w"] = rt
                    ol["lw"] = lname
                    elem = lsh.member
                    ename = elem.serialization.get("name", "member")
                    if ename != "member":
                        ol["e"] = ename
                    if lsh.serialization.get("flattened", False):
                        ol["fl"] = 1
                    if elem.type_name == "structure":
                        f_str = encode_struct_fields(elem, noun, 7)
                        if f_str:
                            ol["f"] = f_str
                    x_str = encode_struct_fields(psh, noun, 6)
                    if x_str:
                        ol["x"] = x_str
                    return ol
                ol["k"] = "F"
                f_str = encode_struct_fields(psh, noun, 8)
                if f_str:
                    ol["f"] = f_str
                return ol
        else:
            ol["rt"] = out_sh.serialization.get("name") or out_sh.name

    if proto == "q":
        rw = ser.get("resultWrapper", "")
        default_rw = f"{op_model.name}Result"
        if rw and rw != default_rw:
            ol["rw"] = rw
        elif not rw:
            ol["rw"] = "-"

    if not body_members:
        ol["k"] = "E"
        return ol

    pt_name = ""
    for mname in body_members:
        if mname.lower() in ("nexttoken", "marker", "nextmarker", "paginationtoken", "continuationtoken"):
            xml_n = body_members[mname].serialization.get("name", "")
            pt_name = f"{mname};{xml_n}" if (xml_n and xml_n != mname) else mname
            break
    if pt_name:
        ol["pt"] = pt_name

    if verb == "LT":
        for mname, msh in body_members.items():
            xml_n = msh.serialization.get("name", "")
            wkey = f"{mname};{xml_n}" if (xml_n and xml_n != mname) else mname
            if msh.type_name == "map":
                ol["k"] = "k"
                ol["w"] = wkey
                return ol
            if msh.type_name == "list":
                ol["k"] = "K"
                ol["w"] = wkey
                elem = msh.member
                ename = elem.serialization.get("name", "member")
                if ename != "member":
                    ol["e"] = ename
                if msh.serialization.get("flattened", False):
                    ol["fl"] = 1
                if elem.type_name == "structure" and "key" in elem.members:
                    ol["lk"] = "k"
                return ol
            if msh.type_name == "structure":
                for sm, ssh in msh.members.items():
                    if ssh.type_name == "list" and "tag" in sm.lower():
                        ol["k"] = "WK"
                        ol["w"] = wkey
                        ol["lw"] = sm
                        elem = ssh.member
                        ename = elem.serialization.get("name", "member")
                        if ename != "member":
                            ol["e"] = ename
                        if elem.type_name == "structure" and "key" in elem.members:
                            ol["lk"] = "k"
                        x_str = encode_struct_fields(msh, noun, 5)
                        if x_str:
                            ol["x"] = x_str
                        return ol

    non_paging = {
        k: v for k, v in body_members.items()
        if k.lower() not in ("nexttoken", "marker", "nextmarker", "paginationtoken", "continuationtoken", "istruncated", "maxitems", "totalcount")
    }
    list_mems = [(k, v) for k, v in non_paging.items() if v.type_name == "list"]
    struct_mems = [(k, v) for k, v in non_paging.items() if v.type_name == "structure"]
    scalar_mems = [(k, v) for k, v in non_paging.items() if v.type_name not in ("list", "structure")]

    if (verb == "L" or (not struct_mems and not scalar_mems)) and list_mems:
        chosen_list = None
        for k, v in list_mems:
            kl = k.lower()
            if not any(b in kl for b in ("notfound", "failed", "error", "unprocessed")):
                chosen_list = (k, v)
                break
        if chosen_list is None:
            chosen_list = list_mems[0]
        lname, lsh = chosen_list
        xml_n = lsh.serialization.get("name", "")
        wkey = f"{lname};{xml_n}" if (xml_n and xml_n != lname) else lname
        elem = lsh.member
        ename = elem.serialization.get("name", "member")
        if ename != "member":
            ol["e"] = ename
        if lsh.serialization.get("flattened", False):
            ol["fl"] = 1
        ol["w"] = wkey
        if elem.type_name == "structure":
            ol["k"] = "L"
            f_str = encode_struct_fields(elem, noun, 7)
            if f_str:
                ol["f"] = f_str
        else:
            ol["k"] = "l"
            ll = lname.lower()
            if ll.endswith("arns"):
                ol["st"] = "a"
            elif ll.endswith("ids") or ll.endswith("identifiers"):
                ol["st"] = "i"
            else:
                ol["st"] = "n"
        extras = []
        for k, v in body_members.items():
            if k == lname or k == pt_name.split(";")[0]:
                continue
            code, dval, _ = classify_field(k, v, noun)
            xn = v.serialization.get("name", "")
            hdr = f"{k};{xn}" if (xn and xn != k) else k
            if code in ("l", "L"):
                el = v.member.serialization.get("name", "member")
                fl = "1" if v.serialization.get("flattened", False) else "0"
                extras.append(f"{hdr}:{code}={el}/{fl}")
            else:
                extras.append(f"{hdr}:{code}")
        if extras:
            ol["x"] = ",".join(extras[:4])
        return ol

    if struct_mems and len(scalar_mems) <= 3:
        primary = struct_mems[0]
        for k, v in struct_mems:
            kl = k.lower()
            if noun and (kl == noun or noun in kl or kl in noun):
                primary = (k, v)
                break
        wname, wsh = primary
        xml_n = wsh.serialization.get("name", "")
        wkey = f"{wname};{xml_n}" if (xml_n and xml_n != wname) else wname
        ol["k"] = "W"
        ol["w"] = wkey
        f_str = encode_struct_fields(wsh, noun, 8)
        if f_str:
            ol["f"] = f_str
        extras = []
        for k, v in body_members.items():
            if k == wname or k == pt_name.split(";")[0]:
                continue
            code, dval, _ = classify_field(k, v, noun)
            xn = v.serialization.get("name", "")
            hdr = f"{k};{xn}" if (xn and xn != k) else k
            if code == "s" and dval and dval != "ACTIVE":
                extras.append(f"{hdr}:s={dval}")
            else:
                extras.append(f"{hdr}:{code}")
        if extras:
            ol["x"] = ",".join(extras[:4])
        return ol

    ol["k"] = "F"
    f_str = encode_struct_fields(out_sh, noun, 8)
    if f_str:
        ol["f"] = f_str
    return ol


def extract_not_found(op_model, proto: str, noun: str, svc_default_nf: str) -> str:
    default_status = 404 if proto in ("rj", "rx") else 400
    candidates = []
    for err in op_model.error_shapes:
        meta_err = err.metadata.get("error", {})
        code = meta_err.get("code") or err.name
        cl = code.lower()
        if any(tok in cl for tok in ("notfound", "nosuch", "nonexistent", "doesnotexist", "notexist")):
            st = meta_err.get("httpStatusCode") or default_status
            # Rank: noun match > generic ResourceNotFound/NotFound/EntityNotFound > other
            if noun and noun in cl:
                rank = 0
            elif cl in ("resourcenotfoundexception", "notfoundexception", "entitynotfoundexception", "nosuchentity", "notfound", "resourcenotfound"):
                rank = 1
            else:
                rank = 2
            candidates.append((rank, code, st))
    if candidates:
        candidates.sort(key=lambda x: x[0])
        _, code, st = candidates[0]
        return f"{code}:{st}"
    return svc_default_nf


def find_service_default_nf(model, proto: str) -> str:
    default_status = 404 if proto in ("rj", "rx") else 400
    counts = Counter()
    statuses = {}
    for opn in model.operation_names:
        op = model.operation_model(opn)
        for err in op.error_shapes:
            meta_err = err.metadata.get("error", {})
            code = meta_err.get("code") or err.name
            cl = code.lower()
            if any(tok in cl for tok in ("notfound", "nosuch", "nonexistent", "doesnotexist")):
                counts[code] += 1
                if code not in statuses:
                    statuses[code] = meta_err.get("httpStatusCode") or default_status
    if counts:
        best = counts.most_common(1)[0][0]
        return f"{best}:{statuses[best]}"
    return f"ResourceNotFoundException:{default_status}"


def proto_code(model) -> str:
    p = model.protocol
    if p == "json":
        jv = model.metadata.get("jsonVersion", "1.1")
        return "j10" if jv == "1.0" else "j11"
    if p == "rest-json":
        return "rj"
    if p == "query":
        return "q"
    if p == "ec2":
        return "ec2"
    if p == "rest-xml":
        return "rx"
    if p == "smithy-rpc-v2-cbor":
        return "cbor"
    return "j11"


def compile_service(sess, svc_key: str, bc_name: str):
    model = sess.get_service_model(bc_name)
    p = proto_code(model)
    xml_ns = XMLNS_OVERRIDES.get(svc_key) or model.metadata.get("xmlNamespace", "")
    arn_pfx = (
        ARN_PREFIX_OVERRIDES.get(svc_key)
        or model.metadata.get("signingName")
        or model.metadata.get("endpointPrefix")
        or svc_key
    )
    svc_nf = find_service_default_nf(model, p)

    models_to_scan = [model]
    for extra_bc in EXTRA_MERGE_MODELS.get(svc_key, []):
        if extra_bc != bc_name:
            try:
                models_to_scan.append(sess.get_service_model(extra_bc))
            except Exception:
                pass

    ops = {}
    seen_routes = set()
    for mdl in models_to_scan:
        mdl_p = proto_code(mdl)
        for op_name in mdl.operation_names:
            op = mdl.operation_model(op_name)
            http = op.http
            method = http.get("method", "POST").upper()
            uri = http.get("requestUri", "/")
            status = int(http.get("responseCode", 200))

            eff_name = op_name
            if eff_name in ops:
                if (method, uri) in seen_routes:
                    continue
                eff_name = f"{op_name}_v1"

            seen_routes.add((method, uri))
            verb = classify_verb(op_name, op)
            noun = normalize_noun(op_name, verb)
            ik, ib = extract_input_keys(op, verb, noun)
            ol = extract_output_layout(op, verb, noun, mdl_p)
            nf = extract_not_found(op, mdl_p, noun, svc_nf)

            entry = {"v": verb, "r": noun}
            if method != "POST":
                entry["m"] = method
            if uri != "/":
                entry["u"] = uri
            if status != 200:
                entry["c"] = status
            if ik:
                entry["ik"] = ik
            if ib:
                entry["ib"] = ib
            if ol and ol != {"k": "E"}:
                entry["ol"] = ol
            if nf != svc_nf:
                entry["nf"] = nf
            ops[eff_name] = entry

    svc_obj = {
        "p": p,
        "a": arn_pfx,
        "nf": svc_nf,
        "ops": ops,
    }
    if xml_ns:
        svc_obj["x"] = xml_ns
    return svc_obj


def load_core_catalog_keys():
    with open(CORE_CATALOG_PATH) as f:
        txt = f.read()
    keys = re.findall(r'ServiceMeta\s*\{\s*key:\s*"([^"]+)"', txt)
    return keys


def load_reference_catalog_keys():
    keys = load_core_catalog_keys()
    if keys:
        return keys, CORE_CATALOG_PATH
    candidates = []
    env_path = os.environ.get("FLOCI_AWS_EMULATOR_CATALOG")
    if env_path:
        candidates.append(env_path)
    candidates.extend([
        os.path.join(os.path.dirname(REPO_ROOT), "blood-aws-sdk", "aws", "emulator", "catalog.blood"),
        os.path.join(os.path.expanduser("~"), "dev", "blood-aws-sdk", "aws", "emulator", "catalog.blood"),
    ])
    for path in candidates:
        if not os.path.exists(path):
            continue
        with open(path) as f:
            txt = f.read()
        keys = re.findall(r'ServiceMeta\s*\{\s*key:\s*"([^"]+)"', txt)
        if keys:
            return keys, path
    return None, None


def _decode_service_blob(chunks_text):
    chunks = re.findall(r'"([^"]*)"', chunks_text)
    return gzip.decompress(base64.b64decode("".join(chunks)))


def decode_catalog_data(path):
    with open(path) as f:
        txt = f.read()
    catalog = {}
    raw_total = 0
    if "pub fn catalog_service_blob" in txt:
        blob_fn = txt.split("pub fn catalog_service_blob", 1)[1]
        arms = re.findall(
            r'"([^"]+)"\s*=>\s*\.Some\(\((\d+)u64,\s*blob_from_chunks\(\[(.*?)\],\s*(\d+)u64\)\)\)',
            blob_fn,
            re.S,
        )
        if not arms:
            raise RuntimeError(f"No per-service arms found in {path}")
        for key, raw_len, chunks_text, cap in arms:
            raw = _decode_service_blob(chunks_text)
            if len(raw) != int(raw_len):
                raise RuntimeError(f"raw length mismatch for {key}: {len(raw)} != {raw_len}")
            catalog[key] = json.loads(raw)
            raw_total += len(raw)
        keys_block = txt.split("pub const CATALOG_SERVICE_KEYS", 1)[1].split("= [", 1)[1].split("\n]", 1)[0]
        declared_keys = re.findall(r'"([^"]+)"', keys_block)
        if declared_keys != list(catalog.keys()):
            raise RuntimeError("CATALOG_SERVICE_KEYS does not match catalog_service_blob arms")
    else:
        b64 = "".join(re.findall(r'out\.push_str\("([^"]+)"\)', txt))
        if not b64:
            raise RuntimeError(f"No catalog blob found in {path}")
        raw = gzip.decompress(base64.b64decode(b64))
        catalog = json.loads(raw)
        raw_total = len(raw)
    return catalog, raw_total


def check_parity():
    catalog, raw_total = decode_catalog_data(OUT_BLOOD_PATH)
    total_ops = sum(len(s["ops"]) for s in catalog.values())
    with open(OUT_BLOOD_PATH) as f:
        txt = f.read()
    declared_raw = int(re.search(r'CATALOG_RAW_LEN: u64 = (\d+)u64', txt).group(1))
    declared_svc = int(re.search(r'CATALOG_SERVICE_COUNT: u64 = (\d+)u64', txt).group(1))
    declared_ops = int(re.search(r'CATALOG_OP_COUNT: u64 = (\d+)u64', txt).group(1))
    if declared_svc != len(catalog):
        raise SystemExit(f"Service count drift: declared {declared_svc}, decoded {len(catalog)}")
    if declared_ops != total_ops:
        raise SystemExit(f"Operation count drift: declared {declared_ops}, decoded {total_ops}")
    if declared_raw != raw_total:
        raise SystemExit(f"Raw byte count drift: declared {declared_raw}, decoded {raw_total}")
    ref_keys, ref_path = load_reference_catalog_keys()
    if ref_keys is not None:
        core_set = set(ref_keys)
        univ_set = set(catalog.keys())
        if core_set != univ_set:
            raise SystemExit(
                f"Catalog drift detected! ref_only={sorted(core_set - univ_set)} univ_only={sorted(univ_set - core_set)}"
            )
        print(f"OK: {os.path.relpath(ref_path, REPO_ROOT)} and pkg/universal/catalog_data.blood match 1:1 ({len(ref_keys)} services, {total_ops} ops)")
    else:
        print(f"OK: pkg/universal/catalog_data.blood internally consistent ({len(catalog)} services, {total_ops} ops); no external catalog reference found")


def write_catalog_data(catalog):
    chunk_size = 4096
    raw_total = 0
    gz_total = 0
    b64_total = 0
    entries = []
    for key, svc in catalog.items():
        raw_json = json.dumps(svc, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
        gz_bytes = gzip.compress(raw_json, compresslevel=9, mtime=0)
        b64_str = base64.b64encode(gz_bytes).decode("ascii")
        chunks = [b64_str[i:i + chunk_size] for i in range(0, len(b64_str), chunk_size)]
        entries.append((key, len(raw_json), b64_str, chunks))
        raw_total += len(raw_json)
        gz_total += len(gz_bytes)
        b64_total += len(b64_str)

    total_ops = sum(len(s["ops"]) for s in catalog.values())
    lines = [
        "/// Auto-generated by tools/gen_universal_catalog.py from botocore 1.43.108.",
        f"/// Covers {len(catalog)} AWS services and {total_ops} operations (per-service gzip+base64: {b64_total} bytes total, raw JSON: {raw_total} bytes total).",
        "namespace floci_universal",
        "",
        f"pub const CATALOG_RAW_LEN: u64 = {raw_total}u64",
        f"pub const CATALOG_SERVICE_COUNT: u64 = {len(catalog)}u64",
        f"pub const CATALOG_OP_COUNT: u64 = {total_ops}u64",
        "",
        f"pub const CATALOG_SERVICE_KEYS: [str; {len(catalog)}] = [",
    ]
    keys = [e[0] for e in entries]
    for i in range(0, len(keys), 8):
        lines.append("    " + ", ".join(f'"{k}"' for k in keys[i:i + 8]) + ",")
    lines.extend([
        "]",
        "",
        "pub fn catalog_service_keys() -> Vec<str> {",
        f"    let out: Vec<str> = Vec.with_capacity({len(catalog)}u64)",
        "    for k in CATALOG_SERVICE_KEYS { out.push(k.clone()) }",
        "    out",
        "}",
        "",
        "priv fn blob_from_chunks(chunks: [str], cap: u64) -> str {",
        "    let out = std.bytes.Bytes.with_capacity(cap)",
        "    for c in chunks { out.push_str(c) }",
        "    let res: Option<str> = try out.to_str()",
        '    res ?? ""',
        "}",
        "",
        "pub fn catalog_service_blob(key: str) -> Option<(u64, str)> {",
        "    match key {",
    ])
    for key, raw_len, b64_str, chunks in entries:
        lines.append(f'        "{key}" => .Some(({raw_len}u64, blob_from_chunks([')
        for ch in chunks:
            lines.append(f'            "{ch}",')
        lines.append(f"        ], {len(b64_str)}u64))),")
    lines.extend([
        "        _ => .None,",
        "    }",
        "}",
        "",
    ])
    os.makedirs(os.path.dirname(OUT_BLOOD_PATH), exist_ok=True)
    with open(OUT_BLOOD_PATH, "w") as f:
        f.write("\n".join(lines))
    return len(catalog), total_ops, raw_total, gz_total, b64_total


def main():
    if "--check" in sys.argv:
        check_parity()
        return

    if "--repack" in sys.argv:
        catalog, _ = decode_catalog_data(OUT_BLOOD_PATH)
        n_svc, total_ops, raw_total, gz_total, b64_total = write_catalog_data(catalog)
        print(f"Repacked services: {n_svc}")
        print(f"Total operations:  {total_ops}")
        print(f"Raw JSON size:     {raw_total:,} bytes ({raw_total/1024:.1f} KB)")
        print(f"Gzip level-9 size: {gz_total:,} bytes ({gz_total/1024:.1f} KB)")
        print(f"Base64 size:       {b64_total:,} bytes ({b64_total/1024:.1f} KB)")
        print(f"Wrote {OUT_BLOOD_PATH}")
        return

    if botocore is None:
        raise SystemExit("botocore is required to regenerate catalog_data.blood (or pass --check/--repack)")

    core_keys, ref_path = load_reference_catalog_keys()
    if core_keys is None:
        raise SystemExit(f"No catalog keys found in {CORE_CATALOG_PATH} or local aws.emulator checkout")
    sess = botocore.session.get_session()
    catalog = {}

    for key in core_keys:
        bc = BC_OVERRIDES.get(key, key)
        catalog[key] = compile_service(sess, key, bc)

    raw_json = json.dumps(catalog, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    os.makedirs(os.path.dirname(OUT_JSON_DEBUG), exist_ok=True)
    with open(OUT_JSON_DEBUG, "wb") as f:
        f.write(raw_json)

    total_ops = sum(len(s["ops"]) for s in catalog.values())
    verb_counts = Counter()
    for s in catalog.values():
        for op in s["ops"].values():
            verb_counts[op["v"]] += 1

    print(f"Services compiled: {len(catalog)} (from {os.path.relpath(ref_path, REPO_ROOT)} SSoT)")
    print(f"Total operations:  {total_ops}")
    print(f"Verb distribution: {dict(verb_counts.most_common())}")

    samples = [
        ("athena", ["CreateWorkGroup", "GetWorkGroup", "ListWorkGroups", "UpdateWorkGroup", "DeleteWorkGroup", "TagResource", "ListTagsForResource"]),
        ("eks", ["CreateCluster", "DescribeCluster", "ListClusters", "DeleteCluster", "TagResource", "UntagResource", "ListTagsForResource"]),
        ("rds", ["CreateDBInstance", "DescribeDBInstances", "DeleteDBInstance", "AddTagsToResource", "ListTagsForResource"]),
        ("ec2", ["CreateVpc", "DescribeVpcs", "DeleteVpc", "CreateTags", "DescribeTags", "DeleteTags"]),
        ("route53", ["CreateHostedZone", "GetHostedZone", "ListHostedZones", "DeleteHostedZone", "ChangeTagsForResource", "ListTagsForResource"]),
        ("cloudfront", ["CreateDistribution", "GetDistribution", "ListDistributions", "DeleteDistribution"]),
        ("eventsv2", ["CreateEventBus", "DescribeEventBus", "ListEventBuses", "DeleteEventBus"]),
        ("codebuild", ["CreateProject", "BatchGetProjects", "ListProjects", "UpdateProject", "DeleteProject"]),
        ("wafv2", ["CreateWebACL", "GetWebACL", "ListWebACLs", "DeleteWebACL"]),
        ("organizations", ["CreateAccount", "DescribeAccount", "ListAccounts", "CreateOrganizationalUnit", "ListOrganizationalUnitsForParent"]),
    ]
    print("\n=== Sample Catalog Entries ===")
    for sk, op_list in samples:
        s = catalog[sk]
        print(f"  [{sk}] p={s['p']} a={s['a']} x={s.get('x','')} nf={s['nf']}")
        for opn in op_list:
            print(f"    {opn}: {json.dumps(s['ops'].get(opn))}")

    n_svc, total_ops, raw_total, gz_total, b64_total = write_catalog_data(catalog)
    print(f"\nRaw JSON size:     {raw_total:,} bytes ({raw_total/1024:.1f} KB)")
    print(f"Gzip level-9 size: {gz_total:,} bytes ({gz_total/1024:.1f} KB)")
    print(f"Base64 size:       {b64_total:,} bytes ({b64_total/1024:.1f} KB)")
    print(f"Wrote {OUT_BLOOD_PATH}")


if __name__ == "__main__":
    main()