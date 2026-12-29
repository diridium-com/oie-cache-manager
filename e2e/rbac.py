# SPDX-FileCopyrightText: Copyright 2026 Diridium Technologies Inc.
# SPDX-License-Identifier: MPL-2.0

"""The rbac scenario: rbac (role-based-access-control) installed alongside the plugin, and what each role may do."""

import os
import uuid
import xml.etree.ElementTree as ET

import cache as c
from oie import Api, ApiError

RBAC = "/extensions/rbac"
VIEW, MANAGE = "View Caches", "Manage Caches"


def _add(parent, tag, text=None):
    el = ET.SubElement(parent, tag)
    el.text = text
    return el


def _user_with_role(api, port, name, permissions):
    """A new engine user whose rbac role has these permissions, logged in."""
    password = "Cm-e2e-" + uuid.uuid4().hex[:12] + "!"
    user = ET.Element("user")
    for tag, text in (("username", name), ("firstName", "CM"), ("lastName", "e2e"), ("email", name + "@example.com")):
        _add(user, tag, text)
    api.xml("POST", "/users", ET.tostring(user, "unicode"))
    uid = api.xml("GET", f"/users/{name}").findtext("id")
    status, text = api.request("PUT", f"/users/{uid}/password", password, content_type="text/plain")
    if status not in (200, 204) or "<string>" in text:   # a list of strings is the password rules it broke
        raise ApiError(f"PUT /users/{uid}/password -> HTTP {status}: {text[:300]}")
    role = ET.Element("com.diridium.rbac.Role")
    _add(role, "name", name)
    _add(role, "description", "oie-cache-manager e2e")
    holder = _add(role, "permissions")
    for permission in permissions:
        _add(holder, "string", permission)
    _add(role, "channelIds")
    _add(role, "isAdmin", "false")
    rid = api.xml("POST", RBAC + "/roles", ET.tostring(role, "unicode")).findtext("id")
    api.xml("POST", f"{RBAC}/users/{uid}/role/{rid}")
    session = Api(port, name, password)
    session.login(wait=60)
    return session


def rbac(r, engine, db, name, settings, new_zip, rbac_zip):
    """A role needs View Caches to read and Manage Caches to change or test. Each role is the other's control."""
    api = engine.start()
    for z in (new_zip, rbac_zip):
        r.check(f"{os.path.basename(z)} installs", *c.install(api, z))
    engine.stop()
    c.create_lookup_table(db, engine, name)
    api = engine.start()
    r.check("the engine loaded the plugin", c.plugin_loaded(api))
    r.check("rbac is running", api.request("GET", RBAC + "/roles")[0] == 200)
    d = c.definition(db, engine, settings, "cm_e2e")
    d["id"] = c.fields(api.xml("POST", c.EXT + "/definitions", c.definition_xml(d)))["id"]

    one = f"{c.EXT}/definitions/{d['id']}"
    body = c.definition_xml(d)
    other = c.definition_xml({**d, "id": "", "name": "cm_e2e_new"})
    reads = [("GET", c.EXT + "/definitions", None), ("GET", one, None), ("GET", c.EXT + "/statistics", None),
             ("GET", one + "/statistics", None), ("GET", one + "/snapshot", None)]
    # The delete is last: the calls before it need the definition.
    changes = [("POST", c.EXT + "/definitions", other), ("PUT", one, body), ("POST", one + "/refresh", None),
               ("POST", one + "/testConnection", None), ("POST", c.EXT + "/testConnectionInline", body),
               ("POST", c.EXT + "/testQueryInline?sampleKey=k1", body), ("DELETE", one, None)]
    roles = (("no cache permission", "cm-e2e-none", ["viewChannels"], (), reads + changes),
             ("View Caches only", "cm-e2e-view", [VIEW], reads, changes),
             ("Manage Caches only", "cm-e2e-manage", [MANAGE], changes, reads))
    for label, username, permissions, allowed, refused in roles:
        session = _user_with_role(api, engine.port, username, permissions)
        for expected, calls in (("refused", refused), ("allowed", allowed)):
            for method, path, payload in calls:
                status, text = session.request(method, path, payload)
                ok = status == 403 if expected == "refused" else status in (200, 204)
                shown = path.replace(c.EXT, "").replace(d["id"], "{id}")
                r.check(f"{label}: {method} {shown} is {expected}", ok, f"HTTP {status} {text[:200]}")
    left = {c.fields(el).get("name") for el in api.xml("GET", c.EXT + "/definitions").iter("cacheDefinition")}
    r.check("only the Manage Caches role's changes were made", left == {"cm_e2e_new"}, left)
    engine.stop()
    # rbac logs a WARN for each call it refuses, naming the plugin's operation.
    lines = engine.plugin_log_lines(("WARN", "ERROR"))
    denied = [line for line in lines if "RbacAuthorizationController" in line and " denied for operation " in line]
    expected = sum(len(refused) for *_, refused in roles)
    r.check("rbac logged each refusal", len(denied) == expected, f"{len(denied)} of {expected}")
    other = [line for line in lines if line not in denied]
    r.check("no other WARN or ERROR from or about the plugin", not other, " | ".join(other)[:600])
