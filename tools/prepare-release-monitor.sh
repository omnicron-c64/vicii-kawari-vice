#!/usr/bin/env bash
set -euo pipefail
source="${1:?Pass the source root}"
build="${2:?Pass the configured build root}"
mkdir -p "$build/src/monitor"
cd "$build/src/monitor"
# The checked-in lexer includes its adjacent checked-in token header. If only
# the parser is regenerated out of tree, those tokens can disagree. Generate
# both locally, independent of checkout timestamps and yacc implementations.
bison -dt --defines=mon_parse.h -o mon_parse.c "$source/src/monitor/mon_parse.y"
flex -o mon_lex.c "$source/src/monitor/mon_lex.l"
