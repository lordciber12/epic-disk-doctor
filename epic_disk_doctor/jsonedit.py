# Copyright (c) 2026 Anthony Atencio (Elementx Corporation) - MIT
"""Minimal JSON scanner locating string values so they can be replaced in
place, keeping every other byte (whitespace, key order, line endings)."""
import json

_WS = " \t\r\n"


def _ws(t, i):
    while i < len(t) and t[i] in _WS:
        i += 1
    return i


def _str_end(t, i):
    if i >= len(t) or t[i] != '"':
        raise ValueError("expected string at %d" % i)
    i += 1
    while i < len(t):
        c = t[i]
        if c == "\\":
            i += 2
            continue
        if c == '"':
            return i + 1
        i += 1
    raise ValueError("unterminated string")


def _value(t, i, path, spans):
    if i >= len(t):
        raise ValueError("unexpected end")
    c = t[i]
    if c == '"':
        end = _str_end(t, i)
        spans[path] = (i, end)
        return end
    if c == "{":
        i = _ws(t, i + 1)
        if t[i] == "}":
            return i + 1
        while True:
            kend = _str_end(t, i)
            key = json.loads(t[i:kend])
            i = _ws(t, kend)
            if t[i] != ":":
                raise ValueError("expected ':'")
            i = _ws(t, i + 1)
            i = _value(t, i, path + (key,), spans)
            i = _ws(t, i)
            if t[i] == ",":
                i = _ws(t, i + 1)
                continue
            if t[i] == "}":
                return i + 1
            raise ValueError("expected ',' or '}'")
    if c == "[":
        i = _ws(t, i + 1)
        if t[i] == "]":
            return i + 1
        n = 0
        while True:
            i = _value(t, i, path + (n,), spans)
            n += 1
            i = _ws(t, i)
            if t[i] == ",":
                i = _ws(t, i + 1)
                continue
            if t[i] == "]":
                return i + 1
            raise ValueError("expected ',' or ']'")
    j = i
    while j < len(t) and t[j] not in ",]} \t\r\n":
        j += 1
    if j == i:
        raise ValueError("bad value at %d" % i)
    return j


def string_spans(text):
    """Map json-path tuple -> (start, end) of each string value (with quotes)."""
    spans = {}
    i = _ws(text, 0)
    end = _value(text, i, (), spans)
    if _ws(text, end) != len(text):
        raise ValueError("trailing data")
    return spans


def replace_strings(text, replacements):
    """replacements: {path_tuple: new_str}. Returns new text; all other
    characters are untouched."""
    spans = string_spans(text)
    out = text
    for path in sorted(replacements, key=lambda p: spans[p][0], reverse=True):
        start, end = spans[path]
        ascii_only = "\\u" in text[start:end]
        out = out[:start] + json.dumps(replacements[path], ensure_ascii=ascii_only) + out[end:]
    return out
