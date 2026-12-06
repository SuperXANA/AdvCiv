"""Compile the actual BorderDisputes calculation under C++03."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


def extract(pattern, text):
    matches = re.findall(pattern, text, re.MULTILINE | re.DOTALL)
    if len(matches) != 1:
        raise ValueError("Expected one production source match for " + pattern)
    return matches[0]


def read(path):
    return path.read_text(encoding="latin-1")


def culture_block(text):
    begin = text.index("void BorderDisputes::evaluate()")
    end = text.index("void SuckingUp::evaluate()", begin)
    return extract(
        r"^[ \t]+double dOurCultureMultiplier = iOurPlotCulturePercent / 100\.0;"
        r".*?^[ \t]+scaled rOurCultureModifier = scaled::fromDouble\(dOurCultureMultiplier\);",
        text[begin:end],
    )


def wrapper(name, body):
    return (f"int {name}(int iOurPlotCulturePercent) {{\n{body}\n"
            "    return rOurCultureModifier.m_i;\n}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--baseline", type=Path, help="Unmodified 1.14 WarUtilityAspect.cpp")
    parser.add_argument("--negative-control", type=Path, help="Previous overlay WarUtilityAspect.cpp")
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--cxx", default=os.environ.get("CXX", "c++"))
    args = parser.parse_args()
    dll = args.source_root / "CvGameCoreDLL"
    block = culture_block(read(dll / "WarUtilityAspect.cpp"))
    if args.baseline is not None and block != culture_block(read(args.baseline)):
        raise ValueError("Restored block differs from 1.14")

    arithmetic = read(dll / "ArithmeticUtils.h")
    scaled = read(dll / "ScaledNum.h")
    actual_round = extract(r"inline int round\(double d\) \{[^\n]+\}", arithmetic)
    actual_log2 = extract(r"inline double log2\(double d\).*?^[ \t]+\}", arithmetic)
    conversion = extract(r"static ScaledNum fromDouble\(double d\).*?^[ \t]+\}", scaled)
    scale = extract(r"^typedef ScaledNum<([0-9]+),int> scaled;", scaled)
    source = r"""
        #include <cassert>
        #include <cmath>
        #include <algorithm>
        #include <iostream>
        namespace fmath { @ROUND@ @LOG2@ }
        struct ScaledNum {
            int m_i;
            enum { SCALE = @SCALE@ };
            // The real integer safely fits: a clamped coefficient is in [0, 1].
            static int safeCast(int n) { assert(n >= 0 && n <= SCALE); return n; }
            @CONVERSION@
        };
        typedef ScaledNum scaled;
        @WRAPPERS@
        int main() {
            for (int iCulture = 0; iCulture <= 100; ++iCulture) {
                double reference = 1.0;
                if (iCulture > 4)
                    reference = std::max(0.0, 1.0 - std::log(iCulture / 4.0) /
                            (4.0 * std::log(2.0)));
                int expected = static_cast<int>(0.5 + reference * scaled::SCALE);
                assert(corrected(iCulture) == expected);
                @COMPARE@
            }
            assert(corrected(4) == scaled::SCALE);
            assert(corrected(63) > 0);
            assert(corrected(64) == 0);
            @OLD_CHECKS@
            std::cout << "101 actual-source culture percentages passed (0-100%).\n";
        }
    """
    wrappers = wrapper("corrected", block)
    compare = ""
    old_checks = ""
    if args.negative_control is not None:
        wrappers += wrapper("oldOverlay", culture_block(read(args.negative_control)))
        compare = """
            if (iCulture >= 5 && iCulture <= 63)
                assert(oldOverlay(iCulture) < expected);
            else
                assert(oldOverlay(iCulture) == expected);
        """
        old_checks = r"""
            assert(oldOverlay(13) > 0);
            assert(oldOverlay(14) == 0);
            assert(oldOverlay(20) == 0 && corrected(20) == 859);
            std::cout << "Old-code control diverged at 59 inputs and clipped to zero at 14%.\n";
        """
    substitutions = {
        "ROUND": actual_round, "LOG2": actual_log2, "SCALE": scale,
        "CONVERSION": conversion, "WRAPPERS": wrappers,
        "COMPARE": compare, "OLD_CHECKS": old_checks,
    }
    source = re.sub(r"@([A-Z0-9_]+)@", lambda match: substitutions[match[1]], source)
    flags = ["-std=c++03", "-Wall", "-Wextra", "-Werror", "-pedantic", "-fno-exceptions"]
    if args.sanitize:
        flags += ["-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-no-pie"]
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp)
        (path / "test.cpp").write_text(source, encoding="utf-8")
        subprocess.run([args.cxx, *flags, str(path / "test.cpp"), "-o", str(path / "test")],
                       check=True)
        subprocess.run([str(path / "test")], check=True)


if __name__ == "__main__":
    main()
