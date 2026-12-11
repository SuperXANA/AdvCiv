"""Read Civ4 XML and edit direct scalar fields without reserializing its bytes."""

import re
from xml.parsers import expat


class Node:
    """Element positions are half-open byte offsets in the original document."""

    __slots__ = ("name", "children", "text", "start", "open_end",
                 "close_start", "end", "_raw")

    def __init__(self, name, raw, start, open_end):
        self.name = name
        self.children = []
        self.text = ""
        self.start = start
        self.open_end = open_end
        self.close_start = self.end = None
        self._raw = raw


_OPEN_TAG = re.compile(br"""<(?:[^>"']+|"[^"]*"|'[^']*')*>""")
_MARKUP = re.compile(br"<!--.*?-->|<\?.*?\?>|<!\[CDATA\[.*?\]\]>", re.S)
_NEWLINE = re.compile(br"\r\n|\r|\n")
_FIELD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_VALUE = re.compile(r"[+-]?[0-9]+|[A-Za-z_][A-Za-z0-9_]*")
_SPACE = b" \r\n\t"


def parse(raw):
    """Parse bytes in their XML-declared ASCII-compatible encoding."""
    if not isinstance(raw, bytes):
        raise TypeError("parse requires the original XML bytes")
    if b"\x00" in raw or raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ValueError("use an ASCII-compatible XML encoding such as UTF-8 or ISO-8859-1")
    parser = expat.ParserCreate()
    stack = []
    root = None

    def start(name, attrs):
        nonlocal root
        pos = parser.CurrentByteIndex
        tag = _OPEN_TAG.match(raw, pos)
        if tag is None:
            raise ValueError("unsupported XML start tag at byte %d" % pos)
        node = Node(name, raw, pos, tag.end())
        if stack:
            stack[-1].children.append(node)
        else:
            root = node
        stack.append(node)

    def end(name):
        node = stack.pop()
        if raw[node.open_end - 2:node.open_end] == b"/>":
            node.close_start = node.end = node.open_end
        else:
            node.close_start = parser.CurrentByteIndex
            node.end = raw.index(b">", node.close_start) + 1

    def characters(value):
        if stack:
            stack[-1].text += value

    def reject_doctype(*args):
        raise ValueError("DOCTYPE declarations are unsupported in Civ4 authoring files")

    parser.StartDoctypeDeclHandler = reject_doctype
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = characters
    try:
        parser.Parse(raw, True)
    except (expat.ExpatError, LookupError) as exc:
        raise ValueError("invalid XML: %s" % exc) from exc
    return root


def _scalar_edit(raw, node, value):
    if node.children:
        raise ValueError("expected a scalar <%s> at byte %d" % (node.name, node.start))
    if node.text.strip() == value:
        return None
    data = value.encode("ascii")
    if node.open_end == node.end:  # Expand an empty element, retaining attributes.
        return (node.open_end - 2, node.end, b">" + data + b"</" + node.name.encode("ascii") + b">")

    # Markup belongs to the author. Replace only the text containing the token,
    # including the case where that text lives inside a CDATA section.
    spans = []
    pos = node.open_end
    for markup in _MARKUP.finditer(raw, pos, node.close_start):
        spans.append((pos, markup.start()))
        if raw.startswith(b"<![CDATA[", markup.start()):
            spans.append((markup.start() + len(b"<![CDATA["), markup.end() - 3))
        pos = markup.end()
    spans.append((pos, node.close_start))
    tokens = []
    for first, last in spans:
        chunk = raw[first:last]
        if chunk.strip(_SPACE):
            tokens.append((last - len(chunk.lstrip(_SPACE)), first + len(chunk.rstrip(_SPACE))))
    if len(tokens) > 1:
        raise ValueError("<%s> at byte %d has a value split by XML markup; edit it explicitly"
                         % (node.name, node.start))
    first, last = tokens[0] if tokens else (node.close_start, node.close_start)
    return first, last, data


def _indent(raw, offset):
    pos = max(raw.rfind(b"\r", 0, offset), raw.rfind(b"\n", 0, offset)) + 1
    prefix = raw[pos:offset]
    return prefix if not prefix.strip(b" \t") else None


def _insertion(raw, record, slot, elements):
    """Insert before standalone comments on the following field, after an inline comment."""
    children = record.children
    prev = children[slot - 1] if slot else None
    following = children[slot] if slot < len(children) else None
    start = prev.end if prev else record.open_end
    end = following.start if following else record.close_start
    # Find the first line ending outside any comment/PI/CDATA in this gap.
    pos = start
    newline = None
    for markup in _MARKUP.finditer(raw, start, end):
        newline = _NEWLINE.search(raw, pos, markup.start())
        if newline:
            break
        pos = markup.end()
    if newline is None:
        newline = _NEWLINE.search(raw, pos, end)
    if newline is None:
        return start, start, b"".join(elements)
    indent = None
    for neighbor in (following, prev):
        if neighbor is not None:
            indent = _indent(raw, neighbor.start)
            if indent is not None:
                break
    if indent is None:
        indent = (_indent(raw, record.start) or b"") + b"\t"
    inserted = b"".join(indent + element + newline.group() for element in elements)
    return newline.end(), newline.end(), inserted


def patch(raw, updates, order):
    """Apply (record, {field: token}) pairs to original bytes; order is schema order.

    Existing scalar values are replaced in their original positions. An unknown
    sibling is preserved. A new field requires a position compatible with all
    ranked siblings. An ambiguous match or order raises ValueError.
    """
    rank = {name: index for index, name in enumerate(order)}
    edits = []
    seen = set()
    for record, settings in updates:
        if record._raw is not raw and record._raw != raw:
            raise ValueError("patch record comes from another XML document")
        if record.start in seen:
            raise ValueError("multiple updates for record at byte %d" % record.start)
        seen.add(record.start)
        if record.open_end == record.end and settings:
            raise ValueError("cannot add fields to a self-closing record")
        additions = {}
        for name, new_value in settings.items():
            value = str(new_value)
            if name not in rank or not _FIELD.fullmatch(name) or not _VALUE.fullmatch(value):
                raise ValueError("invalid UWAI scalar field or value: %s=%r" % (name, value))
            matches = [child for child in record.children if child.name == name]
            if len(matches) > 1:
                raise ValueError("duplicate <%s> in record at byte %d" % (name, record.start))
            if matches:
                edit = _scalar_edit(raw, matches[0], value)
                if edit:
                    edits.append(edit)
                continue
            before = -1
            after = len(record.children)
            for index, child in enumerate(record.children):
                if child.name not in rank:
                    continue
                if rank[child.name] < rank[name]:
                    before = index
                else:
                    after = min(after, index)
            if before >= after:
                raise ValueError("no schema-ordered insertion point for <%s> in record at byte %d"
                                 % (name, record.start))
            element = ("<%s>%s</%s>" % (name, value, name)).encode("ascii")
            additions.setdefault(after, []).append((rank[name], element))
        for slot, group in additions.items():
            edits.append(_insertion(raw, record, slot, [element for _, element in sorted(group)]))

    pieces = []
    last = 0
    for start, end, replacement in sorted(edits):
        if start < last:
            raise ValueError("overlapping XML byte edits")
        pieces.extend((raw[last:start], replacement))
        last = end
    pieces.append(raw[last:])
    return b"".join(pieces)
