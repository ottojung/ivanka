#!/bin/sh
# Compile idba_ud and fq2fa from an already-patched IDBA source tree.
#
# usage: build-idba.sh SOURCE_TREE OUTPUT_DIRECTORY
#
# The source tree is the pinned loneknightpy/idba commit a1bafe6b with the
# three reviewed patches applied by the donor Containerfile. This script only
# compiles; it never patches, installs, or selects inputs.
set -eu

tree=${1:?IDBA source tree}
out=${2:?output directory}
cd "$tree"
mkdir -p "$out/bin"

for target in idba_ud fq2fa; do
    obj="$out/obj-$target"
    mkdir -p "$obj"
    srcs=$(ls src/basic/*.cpp src/sequence/*.cpp src/graph/*.cpp \
               src/misc/*.cpp src/assembly/*.cpp "src/release/$target.cpp")
    printf '%s\n' $srcs | xargs -P "$(nproc)" -I{} \
        sh -c 'g++ -std=c++11 -O2 -fopenmp -pthread -I src -c "$1" \
                   -o "$2/$(echo "$1" | tr / _).o"' _ {} "$obj"
    g++ -fopenmp -pthread -o "$out/bin/$target" "$obj"/*.o -lm
done
