#!/usr/bin/env python3
"""Summarize a Steam Input configuration VDF (controller_mappings).

Usage: steam_input_vdf_summary.py <file.vdf> [--all-presets]

Prints the Default preset as  input -> mode -> bindings  and flags
trackpad-sourced inputs (needed when the handheld has no trackpads).
VDF notes: `group` and `preset` are duplicate keys (list-of-pairs parse),
and preset.group_source_bindings entries are (group_id, "<input> <state>").
"""
import re
import sys


def tokenize(s):
    return re.findall(r'"[^"]*"|\{|\}', s)


def parse_pairs(tokens, i=0):
    out = []
    while i < len(tokens):
        t = tokens[i]
        if t == '}':
            return out, i + 1
        if t == '{':
            i += 1
            continue
        key = t[1:-1]
        i += 1
        if i < len(tokens) and tokens[i] == '{':
            val, i = parse_pairs(tokens, i + 1)
            out.append((key, val))
        else:
            val = tokens[i][1:-1] if i < len(tokens) else ''
            i += 1
            out.append((key, val))
    return out, i


def get(d, k, default=None):
    for kk, v in d:
        if kk == k:
            return v
    return default


def getall(d, k):
    return [v for kk, v in d if kk == k]


def collect_bindings(node, acc):
    if isinstance(node, list):
        for k, v in node:
            if k in ('binding', 'start_binding', 'end_binding') and isinstance(v, str):
                acc.append(v)
            else:
                collect_bindings(v, acc)


def bindings_of(group):
    res = {}
    for iname, iv in get(group, 'inputs', []) or []:
        if not isinstance(iv, list):
            continue
        acc = []
        collect_bindings(iv, acc)
        if acc:
            res[iname] = list(dict.fromkeys(acc))
    return res


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    raw = open(sys.argv[1], encoding='utf-8', errors='replace').read()
    show_all = '--all-presets' in sys.argv
    root, _ = parse_pairs(tokenize(raw))
    cm = get(root, 'controller_mappings', [])
    if not cm:
        sys.exit('no controller_mappings in ' + sys.argv[1])
    print('title:', get(cm, 'title', '?'), '| controller_type:', get(cm, 'controller_type', '?'))
    print('description:', (get(cm, 'description', '') or '')[:200])
    groups = {get(g, 'id'): g for g in getall(cm, 'group')}
    presets = getall(cm, 'preset')
    print('presets:', [get(p, 'name', '?') for p in presets])
    for p in presets:
        name = get(p, 'name', '?')
        if name != 'Default' and not show_all:
            continue
        print('==== preset', name)
        for gid, inp in get(p, 'group_source_bindings', []) or []:
            # group_id first (VDF quirk); tolerate reversed order
            if not str(gid).isdigit() and str(inp).isdigit():
                gid, inp = inp, gid
            g = groups.get(gid)
            if not g:
                continue
            mode = get(g, 'mode', '?')
            b = bindings_of(g)
            flat = []
            for k, vs in b.items():
                flat.append(f"{k}={'/'.join(vs)}")
            flag = ' [TRACKPAD]' if 'trackpad' in inp else ''
            print(f"  {inp:30s} g{gid:>3} {mode:16s}{flag} {' ; '.join(flat)[:300]}")


if __name__ == '__main__':
    main()
