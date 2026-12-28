"""Strict user-defined physical boundary groups for mapped CAD face IDs."""
from __future__ import annotations
import re
ROLES=("inlet","outlet","wall","symmetry")
NAME=re.compile(r"^(inlet|outlet|wall|symmetry)(?:_[a-z][a-z0-9]*(?:_[a-z0-9]+)*)?$")
def role(name):
    if not isinstance(name,str) or len(name)>32:return None
    m=NAME.fullmatch(name)
    return m.group(1) if m else None
def validate(assign,face_ids,confirmed=True):
    if not isinstance(assign,dict) or set(assign)!=set(str(i) for i in face_ids):raise ValueError("Assign every native CAD face")
    roles={name:role(name) for name in assign.values() if isinstance(name,str)}
    if len(roles)>32 or any(not isinstance(v,str) or v not in roles or roles[v] is None for v in assign.values()):raise ValueError("Boundary group names: inlet/outlet/wall/symmetry or role_lowercase_slug, ≤32 characters, at most 32 groups")
    if confirmed is not True:raise ValueError("Confirm solid is the fluid domain")
    if not {"inlet","outlet"}.issubset(set(roles.values())):raise ValueError("Select at least one inlet-role and outlet-role group")
    return roles
