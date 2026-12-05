#!/usr/bin/env python3
"""mlp.personality: One-off migration of a CIV4LeaderHeadInfos.xml to the
leader personality variant system.

Before:  every <LeaderHeadInfo> holds its AI behavior data inline.
After:   that data lives in a LEADERPERSONALITY_... element of its own in
         CIV4LeaderPersonalityInfos.xml, and the leader lists that element
         under <Personalities>. Each leader starts out with exactly one
         personality, so that the AI behaves just as before the migration.

LEADER_X becomes LEADERPERSONALITY_X; LEADER_DEFAULTS is split into
LEADER_DEFAULTS (music) and LEADERPERSONALITY_DEFAULTS (everything else).

The file is split textually - elements are moved as they are, including the
comments in front of them - so the result diffs cleanly against the input.

Usage:
    SplitLeaderPersonalities.py path/to/CIV4LeaderHeadInfos.xml [--out-dir DIR]

Without --out-dir, the input file gets overwritten and the new file is
written next to it.
"""
from __future__ import print_function

import argparse
import io
import os
import re
import sys

# Elements that stay with the leader; everything else is AI behavior data.
LEADER_ELEMENTS = frozenset((
    "Type", "Description", "Civilopedia", "ArtDefineTag",
    "FavoriteCivic", "FavoriteReligion", "Traits",
    "DiplomacyIntroMusicPeace", "DiplomacyMusicPeace",
    "DiplomacyIntroMusicWar", "DiplomacyMusicWar",
))
# The <Personalities> list goes after the last of these that is present
# (the schema expects it right after ArtDefineTag).
INSERT_AFTER = ("ArtDefineTag", "Civilopedia", "Description", "Type")

TOKEN = re.compile(r"<!--.*?-->|<\?.*?\?>|<[^>]*>", re.S)
TAG_NAME = re.compile(r"</?\s*([\w:.-]+)")

PERSONALITY_FILE_COMMENT = """\
<!-- mlp.personality: AI behavior data of the leaders. Each element here is a
	 personality variant that leaders in CIV4LeaderHeadInfos.xml can list
	 under Personalities; a leader that lists several gets one of them at
	 the start of the game (weighted roll).
	 Inheritance: An element that names a ParentPersonality (which has to be
	 defined further up in this file) starts out as a copy of its parent;
	 all other elements start out as a copy of LEADERPERSONALITY_DEFAULTS.
	 Either way, an element only needs to set what it wants to be different.
	 For the list elements (Flavors, ContactRands etc.), this works per list
	 entry - to get rid of an inherited entry, set it to 0 explicitly.
	 Description is optional; if set, it is shown next to the leader's name. -->
"""


def fail(msg):
    sys.exit("SplitLeaderPersonalities: " + msg)


class Block(object):
    """One <LeaderHeadInfo> element: head (through the line of the start tag),
    chunks (one per child element, with leading comments/whitespace and the
    rest of its last line) and tail (from the last child to the end tag)."""

    def __init__(self):
        self.start = self.end = 0
        self.head = self.tail = ""
        self.chunks = []  # (element name, text)

    def child_text(self, name):
        for n, text in self.chunks:
            if n == name:
                return text
        return None

    def leader_type(self):
        text = self.child_text("Type")
        type_xml = TOKEN.sub(lambda m: "" if m.group(0).startswith("<!--")
                             else m.group(0), text or "")
        m = re.search(r"<Type>\s*([^<\s]+)\s*</Type>", type_xml)
        if not m:
            fail("LeaderHeadInfo without a Type near offset %d" % self.start)
        return m.group(1)


def parse(text):
    """Returns the list of LeaderHeadInfo Blocks in text."""
    tokens = [(m.start(), m.end(), m.group(0)) for m in TOKEN.finditer(text)]
    comments = [(s, e) for s, e, t in tokens if t.startswith("<!--")]

    def line_end(pos):
        """Offset just past the line that pos is on - without cutting a
        comment that begins on that line in half."""
        while True:
            nl = text.find("\n", pos)
            bound = len(text) if nl < 0 else nl + 1
            inside = [e for s, e in comments if s < bound < e]
            if not inside:
                return bound
            pos = inside[0]

    blocks = []
    stack = []  # names of the open elements
    block = None
    child = None  # (name, start offset) of the block child being scanned
    children = []  # (name, start, end) of the current block's children
    for start, end, tok in tokens:
        if tok.startswith("<!--") or tok.startswith("<?"):
            continue
        name = TAG_NAME.match(tok).group(1)
        closing = tok.startswith("</")
        selfclosing = tok.endswith("/>")
        if not closing:
            if block is None and name == "LeaderHeadInfo":
                if selfclosing:
                    fail("empty LeaderHeadInfo element")
                block = Block()
                block.start = text.rfind("\n", 0, start) + 1
                block.depth = len(stack)
                block.head_end = line_end(end)
                children = []
            elif block is not None and len(stack) == block.depth + 1:
                child = (name, start)
                if selfclosing:
                    children.append((name, start, end))
                    child = None
            if not selfclosing:
                stack.append(name)
            continue
        if not stack or stack[-1] != name:
            fail("malformed XML: unexpected </%s> at offset %d" % (name, start))
        stack.pop()
        if block is None:
            continue
        if len(stack) == block.depth + 1:  # a block child has ended
            children.append((child[0], child[1], end))
            child = None
        elif len(stack) == block.depth:  # the block has ended
            head_end = block.head_end
            block.head = text[block.start:head_end]
            bound = head_end
            for cname, cstart, cend in children:
                if cstart < bound:
                    fail("two elements on one line near offset %d; "
                         "please put <%s> on a line of its own" % (cstart, cname))
                new_bound = line_end(cend)
                block.chunks.append((cname, text[bound:new_bound]))
                bound = new_bound
            if start < bound:
                fail("</LeaderHeadInfo> shares a line with <%s> near offset %d"
                     % (children[-1][0], start))
            block.end = line_end(end)
            block.tail = text[bound:block.end]
            blocks.append(block)
            block = None
    if stack or block is not None:
        fail("malformed XML: unclosed element <%s>" % stack[-1])
    return blocks


def personality_type(leader_type):
    if not leader_type.startswith("LEADER_"):
        fail("leader type %s doesn't start with LEADER_" % leader_type)
    return "LEADERPERSONALITY_" + leader_type[len("LEADER_"):]


def convert(text):
    blocks = parse(text)
    if any(block.child_text("Personalities") is not None for block in blocks):
        fail("the input already uses <Personalities>; nothing to do")
    if not blocks:
        fail("no LeaderHeadInfo elements found")
    nl = "\r\n" if "\r\n" in text else "\n"
    leader_out = []
    pers_out = []
    pos = 0
    n_moved = 0
    for block in blocks:
        leader_out.append(text[pos:block.start])
        pos = block.end
        ltype = block.leader_type()
        ptype = personality_type(ltype)
        is_defaults = ltype.endswith("_DEFAULTS")
        block_indent = re.match(r"[ \t]*", block.head).group(0)
        type_chunk = block.child_text("Type")
        child_indent = re.match(r"[ \t]*", type_chunk.split("\n")[-2 if type_chunk.endswith("\n") else -1]).group(0)
        # Indentation unit: whatever the children have in addition to the block
        unit = child_indent[len(block_indent):] or "\t"

        after = [n for n in INSERT_AFTER if block.child_text(n) is not None][0]
        out = [block.head]
        pers = []
        for name, chunk in block.chunks:
            if name in LEADER_ELEMENTS:
                out.append(chunk)
            else:
                pers.append(chunk)
                n_moved += 1
            if name == after and not is_defaults:
                out.append(nl.join((
                    child_indent + "<Personalities>",
                    child_indent + unit + "<Personality>",
                    child_indent + unit * 2 + "<PersonalityType>" + ptype + "</PersonalityType>",
                    child_indent + unit * 2 + "<iWeight>1</iWeight>",
                    child_indent + unit + "</Personality>",
                    child_indent + "</Personalities>",
                    "")))
        out.append(block.tail)
        leader_out.append("".join(out))
        if not pers:
            fail("%s has no AI behavior elements; already migrated?" % ltype)
        pers_out.append("".join((
            block_indent + "<LeaderPersonalityInfo>" + nl,
            child_indent + "<Type>" + ptype + "</Type>" + nl,
            "".join(pers),
            block_indent + "</LeaderPersonalityInfo>" + nl)))
    leader_out.append(text[pos:])

    decl = re.match(r"\s*<\?xml.*?\?>[ \t]*\r?\n", text)
    # TOKEN consumes complete comments and processing instructions before
    # looking at tags, so a documented schema example cannot supply attributes.
    root = next((m for m in TOKEN.finditer(text)
                 if re.match(r"<Civ4LeaderHeadInfos(?=\s|>)", m.group(0))), None)
    if not root:
        fail("root element Civ4LeaderHeadInfos not found")
    pers_text = "".join((
        decl.group(0) if decl else '<?xml version="1.0"?>' + nl,
        PERSONALITY_FILE_COMMENT.replace("\n", nl),
        "<Civ4LeaderPersonalityInfos" + root.group(0)[len("<Civ4LeaderHeadInfos"):] + nl,
        "\t<LeaderPersonalityInfos>" + nl,
        "".join(pers_out),
        "\t</LeaderPersonalityInfos>" + nl,
        "</Civ4LeaderPersonalityInfos>" + nl))
    return "".join(leader_out), pers_text, len(blocks), n_moved


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("leader_xml", help="path to CIV4LeaderHeadInfos.xml")
    ap.add_argument("--out-dir", help="write both files here instead of "
                    "overwriting the input")
    args = ap.parse_args()
    with io.open(args.leader_xml, "r", encoding="latin-1", newline="") as f:
        text = f.read()
    leader_text, pers_text, n_leaders, n_moved = convert(text)
    out_dir = args.out_dir or os.path.dirname(os.path.abspath(args.leader_xml))
    leader_path = os.path.join(out_dir, "CIV4LeaderHeadInfos.xml")
    pers_path = os.path.join(out_dir, "CIV4LeaderPersonalityInfos.xml")
    if os.path.exists(pers_path):
        fail(pers_path + " already exists; not overwriting it")
    with io.open(pers_path, "w", encoding="latin-1", newline="") as f:
        f.write(pers_text)
    with io.open(leader_path, "w", encoding="latin-1", newline="") as f:
        f.write(leader_text)
    print("%d leaders, %d elements moved" % (n_leaders, n_moved))
    print("wrote " + leader_path)
    print("wrote " + pers_path)


if __name__ == "__main__":
    main()
